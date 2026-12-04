import pytest

from apps.chatbot.providers import FallbackProvider, ProviderError, ProviderResponse
from apps.support import routing

SLUGS = ["admissions", "finance", "ict", "registrar", "library", "accommodation", "student-affairs", "general"]


class Fake:
    name = "fake"

    def __init__(self, text="", error=None):
        self.text, self.error, self.calls = text, error, []

    def generate_response(self, messages, context):
        self.calls.append((messages, context))
        if self.error:
            raise self.error
        return ProviderResponse(self.text)


@pytest.mark.parametrize("text,slug", [
    ("My tuition payment is not showing on my fee balance", "finance"),
    ("I cannot log in to the student portal, password reset fails", "ict"),
    ("How do I apply for the next intake?", "admissions"),
    ("I need my transcript and exam results", "registrar"),
    ("I want to borrow a book from the library", "library"),
    ("Is there a hostel room available", "accommodation"),
    ("I want to make a complaint about harassment", "student-affairs"),
])
def test_rules_route_clear_requests(text, slug):
    assert routing.route(text, SLUGS) == (slug, "rules")


def test_unclear_requests_go_to_general_when_no_model_helps():
    assert routing.route("Hello, I have a question", SLUGS) == ("general", "rules")


def test_a_tie_between_departments_is_not_decided_by_rules():
    assert routing.rule_route("tuition library") is None


def test_a_model_may_break_a_tie_but_its_answer_is_checked():
    model = Fake("ict")
    assert routing.route("tuition library", SLUGS, provider=model) == ("ict", "ai")
    assert model.calls and "exactly one word" in model.calls[0][1]["system_prompt"]
    assert routing.route("tuition library", SLUGS, provider=Fake("ICT.")) == ("ict", "ai")
    assert routing.route("tuition library", SLUGS, provider=Fake("send it to the moon")) == ("general", "rules")
    assert routing.route("tuition library", SLUGS, provider=Fake("")) == ("general", "rules")


def test_model_trouble_falls_back_to_general_and_the_fallback_provider_is_never_asked():
    assert routing.route("tuition library", SLUGS, provider=Fake(error=ProviderError("timeout"))) == ("general", "rules")
    assert routing.ai_suggest("tuition library", SLUGS, FallbackProvider()) is None
    assert routing.ai_suggest("tuition library", SLUGS, None) is None


def test_rules_win_over_a_model_when_they_are_clear():
    model = Fake("library")
    assert routing.route("my tuition payment failed", SLUGS, provider=model) == ("finance", "rules")
    assert model.calls == []


def test_missing_departments_are_never_chosen():
    assert routing.route("my tuition payment failed", ["admissions", "general"]) == ("general", "rules")
    assert routing.route("unclear", ["admissions"]) == ("admissions", "rules")
