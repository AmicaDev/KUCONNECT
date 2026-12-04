import re
from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import AuditLog
from apps.conversations.models import ChatMessage, ChatSession
from apps.support import services
from apps.support.models import SupportTicket, TicketCounter, TicketEvent
from apps.support.throttling import TicketActorThrottle

pytestmark = pytest.mark.django_db
BASE = "/api/v1/support"
FEES = {"subject": "Payment not showing", "description": "I paid my tuition fees last week but my balance is unchanged."}


def create(client, **over):
    return client.post(f"{BASE}/tickets/", {**FEES, **over}, format="json")


def as_user(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


def as_guest():
    client = APIClient()
    client.post("/api/v1/auth/guest/", format="json")
    return client


def make_ticket(user, **over):
    return services.create_ticket(user=user, data={**FEES, **over})


def url(ticket, suffix=""):
    return f"{BASE}/tickets/{ticket.public_id}/{suffix}"


# ------------------------------------------------------------------ creating


def test_a_student_ticket_is_numbered_routed_and_confirmed(alice, finance_staff, mailoutbox):
    response = create(as_user(alice))
    data = response.json()["data"]
    assert response.status_code == 201 and re.fullmatch(rf"KU-{timezone.localdate().year}-000001", data["number"])
    assert data["department"] == "Finance" and "emailed you" in response.json()["message"]
    ticket = SupportTicket.objects.get()
    assert (ticket.user, ticket.requester_email, ticket.routing_source) == (alice, alice.email, "rules")
    to_student = [m for m in mailoutbox if m.to == [alice.email]]
    to_staff = [m for m in mailoutbox if m.to == [finance_staff.email]]
    assert len(to_student) == 1 and data["number"] in to_student[0].body
    assert "unchanged" not in to_student[0].body and len(to_staff) == 1          # the description stays out of email
    assert TicketEvent.objects.get().kind == "CREATED"


def test_ticket_numbers_are_sequential_and_never_repeat(alice, departments):
    numbers = [make_ticket(alice).number for _ in range(3)]
    assert [n[-6:] for n in numbers] == ["000001", "000002", "000003"] and len(set(numbers)) == 3
    assert TicketCounter.objects.get().last_number == 3


def test_guests_need_a_guest_session_a_name_and_an_email(departments, mailoutbox):
    assert create(APIClient()).status_code == 403
    guest = as_guest()
    missing = create(guest)
    assert missing.status_code == 400 and {e["field"] for e in missing.json()["errors"]} == {"requester_name", "requester_email"}
    ok = create(guest, requester_name="Visitor", requester_email="Visitor@Example.com")
    assert ok.status_code == 201
    ticket = SupportTicket.objects.get()
    assert ticket.user is None and ticket.requester_email == "visitor@example.com"
    assert guest.get(f"{BASE}/tickets/").status_code == 403         # guests follow up by email


def test_the_requester_can_pick_a_department_but_not_a_high_priority(alice, departments):
    client = as_user(alice)
    ok = create(client, department="library", priority="LOW")
    assert ok.json()["data"]["department"] == "Library" and SupportTicket.objects.get().priority == "LOW"
    assert create(client, department="nowhere").status_code == 400
    assert create(client, priority="URGENT").status_code == 400


def test_creation_is_refused_when_support_is_not_set_up(alice):
    assert create(as_user(alice)).status_code == 400


@pytest.mark.parametrize("body", [{"subject": ""}, {"description": ""}, {"subject": "x" * 151},
                                  {"description": "x" * 4001}, {"student_number": "no spaces!"}, {"subject": "a\x00b"}])
def test_invalid_ticket_fields_are_rejected(alice, departments, body):
    assert create(as_user(alice), **body).status_code == 400
    assert SupportTicket.objects.count() == 0


def test_creation_is_rate_limited(alice, departments, monkeypatch):
    monkeypatch.setitem(TicketActorThrottle.THROTTLE_RATES, "ticket", "2/hour")
    client = as_user(alice)
    assert [create(client).status_code for _ in range(3)] == [201, 201, 429]


# ------------------------------------------------------------------ conversation context


def chat_with(user=None, guest_id=""):
    session = ChatSession.objects.create(user=user, guest_id=guest_id, title="Fees")
    ChatMessage.objects.create(session=session, sender="USER", content="How do I pay? my password is hunter2")
    ChatMessage.objects.create(session=session, sender="ASSISTANT", content="Pay at the bank.", grounded=True,
                               topic="How do I pay my tuition fees?")
    ChatMessage.objects.create(session=session, sender="USER", content="It still shows unpaid")
    return session


def test_the_staff_summary_describes_the_chat_and_hides_secrets(alice, departments):
    session = chat_with(alice)
    create(as_user(alice), session_id=str(session.public_id))
    ticket = SupportTicket.objects.get()
    text = ticket.ai_summary
    assert text.startswith(f"KU SUPPORT TICKET {ticket.number}") and "Category: Finance" in text
    assert "Student issue:" in text and "It still shows unpaid" in text
    assert "verified information was provided about: How do I pay my tuition fees?" in text
    assert text.rstrip().endswith("Current state: requires staff action.")
    assert "hunter2" not in text and "hunter2" not in ticket.conversation_excerpt
    assert "Student: " in ticket.conversation_excerpt and "KU AI: Pay at the bank." in ticket.conversation_excerpt


def test_a_chat_with_no_verified_answer_is_summarised_honestly(alice, departments):
    session = ChatSession.objects.create(user=alice)
    ChatMessage.objects.create(session=session, sender="USER", content="Where do I collect a hostel key?")
    ChatMessage.objects.create(session=session, sender="ASSISTANT", content="No verified info", grounded=False)
    create(as_user(alice), session_id=str(session.public_id))
    assert "no verified information was found" in SupportTicket.objects.get().ai_summary


def test_the_conversation_is_only_attached_when_asked_for(alice, departments):
    session = chat_with(alice)
    create(as_user(alice), session_id=str(session.public_id), include_conversation=False)
    ticket = SupportTicket.objects.get()
    assert ticket.conversation_excerpt == "" and "Conversation summary" not in ticket.ai_summary
    assert ticket.session is None and ticket.include_conversation is False      # not even linked


def test_someone_elses_conversation_cannot_be_attached(alice, bob, departments):
    theirs = chat_with(bob)
    assert create(as_user(alice), session_id=str(theirs.public_id)).status_code == 404
    guest_chat = chat_with(guest_id="g123")
    assert create(as_user(alice), session_id=str(guest_chat.public_id)).status_code == 404
    assert SupportTicket.objects.count() == 0


# ------------------------------------------------------------------ who can see what


def test_students_see_only_their_own_tickets(alice, bob, departments):
    mine, theirs = make_ticket(alice), make_ticket(bob)
    client = as_user(alice)
    listing = client.get(f"{BASE}/tickets/").json()["data"]
    assert [t["number"] for t in listing["results"]] == [mine.number]
    assert client.get(url(theirs)).status_code == 404
    assert client.post(url(theirs, "comments/"), {"body": "hi"}, format="json").status_code == 404


def test_staff_see_their_departments_and_administrators_see_everything(alice, finance_staff, ict_staff, admin_user, departments):
    fees = make_ticket(alice)
    portal = make_ticket(alice, subject="Cannot log in", description="The student portal rejects my password.")
    assert (fees.department.slug, portal.department.slug) == ("finance", "ict")

    def numbers(user):
        return {t["number"] for t in as_user(user).get(f"{BASE}/tickets/").json()["data"]["results"]}

    assert numbers(finance_staff) == {fees.number} and numbers(ict_staff) == {portal.number}
    assert numbers(admin_user) == {fees.number, portal.number}
    assert as_user(ict_staff).get(url(fees)).status_code == 404
    assert as_user(finance_staff).get(url(fees)).status_code == 200


def test_assigned_tickets_stay_visible_even_outside_the_department(alice, finance_staff, ict_staff, admin_user, departments):
    ticket = make_ticket(alice)
    services.update_ticket(ticket, admin_user, assignee=admin_user.username)
    other = SupportTicket.objects.get(pk=ticket.pk)
    other.assigned_to = ict_staff
    other.save()
    assert as_user(ict_staff).get(url(ticket)).status_code == 200


def test_staff_see_internal_fields_and_students_do_not(alice, finance_staff, departments):
    session = chat_with(alice)
    create(as_user(alice), session_id=str(session.public_id))
    ticket = SupportTicket.objects.get()
    staff_view = as_user(finance_staff).get(url(ticket)).json()["data"]
    student_view = as_user(alice).get(url(ticket)).json()["data"]
    assert "Conversation summary" in staff_view["ai_summary"] and staff_view["conversation_excerpt"]
    assert not {"ai_summary", "conversation_excerpt", "routing_source"} & set(student_view)
    assert student_view["number"] == ticket.number and student_view["description"] == FEES["description"]


def test_age_is_reported_for_open_tickets_only(alice, finance_staff, departments):
    ticket = make_ticket(alice)
    SupportTicket.objects.filter(pk=ticket.pk).update(created_at=timezone.now() - timedelta(hours=30))
    client = as_user(finance_staff)
    assert client.get(url(ticket)).json()["data"]["age_hours"] in (30, 29)
    services.update_ticket(ticket, finance_staff, status="RESOLVED")
    assert client.get(url(ticket)).json()["data"]["age_hours"] is None


def test_the_staff_queue_is_ordered_filtered_and_searchable(alice, admin_user, departments):
    low = make_ticket(alice, priority="LOW", subject="Low one")
    urgent = make_ticket(alice, subject="Urgent one")
    services.update_ticket(urgent, admin_user, priority="URGENT")
    normal = make_ticket(alice, subject="Library card", description="I need to borrow a book but my library account is blocked.")
    client = as_user(admin_user)

    def numbers(**params):
        return [t["number"] for t in client.get(f"{BASE}/tickets/", params).json()["data"]["results"]]

    assert numbers() == [urgent.number, normal.number, low.number]          # priority first, then oldest
    assert numbers(department="library") == [normal.number]
    assert numbers(priority="URGENT") == [urgent.number]
    assert numbers(q="card") == [normal.number] and numbers(q=urgent.number[-6:]) == [urgent.number]
    assert numbers(assigned="unassigned") and numbers(assigned="me") == []
    assert numbers(ordering="; DROP TABLE") == numbers()
    assert client.get(f"{BASE}/tickets/", {"status": "BOGUS"}).status_code == 400


def test_departments_are_public_without_contact_details(departments):
    data = APIClient().get(f"{BASE}/departments/").json()["data"]
    assert {d["slug"] for d in data} >= {"finance", "ict", "general"}
    assert all(set(d) == {"name", "slug", "description"} for d in data)


# ------------------------------------------------------------------ staff changes


def test_status_changes_follow_the_workflow_and_email_the_requester(alice, finance_staff, mailoutbox, departments):
    ticket = make_ticket(alice)
    client = as_user(finance_staff)
    mailoutbox.clear()
    patched = client.patch(url(ticket), {"status": "IN_PROGRESS"}, format="json")
    assert patched.status_code == 200 and patched.json()["data"]["status"] == "IN_PROGRESS"
    assert [m.to for m in mailoutbox] == [[alice.email]] and "started working" in mailoutbox[0].body
    resolved = client.patch(url(ticket), {"status": "RESOLVED"}, format="json").json()["data"]
    assert resolved["status"] == "RESOLVED" and resolved["resolved_at"]
    assert client.patch(url(ticket), {"status": "CLOSED"}, format="json").status_code == 200
    again = client.patch(url(ticket), {"status": "OPEN"}, format="json")
    assert again.status_code == 400 and "closed" in again.json()["errors"][0]["detail"].lower()
    kinds = list(TicketEvent.objects.filter(ticket=ticket, kind="STATUS").values_list("data__to", flat=True))
    assert kinds == ["IN_PROGRESS", "RESOLVED", "CLOSED"]
    assert AuditLog.objects.filter(action="support.ticket_changed", object_id=str(ticket.pk)).count() == 3


def test_requesters_and_outsiders_cannot_change_tickets(alice, bob, ict_staff, departments):
    ticket = make_ticket(alice)
    assert as_user(alice).patch(url(ticket), {"status": "CLOSED"}, format="json").status_code == 403
    assert as_user(bob).patch(url(ticket), {"status": "CLOSED"}, format="json").status_code == 404
    assert as_user(ict_staff).patch(url(ticket), {"status": "CLOSED"}, format="json").status_code == 404
    assert SupportTicket.objects.get().status == "OPEN"


def test_assignment_rules_and_notice(alice, finance_staff, ict_staff, admin_user, mailoutbox, departments):
    ticket = make_ticket(alice)
    client = as_user(finance_staff)
    wrong = client.patch(url(ticket), {"assigned_to": ict_staff.username}, format="json")
    assert wrong.status_code == 400 and wrong.json()["errors"][0]["field"] == "assigned_to"
    assert client.patch(url(ticket), {"assigned_to": alice.username}, format="json").status_code == 400
    mailoutbox.clear()
    assert client.patch(url(ticket), {"assigned_to": finance_staff.username}, format="json").json()["data"]["assigned_to"] == "fin"
    assert [m.to for m in mailoutbox] == [[finance_staff.email]]
    assert as_user(admin_user).patch(url(ticket), {"assigned_to": admin_user.username}, format="json").status_code == 200
    assert as_user(admin_user).patch(url(ticket), {"assigned_to": None}, format="json").json()["data"]["assigned_to"] is None


def test_staff_can_reroute_and_the_old_assignee_is_cleared(alice, finance_staff, admin_user, departments):
    ticket = make_ticket(alice)
    services.update_ticket(ticket, admin_user, assignee=finance_staff.username)
    moved = as_user(admin_user).patch(url(ticket), {"department": "ict"}, format="json").json()["data"]
    assert moved["department"]["slug"] == "ict" and moved["assigned_to"] is None
    ticket.refresh_from_db()
    assert ticket.routing_source == "staff"
    assert as_user(admin_user).patch(url(ticket), {"department": "nowhere"}, format="json").status_code == 400


# ------------------------------------------------------------------ replies and notes


def test_a_requester_reply_reopens_waiting_and_resolved_tickets(alice, finance_staff, mailoutbox, departments):
    ticket = make_ticket(alice)
    services.update_ticket(ticket, finance_staff, status="WAITING_FOR_STUDENT")
    mailoutbox.clear()
    response = as_user(alice).post(url(ticket, "comments/"), {"body": "Here is my receipt number."}, format="json")
    assert response.status_code == 201 and response.json()["data"]["status"] == "IN_PROGRESS"
    assert [m.to for m in mailoutbox] == [[finance_staff.email]]
    services.update_ticket(ticket, finance_staff, status="RESOLVED")
    assert as_user(alice).post(url(ticket, "comments/"), {"body": "Still wrong."}, format="json").json()["data"]["status"] == "OPEN"


def test_closed_tickets_take_no_replies_and_students_cannot_write_internal_notes(alice, finance_staff, departments):
    ticket = make_ticket(alice)
    assert as_user(alice).post(url(ticket, "comments/"), {"body": "x", "internal": True}, format="json").status_code == 400
    services.update_ticket(ticket, finance_staff, status="CLOSED")
    assert as_user(alice).post(url(ticket, "comments/"), {"body": "Wait"}, format="json").status_code == 400
    assert as_user(alice).post(url(ticket, "comments/"), {"body": ""}, format="json").status_code == 400


def test_internal_notes_never_reach_the_requester(alice, finance_staff, mailoutbox, departments):
    ticket = make_ticket(alice)
    staff = as_user(finance_staff)
    mailoutbox.clear()
    staff.post(url(ticket, "comments/"), {"body": "Student seems to have paid twice", "internal": True}, format="json")
    assert mailoutbox == []
    staff.post(url(ticket, "comments/"), {"body": "Please send the bank slip."}, format="json")
    assert [m.to for m in mailoutbox] == [[alice.email]] and "Please send the bank slip." in mailoutbox[0].body
    assert "paid twice" not in mailoutbox[0].body
    student_events = as_user(alice).get(url(ticket)).json()["data"]["events"]
    assert "paid twice" not in str(student_events) and any("bank slip" in e["body"] for e in student_events)
    assert {e["actor"] for e in student_events} <= {"You", "KU Support", "System"}
    staff_events = staff.get(url(ticket)).json()["data"]["events"]
    assert any(e.get("internal") and "paid twice" in e["body"] for e in staff_events)


# ------------------------------------------------------------------ housekeeping


def test_old_resolved_tickets_are_closed_automatically(alice, finance_staff, departments):
    old, recent = make_ticket(alice), make_ticket(alice)
    for ticket in (old, recent):
        services.update_ticket(ticket, finance_staff, status="RESOLVED")
    SupportTicket.objects.filter(pk=old.pk).update(resolved_at=timezone.now() - timedelta(days=8))
    assert services.close_resolved(7) == 1
    old.refresh_from_db(), recent.refresh_from_db()
    assert (old.status, recent.status) == ("CLOSED", "RESOLVED") and old.closed_at
    assert TicketEvent.objects.filter(ticket=old, data__auto=True).exists()


def test_commands_are_idempotent_and_report(departments):
    import io

    out = io.StringIO()
    call_command("seed_departments", stdout=out)
    assert "0 department(s) created" in out.getvalue()
    out = io.StringIO()
    call_command("close_resolved_tickets", stdout=out)
    assert "Closed 0 ticket(s)" in out.getvalue()


def test_admin_actions_go_through_the_workflow(alice, admin_user, departments):
    from django.contrib.admin.sites import AdminSite
    from django.test import RequestFactory

    from apps.support.admin import SupportTicketAdmin

    ticket = make_ticket(alice)
    request = RequestFactory().post("/")
    request.user = admin_user
    model_admin = SupportTicketAdmin(SupportTicket, AdminSite())
    model_admin.take_ticket(request, SupportTicket.objects.all())
    model_admin.start_work(request, SupportTicket.objects.all())
    ticket.refresh_from_db()
    assert (ticket.assigned_to, ticket.status) == (admin_user, "IN_PROGRESS")
    assert not model_admin.has_change_permission(request) and not model_admin.has_add_permission(request)
