"""AI provider abstraction. No Django imports: configuration is passed in, so this is easy to test.

Providers share one interface, so the rest of the system never depends on a vendor:

    provider.generate_response(messages, context) -> ProviderResponse

`messages` is the conversation as [{"role": "user"|"assistant", "content": str}, ...].
`context` carries system_prompt, sources, language, temperature and max_tokens.
"""
import json
import socket
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

from .prompts import render_system


class ProviderError(Exception):
    """A provider failed. `kind` is safe to log; the message never contains credentials."""

    def __init__(self, kind: str, message: str = "", retryable: bool = False):
        super().__init__(f"{kind}: {message}" if message else kind)
        self.kind = kind
        self.retryable = retryable


@dataclass
class ProviderResponse:
    text: str
    model: str = ""
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    latency_ms: int = 0


class AIProvider:
    name = "base"

    def generate_response(self, messages: list[dict], context: dict) -> ProviderResponse:
        raise NotImplementedError


# ------------------------------------------------------------------ HTTP helper


def post_json(url: str, headers: dict, payload: dict, timeout: float) -> dict:
    request = urllib.request.Request(
        url, data=json.dumps(payload).encode(), method="POST",
        headers={"Content-Type": "application/json", "Accept": "application/json", **headers},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 - https URL from config
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        status = exc.code
        if status in (401, 403):
            raise ProviderError("auth", f"HTTP {status}") from None
        if status == 429:
            raise ProviderError("rate_limit", "HTTP 429", retryable=True) from None
        if status >= 500:
            raise ProviderError("server", f"HTTP {status}", retryable=True) from None
        raise ProviderError("bad_request", f"HTTP {status}") from None
    except (socket.timeout, TimeoutError):
        raise ProviderError("timeout", retryable=True) from None
    except urllib.error.URLError as exc:
        kind = "timeout" if isinstance(exc.reason, (socket.timeout, TimeoutError)) else "network"
        raise ProviderError(kind, retryable=True) from None
    except (ValueError, UnicodeDecodeError):
        raise ProviderError("bad_response", "not JSON") from None


class HTTPProvider(AIProvider):
    def __init__(self, api_key: str, model: str, base_url: str, timeout: float = 20.0,
                 retries: int = 1, sleep=time.sleep):
        self.api_key, self.model, self.base_url = api_key, model, base_url.rstrip("/")
        self.timeout, self.retries, self._sleep = timeout, retries, sleep

    def _check_config(self):
        if not self.api_key:
            raise ProviderError("config", f"{self.name} API key is not set")
        if not self.model:
            raise ProviderError("config", f"{self.name} model is not set")

    def _post(self, url, headers, payload) -> dict:
        for attempt in range(self.retries + 1):
            try:
                return post_json(url, headers, payload, self.timeout)
            except ProviderError as exc:
                if exc.retryable and attempt < self.retries:
                    self._sleep(0.5 * (attempt + 1))
                    continue
                raise
        raise ProviderError("unknown")  # pragma: no cover


class OpenAIProvider(HTTPProvider):
    """OpenAI Chat Completions. Also works with compatible servers via base_url (local or alternative)."""

    name = "openai"

    def __init__(self, *args, supports_temperature: bool = True, **kwargs):
        super().__init__(*args, **kwargs)
        self.supports_temperature = supports_temperature

    def generate_response(self, messages, context) -> ProviderResponse:
        self._check_config()
        body = {
            "model": self.model,
            "messages": [{"role": "system", "content": render_system(context)}]
            + [{"role": m["role"], "content": m["content"]} for m in messages],
            "max_completion_tokens": context.get("max_tokens", 600),
        }
        if self.supports_temperature:
            body["temperature"] = context.get("temperature", 0.2)
        started = time.monotonic()
        data = self._post(f"{self.base_url}/chat/completions", {"Authorization": f"Bearer {self.api_key}"}, body)
        try:
            text = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            raise ProviderError("bad_response", "no choices") from None
        if not isinstance(text, str) or not text.strip():
            raise ProviderError("bad_response", "empty answer")
        usage = data.get("usage") or {}
        return ProviderResponse(text.strip(), data.get("model", self.model), usage.get("prompt_tokens"),
                                usage.get("completion_tokens"), int((time.monotonic() - started) * 1000))


class GeminiProvider(HTTPProvider):
    name = "gemini"
    FALLBACK_MODELS = ("gemini-2.5-flash", "gemini-2.0-flash", "gemini-2.5-flash-lite")

    def generate_response(self, messages, context) -> ProviderResponse:
        self._check_config()
        body = {
            "systemInstruction": {"parts": [{"text": render_system(context)}]},
            "contents": [{"role": "model" if m["role"] == "assistant" else "user",
                          "parts": [{"text": m["content"]}]} for m in messages],
            "generationConfig": {"temperature": context.get("temperature", 0.2),
                                 "maxOutputTokens": context.get("max_tokens", 600)},
        }
        candidates_models = [self.model]
        for fb in self.FALLBACK_MODELS:
            if fb not in candidates_models:
                candidates_models.append(fb)

        data = None
        used_model = self.model
        last_err = None
        started = time.monotonic()
        for model_name in candidates_models:
            try:
                data = self._post(
                    f"{self.base_url}/models/{model_name}:generateContent",
                    {"x-goog-api-key": self.api_key},
                    body,
                )
                used_model = model_name
                break
            except ProviderError as exc:
                last_err = exc
                if exc.kind in ("bad_request", "server", "rate_limit"):
                    continue
                raise
        if data is None:
            raise last_err or ProviderError("bad_response", "no model succeeded")

        try:
            parts = data["candidates"][0]["content"]["parts"]
            text = "".join(p.get("text", "") for p in parts)
        except (KeyError, IndexError, TypeError):
            raise ProviderError("bad_response", "no candidates or blocked") from None
        if not text.strip():
            raise ProviderError("bad_response", "empty answer")
        usage = data.get("usageMetadata") or {}
        return ProviderResponse(text.strip(), used_model, usage.get("promptTokenCount"),
                                usage.get("candidatesTokenCount"), int((time.monotonic() - started) * 1000))


class FallbackProvider(AIProvider):
    """No external call: returns the top verified source as written. Used when AI is off or unavailable."""

    name = "fallback"

    def generate_response(self, messages, context) -> ProviderResponse:
        sources = context.get("sources") or []
        if not sources:
            raise ProviderError("no_sources", "nothing verified to return")
        return ProviderResponse(extract_text(sources[0]["text"]), model="verified-text")


def extract_text(text: str, limit: int = 900) -> str:
    """The verified text itself, shortened at a sentence or line boundary when long."""
    text = (text or "").strip()
    if len(text) <= limit:
        return text
    cut = text[:limit]
    boundary = max(cut.rfind(". "), cut.rfind(".\n"), cut.rfind("\n"))
    return (cut[: boundary + 1] if boundary > limit // 2 else cut).rstrip() + (" ..." if boundary <= limit // 2 else "")
