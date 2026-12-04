import pytest
from rest_framework.test import APIClient

from apps.conversations.models import ChatMessage, ChatSession
from apps.conversations.throttling import ChatActorThrottle

pytestmark = pytest.mark.django_db
MESSAGE = "/api/v1/chat/message/"
SESSIONS = "/api/v1/chat/sessions/"
QUESTION = "How do I pay my tuition fees?"
MESSAGE_KEYS = {"public_id", "sender", "content", "language", "confidence_band", "grounded", "sources",
                "escalation_offered", "created_at"}


def start_guest(client=None):
    client = client or APIClient()
    assert client.post("/api/v1/auth/guest/", format="json").status_code == 200
    return client


def send(client, text=QUESTION, session_id=None):
    body = {"message": text}
    if session_id:
        body["session_id"] = session_id
    return client.post(MESSAGE, body, format="json")


def test_a_guest_can_ask_and_gets_a_grounded_answer_with_sources(fake, pay):
    guest = start_guest()
    response = send(guest)
    data = response.json()["data"]
    assert response.status_code == 201
    assert data["assistant_message"]["content"] == "Pay through the bank listed by the finance office."
    assert data["assistant_message"]["grounded"] is True and data["assistant_message"]["confidence_band"] == "high"
    assert data["assistant_message"]["sources"][0]["department"] == "Finance"
    assert data["user_message"]["sender"] == "USER" and data["session"]["title"] == QUESTION


def test_messages_never_expose_scores_providers_or_database_ids(fake, pay):
    guest = start_guest()
    data = send(guest).json()["data"]
    for message in (data["user_message"], data["assistant_message"]):
        assert set(message) == MESSAGE_KEYS
    assert set(data["session"]) == {"public_id", "title", "category", "language", "message_count", "created_at",
                                    "updated_at", "last_message_at"}
    text = str(data).lower()
    assert "fake" not in text and "score" not in text


def test_a_conversation_continues_and_lists_oldest_first(fake, pay):
    guest = start_guest()
    session_id = send(guest).json()["data"]["session"]["public_id"]
    second = send(guest, "Thanks!", session_id).json()["data"]
    assert second["session"]["public_id"] == session_id and second["session"]["message_count"] == 4
    listing = guest.get(f"{SESSIONS}{session_id}/messages/").json()["data"]
    assert [m["sender"] for m in listing["results"]] == ["USER", "ASSISTANT", "USER", "ASSISTANT"]


def test_anonymous_visitors_must_start_a_guest_session_or_sign_in(fake, pay):
    assert send(APIClient()).status_code == 403
    assert APIClient().get(SESSIONS).status_code == 403


def test_guests_cannot_see_each_others_conversations(fake, pay):
    one, two = start_guest(), start_guest()
    session_id = send(one).json()["data"]["session"]["public_id"]
    assert two.get(f"{SESSIONS}{session_id}/").status_code == 404
    assert two.get(f"{SESSIONS}{session_id}/messages/").status_code == 404
    assert two.delete(f"{SESSIONS}{session_id}/").status_code == 404
    assert two.post(f"{SESSIONS}{session_id}/regenerate/").status_code == 404
    assert send(two, "Thanks!", session_id).status_code == 404
    assert two.get(SESSIONS).json()["data"]["count"] == 0
    assert one.get(SESSIONS).json()["data"]["count"] == 1


def test_users_staff_and_guests_are_isolated_from_one_another(fake, pay, user, make_user):
    guest = start_guest()
    guest_session = send(guest).json()["data"]["session"]["public_id"]
    signed_in = APIClient()
    signed_in.force_authenticate(user)
    own = send(signed_in).json()["data"]["session"]["public_id"]
    staff = APIClient()
    staff.force_authenticate(make_user("clerk", role="STAFF"))
    admin = APIClient()
    admin.force_authenticate(make_user("boss", role="SUPERADMIN"))
    assert signed_in.get(f"{SESSIONS}{guest_session}/").status_code == 404
    for other in (staff, admin):
        assert other.get(f"{SESSIONS}{own}/").status_code == 404
        assert other.get(f"{SESSIONS}{own}/messages/").status_code == 404
    assert [s["public_id"] for s in signed_in.get(SESSIONS).json()["data"]["results"]] == [own]


