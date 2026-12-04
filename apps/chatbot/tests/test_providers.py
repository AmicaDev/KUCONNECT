import json
import threading
import urllib.error
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from apps.chatbot.prompts import DEFAULT_SYSTEM_PROMPT
from apps.chatbot.providers import (
    FallbackProvider,
    GeminiProvider,
    OpenAIProvider,
    ProviderError,
    extract_text,
)

CONTEXT = {"system_prompt": DEFAULT_SYSTEM_PROMPT, "language": "en", "temperature": 0.1, "max_tokens": 200,
           "sources": [{"id": "S1", "title": "Fees", "department": "Finance", "verified": "2026-08-01",
                        "text": "Pay at the bank."}]}
MESSAGES = [{"role": "user", "content": "How do I pay?"}, {"role": "assistant", "content": "Which programme?"},
            {"role": "user", "content": "Computer Science"}]


class FakeServer:
    """Local HTTP server that replays queued (status, body) answers and records requests."""

    def __init__(self, replies):
        self.replies, self.requests = list(replies), []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers.get("Content-Length", 0))
                outer.requests.append({"path": self.path, "headers": {k.lower(): v for k, v in self.headers.items()},
                                       "body": json.loads(self.rfile.read(length))})
                status, body = outer.replies.pop(0) if outer.replies else (500, {})
                payload = body if isinstance(body, bytes) else json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args):
                pass

        self.httpd = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.httpd.server_port}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


OPENAI_OK = {"model": "m-1", "choices": [{"message": {"content": " Pay at the bank. "}}],
             "usage": {"prompt_tokens": 50, "completion_tokens": 8}}
GEMINI_OK = {"candidates": [{"content": {"parts": [{"text": "Pay at "}, {"text": "the bank."}]}}],
             "usageMetadata": {"promptTokenCount": 40, "candidatesTokenCount": 6}}


def test_openai_request_shape_and_response_parsing():
    server = FakeServer([(200, OPENAI_OK)])
    try:
        provider = OpenAIProvider("secret-key", "test-model", server.url, retries=0)
        reply = provider.generate_response(MESSAGES, CONTEXT)
    finally:
        server.close()
    request = server.requests[0]
    assert request["path"] == "/chat/completions"
    assert request["headers"]["authorization"] == "Bearer secret-key"
    body = request["body"]
    assert body["model"] == "test-model" and body["temperature"] == 0.1 and body["max_completion_tokens"] == 200
    assert body["messages"][0]["role"] == "system"
    assert "Pay at the bank." in body["messages"][0]["content"] and "<source" in body["messages"][0]["content"]
    assert [m["role"] for m in body["messages"][1:]] == ["user", "assistant", "user"]
    assert (reply.text, reply.prompt_tokens, reply.completion_tokens) == ("Pay at the bank.", 50, 8)


def test_openai_temperature_can_be_disabled_for_models_that_reject_it():
    server = FakeServer([(200, OPENAI_OK)])
    try:
        OpenAIProvider("k", "m", server.url, retries=0, supports_temperature=False).generate_response(MESSAGES, CONTEXT)
    finally:
        server.close()
    assert "temperature" not in server.requests[0]["body"]


def test_gemini_request_shape_and_response_parsing():
    server = FakeServer([(200, GEMINI_OK)])
    try:
        reply = GeminiProvider("gem-key", "gem-model", server.url, retries=0).generate_response(MESSAGES, CONTEXT)
    finally:
        server.close()
    request = server.requests[0]
    assert request["path"] == "/models/gem-model:generateContent"
    assert request["headers"]["x-goog-api-key"] == "gem-key"
    body = request["body"]
    assert "Pay at the bank." in body["systemInstruction"]["parts"][0]["text"]
    assert [c["role"] for c in body["contents"]] == ["user", "model", "user"]
    assert body["generationConfig"] == {"temperature": 0.1, "maxOutputTokens": 200}
    assert (reply.text, reply.prompt_tokens, reply.completion_tokens) == ("Pay at the bank.", 40, 6)


