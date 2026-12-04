import pytest
from django.db import IntegrityError, transaction
from rest_framework.test import APIClient

from apps.conversations.models import ChatMessage, ChatSession, Feedback

pytestmark = pytest.mark.django_db
URL = "/api/v1/feedback/"


def exchange(user=None, guest_id="", sources=None):
    session = ChatSession.objects.create(user=user, guest_id=guest_id, title="t")
    question = ChatMessage.objects.create(session=session, sender="USER", content="What is the fee? mail me at a.b@example.com")
    answer = ChatMessage.objects.create(
        session=session, sender="ASSISTANT", content="The fee is on the Finance page.", band="high", grounded=True,
        sources=sources or [{"title": "Fee structure", "source_name": "Finance guide", "department": "Finance"}])
    return session, question, answer


def rate(client, message, **body):
    return client.post(URL, {"message_id": str(message.public_id), **body}, format="json")


def signed_in(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


def test_a_user_can_rate_their_answer_and_change_their_mind(user):
    _, _, answer = exchange(user)
    client = signed_in(user)
    assert rate(client, answer, rating="UP").status_code == 201
    assert rate(client, answer, rating="DOWN", reason="OUTDATED", comment="Fees changed").status_code == 201
    fb = Feedback.objects.get()
    assert (fb.rating, fb.reason, fb.comment, fb.user) == ("DOWN", "OUTDATED", "Fees changed", user)
    rate(client, answer, rating="UP")
    fb.refresh_from_db()
    assert (fb.rating, fb.reason) == ("UP", "")          # a helpful rating carries no complaint


def test_a_thumbs_down_needs_a_reason_and_reasons_are_limited(user):
    _, _, answer = exchange(user)
    client = signed_in(user)
    assert rate(client, answer, rating="DOWN").status_code == 400
    assert rate(client, answer, rating="DOWN", reason="RUDE").status_code == 400
    assert rate(client, answer, rating="MEH").status_code == 400
    assert rate(client, answer, rating="DOWN", reason="NOT_UNDERSTOOD").status_code == 201


def test_guests_can_rate_their_own_answers_only():
    one, two = APIClient(), APIClient()
    for client in (one, two):
        client.post("/api/v1/auth/guest/", format="json")
    gid = one.session["guest_id"]
    _, _, answer = exchange(guest_id=gid)
    assert rate(one, answer, rating="UP").status_code == 201
    assert rate(two, answer, rating="UP").status_code == 404
    assert APIClient().post(URL, {"message_id": str(answer.public_id), "rating": "UP"}, format="json").status_code == 403
    assert Feedback.objects.count() == 1 and Feedback.objects.get().guest_id == gid


def test_only_assistant_answers_in_your_own_chats_can_be_rated(user, make_user):
    _, question, answer = exchange(user)
    _, _, theirs = exchange(make_user("bob"))
    client = signed_in(user)
    assert rate(client, question, rating="UP").status_code == 404
    assert rate(client, theirs, rating="UP").status_code == 404
    assert client.post(URL, {"message_id": "3f2b8c1e-1111-4222-8333-444455556666", "rating": "UP"}, format="json").status_code == 404
    assert client.post(URL, {"message_id": "nope", "rating": "UP"}, format="json").status_code == 400


def test_personal_details_in_comments_are_removed(user):
    _, _, answer = exchange(user)
    rate(signed_in(user), answer, rating="DOWN", reason="OTHER", comment="call me on 0700123456 or a.b@example.com")
    comment = Feedback.objects.get().comment
    assert "0700123456" not in comment and "a.b@example.com" not in comment and "[email]" in comment


def test_the_database_enforces_one_rating_and_a_reason_for_thumbs_down(user):
    _, _, answer = exchange(user)
    with pytest.raises(IntegrityError), transaction.atomic():
        Feedback.objects.create(message=answer, user=user, rating="DOWN", reason="")
    Feedback.objects.create(message=answer, user=user, rating="UP")
    with pytest.raises(IntegrityError), transaction.atomic():
        Feedback.objects.create(message=answer, user=user, rating="UP")
    with pytest.raises(IntegrityError), transaction.atomic():
        Feedback.objects.create(message=answer, rating="UP")


def test_knowledge_managers_review_reported_answers_without_seeing_who_sent_them(user, manager, staff_user, student):
    _, _, answer = exchange(user)
    _, _, other = exchange(user)
    rate(signed_in(user), answer, rating="DOWN", reason="INCORRECT", comment="Wrong amount")
    rate(signed_in(user), other, rating="UP")
    reviewer = signed_in(manager)
    data = reviewer.get(f"{URL}review/").json()["data"]
    assert data["count"] == 1
    item = data["results"][0]
    assert set(item) == {"rating", "reason", "comment", "created_at", "question", "answer", "band", "sources"}
    assert item["reason"] == "INCORRECT" and item["answer"] == "The fee is on the Finance page."
    assert item["question"].startswith("What is the fee?") and "a.b@example.com" not in item["question"]
    assert item["sources"] == [{"title": "Fee structure", "source_name": "Finance guide", "department": "Finance"}]
    assert reviewer.get(f"{URL}review/", {"reason": "OUTDATED"}).json()["data"]["count"] == 0
    assert reviewer.get(f"{URL}review/", {"reason": "RUDE"}).status_code == 400
    for other_user in (staff_user, student):
        assert signed_in(other_user).get(f"{URL}review/").status_code == 403
    assert APIClient().get(f"{URL}review/").status_code in (401, 403)