def test_search_finds_conversations_by_title_and_message_text(fake, pay, user):
    client = APIClient()
    client.force_authenticate(user)
    fees = send(client).json()["data"]["session"]["public_id"]
    other = send(client, "Hello").json()["data"]["session"]["public_id"]

    def ids(**params):
        return {s["public_id"] for s in client.get(SESSIONS, params).json()["data"]["results"]}

    assert ids(q="tuition") == {fees}
    assert ids(q="hello") == {other}
    assert ids(q="nothing-like-this") == set()
    assert ids(category="admissions") == {fees}
    assert ids() == {fees, other}


def test_rename_and_delete(fake, pay, user):
    client = APIClient()
    client.force_authenticate(user)
    session_id = send(client).json()["data"]["session"]["public_id"]
    url = f"{SESSIONS}{session_id}/"
    assert client.patch(url, {"title": "Fees chat"}, format="json").json()["data"]["title"] == "Fees chat"
    assert client.patch(url, {"title": "<b>x</b>"}, format="json").status_code == 400
    assert client.patch(url, {"title": ""}, format="json").status_code == 400
    assert client.delete(url).status_code == 204
    assert client.get(url).status_code == 404
    assert ChatMessage.objects.count() == 0


def test_deleting_a_user_deletes_their_conversations(fake, pay, user):
    client = APIClient()
    client.force_authenticate(user)
    send(client)
    user.delete()
    assert ChatSession.objects.count() == 0 and ChatMessage.objects.count() == 0


@pytest.mark.parametrize("body", [{}, {"message": ""}, {"message": "   "}, {"message": "x" * 1001},
                                  {"message": "hi\x00there"}, {"message": "hi", "session_id": "not-a-uuid"}])
def test_invalid_requests_are_rejected_with_field_errors(fake, pay, body):
    guest = start_guest()
    response = guest.post(MESSAGE, body, format="json")
    assert response.status_code == 400 and response.json()["success"] is False
    assert ChatMessage.objects.count() == 0


def test_an_unknown_session_id_is_a_404(fake, pay):
    guest = start_guest()
    assert send(guest, session_id="3f2b8c1e-1111-4222-8333-444455556666").status_code == 404


def test_regenerating_replaces_the_last_answer(fake, pay):
    guest = start_guest()
    session_id = send(guest).json()["data"]["session"]["public_id"]
    response = guest.post(f"{SESSIONS}{session_id}/regenerate/")
    assert response.status_code == 200 and response.json()["data"]["sender"] == "ASSISTANT"
    senders = [m["sender"] for m in guest.get(f"{SESSIONS}{session_id}/messages/").json()["data"]["results"]]
    assert senders == ["USER", "ASSISTANT"]


def test_regenerating_an_empty_conversation_is_rejected(fake, pay, user):
    client = APIClient()
    client.force_authenticate(user)
    session = ChatSession.objects.create(user=user)
    assert client.post(f"{SESSIONS}{session.public_id}/regenerate/").status_code == 400


def test_chat_is_rate_limited_per_person_not_per_network(fake, pay, monkeypatch):
    monkeypatch.setitem(ChatActorThrottle.THROTTLE_RATES, "chat", "2/min")
    one, two = start_guest(), start_guest()
    assert [send(one).status_code for _ in range(3)] == [201, 201, 429]
    assert send(two).status_code == 201   # another guest on the same network is unaffected


def test_the_chat_pipeline_never_returns_a_server_error_for_provider_trouble(fake, pay):
    from apps.chatbot.providers import ProviderError

    fake.error = ProviderError("timeout")
    guest = start_guest()
    response = send(guest, "tuition fees payment xylophone")
    assert response.status_code == 201
    assert "temporarily unable" in response.json()["data"]["assistant_message"]["content"]