@pytest.mark.parametrize("status,kind,retryable", [(401, "auth", False), (403, "auth", False), (429, "rate_limit", True),
                                                   (500, "server", True), (503, "server", True), (400, "bad_request", False)])
def test_http_errors_are_classified(status, kind, retryable):
    server = FakeServer([(status, {"error": "x"})])
    try:
        with pytest.raises(ProviderError) as caught:
            OpenAIProvider("k", "m", server.url, retries=0).generate_response(MESSAGES, CONTEXT)
    finally:
        server.close()
    assert (caught.value.kind, caught.value.retryable) == (kind, retryable)


def test_retryable_errors_are_retried_once_then_succeed():
    server = FakeServer([(503, {}), (200, OPENAI_OK)])
    sleeps = []
    try:
        reply = OpenAIProvider("k", "m", server.url, retries=1, sleep=sleeps.append).generate_response(MESSAGES, CONTEXT)
    finally:
        server.close()
    assert reply.text == "Pay at the bank." and len(server.requests) == 2 and len(sleeps) == 1


def test_non_retryable_errors_are_not_retried():
    server = FakeServer([(401, {}), (200, OPENAI_OK)])
    try:
        with pytest.raises(ProviderError):
            OpenAIProvider("k", "m", server.url, retries=1, sleep=lambda s: None).generate_response(MESSAGES, CONTEXT)
    finally:
        server.close()
    assert len(server.requests) == 1


@pytest.mark.parametrize("body", [{}, {"choices": []}, {"choices": [{"message": {"content": "  "}}]}, b"not json"])
def test_malformed_provider_answers_are_rejected(body):
    server = FakeServer([(200, body)])
    try:
        with pytest.raises(ProviderError) as caught:
            OpenAIProvider("k", "m", server.url, retries=0).generate_response(MESSAGES, CONTEXT)
    finally:
        server.close()
    assert caught.value.kind == "bad_response"


def test_gemini_blocked_or_empty_candidates_are_rejected():
    for body in ({"candidates": []}, {"promptFeedback": {"blockReason": "SAFETY"}}):
        server = FakeServer([(200, body)])
        try:
            with pytest.raises(ProviderError) as caught:
                GeminiProvider("k", "m", server.url, retries=0).generate_response(MESSAGES, CONTEXT)
        finally:
            server.close()
        assert caught.value.kind == "bad_response"


def test_connection_failure_is_a_retryable_network_error():
    with pytest.raises(ProviderError) as caught:
        OpenAIProvider("k", "m", "http://127.0.0.1:1", retries=0, timeout=1).generate_response(MESSAGES, CONTEXT)
    assert caught.value.kind in ("network", "timeout") and caught.value.retryable


def test_missing_key_or_model_is_a_config_error_and_makes_no_request():
    for provider in (OpenAIProvider("", "m", "http://127.0.0.1:1"), GeminiProvider("k", "", "http://127.0.0.1:1")):
        with pytest.raises(ProviderError) as caught:
            provider.generate_response(MESSAGES, CONTEXT)
        assert caught.value.kind == "config"


def test_errors_never_contain_the_api_key():
    server = FakeServer([(401, {"error": "bad key secret-key"})])
    try:
        with pytest.raises(ProviderError) as caught:
            OpenAIProvider("secret-key", "m", server.url, retries=0).generate_response(MESSAGES, CONTEXT)
    finally:
        server.close()
    assert "secret-key" not in str(caught.value)


def test_fallback_returns_the_verified_text_and_needs_sources():
    reply = FallbackProvider().generate_response(MESSAGES, CONTEXT)
    assert reply.text == "Pay at the bank." and reply.model == "verified-text"
    with pytest.raises(ProviderError):
        FallbackProvider().generate_response(MESSAGES, {"sources": []})


def test_extract_text_shortens_long_text_at_a_sentence():
    long_text = "First sentence. " * 100
    out = extract_text(long_text, limit=100)
    assert len(out) <= 110 and out.endswith("sentence.")
    assert extract_text("Short.", limit=100) == "Short."
