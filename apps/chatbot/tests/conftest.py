import pytest

from apps.chatbot import orchestrator
from apps.chatbot.providers import AIProvider, ProviderResponse
from apps.conversations.models import ChatSession
from apps.knowledge_base.models import Status


class FakeProvider(AIProvider):
    """Stands in for a real provider. No network. Tests set .reply or .error."""

    name = "fake"

    def __init__(self):
        self.calls, self.error = [], None
        self.reply = "Pay through the bank listed by the finance office."

    def generate_response(self, messages, context):
        self.calls.append({"messages": messages, "context": context})
        if self.error:
            raise self.error
        text = self.reply(messages, context) if callable(self.reply) else self.reply
        return ProviderResponse(text, model="fake-1", prompt_tokens=10, completion_tokens=5, latency_ms=3)


@pytest.fixture
def fake(monkeypatch):
    provider = FakeProvider()
    monkeypatch.setattr(orchestrator, "get_provider", lambda cfg: provider)
    return provider


@pytest.fixture
def user(make_user):
    return make_user("amina")


@pytest.fixture
def chat(user):
    return ChatSession.objects.create(user=user)


@pytest.fixture
def new_chat(user):
    return lambda: ChatSession.objects.create(user=user)


@pytest.fixture
def pay(make_faq, db):
    from apps.knowledge_base.models import KnowledgeSource

    source = KnowledgeSource.objects.create(name="Payment methods", department="Finance")
    return make_faq(Status.PUBLISHED, question="How do I pay my tuition fees?",
                    answer="Pay through the bank listed by the finance office. Keep the receipt.",
                    keywords="payment, school fees", source=source)


def ask(session, text, **kwargs):
    return orchestrator.answer(session, text, **kwargs)
