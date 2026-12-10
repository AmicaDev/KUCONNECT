"""Support ticket rules. Every change goes through here (API, admin, commands)."""
import logging
from datetime import timedelta

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from apps.accounts import audit, roles
from apps.accounts.models import User

from . import emails, routing, summaries
from .models import Department, SupportTicket, TicketCounter, TicketEvent

logger = logging.getLogger("ku.app")
Status, Priority, Kind = SupportTicket.Status, SupportTicket.Priority, TicketEvent.Kind

TRANSITIONS = {
    Status.OPEN: {Status.IN_PROGRESS, Status.WAITING_FOR_STUDENT, Status.RESOLVED, Status.CLOSED},
    Status.IN_PROGRESS: {Status.OPEN, Status.WAITING_FOR_STUDENT, Status.RESOLVED, Status.CLOSED},
    Status.WAITING_FOR_STUDENT: {Status.OPEN, Status.IN_PROGRESS, Status.RESOLVED, Status.CLOSED},
    Status.RESOLVED: {Status.OPEN, Status.IN_PROGRESS, Status.CLOSED},
    Status.CLOSED: set(),
}
REQUESTER_PRIORITIES = {Priority.LOW, Priority.NORMAL}  # staff decide anything higher
UNSET = object()

STATUS_MESSAGES = {
    Status.IN_PROGRESS: "We have started working on your request.",
    Status.WAITING_FOR_STUDENT: "We need more information from you. Please reply to continue.",
    Status.RESOLVED: "We believe your request is resolved. Reply if you still need help.",
    Status.CLOSED: "Your request is now closed.",
}


# ------------------------------------------------------------------ visibility


def ensure_default_departments() -> list[Department]:
    """Seed core Kampala University support offices if none are configured yet."""
    existing = list(Department.objects.filter(is_active=True))
    if existing:
        return existing
    defaults = [
        ("finance", "Finance & Bursar", "Tuition fees, bank accounts, financial clearance, and statements.", 1),
        ("registry", "Academic Registry", "Missing marks, exam permits, transcripts, retakes, and registration.", 2),
        ("ict", "ICT Directorate", "Student portal access, email resets, and technical support.", 3),
        ("admissions", "Admissions Office", "Applications, admission letters, and programme transfers.", 4),
        ("student-affairs", "Student Support Desk", "General campus inquiries, hostels, and welfare.", 5),
    ]
    for slug, name, desc, order in defaults:
        Department.objects.get_or_create(
            slug=slug,
            defaults={"name": name, "description": desc, "sort_order": order, "is_active": True},
        )
    return list(Department.objects.filter(is_active=True))


def is_staff(user) -> bool:
    return bool(user and user.is_authenticated and user.role in roles.STAFF_ROLES)


def visible_tickets(user):
    """Administrators and unassigned Escalation Desk staff see all tickets; department-scoped staff see their dept; students see their own."""
    qs = SupportTicket.objects.select_related("department", "assigned_to")
    if user.role in roles.ADMIN_ROLES:
        return qs
    if user.role in roles.STAFF_ROLES:
        has_dept = user.department_memberships.exists()
        if not has_dept:
            return qs
        return qs.filter(Q(department__members__user=user) | Q(assigned_to=user)).distinct()
    return qs.filter(user=user)


def _require_staff_for(ticket, actor):
    if not is_staff(actor) or not visible_tickets(actor).filter(pk=ticket.pk).exists():
        raise PermissionDenied("You do not have permission to manage this ticket.")


def _event(ticket, kind, actor=None, body="", data=None, internal=False):
    return TicketEvent.objects.create(ticket=ticket, kind=kind, body=body, data=data or {}, internal=internal,
                                      actor=actor if getattr(actor, "is_authenticated", False) else None)


def _provider():
    try:
        from apps.chatbot import orchestrator
        from apps.chatbot.models import AISettings

        return orchestrator.get_provider(AISettings.load())
    except Exception:  # noqa: BLE001
        return None


# ------------------------------------------------------------------ creating


def next_number() -> str:
    year = timezone.localdate().year
    with transaction.atomic():
        counter, _ = TicketCounter.objects.select_for_update().get_or_create(year=year)
        counter.last_number += 1
        counter.save(update_fields=["last_number"])
    return f"KU-{year}-{counter.last_number:06d}"


def create_ticket(*, user, data: dict, session=None) -> SupportTicket:
    """Create a ticket for a signed-in user or a guest. `session` must already be checked as the caller's own."""
    departments = ensure_default_departments()
    by_slug = {d.slug: d for d in departments}
    subject, description = data["subject"].strip(), data["description"].strip()

    if data.get("department"):
        department, source = by_slug.get(data["department"]), "user"
        if department is None:
            raise ValidationError({"department": ["Choose one of the listed departments."]})
    else:
        slug, source = routing.route(f"{subject}\n{description}", list(by_slug), provider=_provider())
        department = by_slug[slug]

    if user is not None and user.is_authenticated:
        name, email = user.display_name, user.email
    else:
        name, email, user = data["requester_name"].strip(), data["requester_email"].strip().lower(), None
    priority = data.get("priority") if data.get("priority") in REQUESTER_PRIORITIES else Priority.NORMAL
    chat = session if data.get("include_conversation") else None

    with transaction.atomic():
        number = next_number()
        ticket = SupportTicket.objects.create(
            number=number, user=user, requester_name=name, requester_email=email,
            student_number=data.get("student_number", "") or "", subject=subject, description=description,
            department=department, priority=priority, session=chat, include_conversation=chat is not None,
            conversation_excerpt=summaries.conversation_excerpt(chat) if chat else "",
            ai_summary=summaries.build_summary(number=number, department_name=department.name,
                                               description=description, session=chat),
            routing_source=source,
        )
        _event(ticket, Kind.CREATED, user, data={"department": department.slug, "routing": source})
    emails.ticket_created(ticket)
    return ticket


# ------------------------------------------------------------------ staff changes


def _check_assignee(username, department):
    assignee = User.objects.filter(username=username, is_active=True).first()
    if assignee is None or assignee.role not in roles.STAFF_ROLES:
        raise ValidationError({"assigned_to": ["Choose an active staff member."]})
    if assignee.role not in roles.ADMIN_ROLES and not department.members.filter(user=assignee).exists():
        raise ValidationError({"assigned_to": ["That person does not work this department's tickets."]})
    return assignee


def update_ticket(ticket, actor, *, status=None, priority=None, department_slug=None, assignee=UNSET):
    """Change status, priority, department or assignee, recording each change."""
    _require_staff_for(ticket, actor)
    notices = []
    with transaction.atomic():
        ticket = SupportTicket.objects.select_for_update().select_related("department").get(pk=ticket.pk)
        before = {"status": ticket.status, "priority": ticket.priority, "department": ticket.department.slug,
                  "assigned_to": ticket.assigned_to.username if ticket.assigned_to_id else None}

        if department_slug and department_slug != ticket.department.slug:
            department = Department.objects.filter(slug=department_slug, is_active=True).first()
            if department is None:
                raise ValidationError({"department": ["Unknown department."]})
            ticket.department, ticket.routing_source = department, "staff"
            _event(ticket, Kind.DEPARTMENT, actor, data={"from": before["department"], "to": department.slug})
            if ticket.assigned_to_id and assignee is UNSET:  # the old assignee may not work the new department
                assignee = None
        if priority and priority != ticket.priority:
            _event(ticket, Kind.PRIORITY, actor, data={"from": ticket.priority, "to": priority})
            ticket.priority = priority
        if assignee is not UNSET:
            new = _check_assignee(assignee, ticket.department) if assignee else None
            if (new.pk if new else None) != ticket.assigned_to_id:
                _event(ticket, Kind.ASSIGNED, actor, data={"to": new.username if new else None})
                ticket.assigned_to = new
                if new:
                    notices.append(emails.assigned)
        if status and status != ticket.status:
            if status not in TRANSITIONS[ticket.status]:
                raise ValidationError({"status": [f"A {ticket.get_status_display().lower()} ticket cannot become "
                                                  f"{SupportTicket.Status(status).label.lower()}."]})
            _event(ticket, Kind.STATUS, actor, data={"from": ticket.status, "to": status})
            now = timezone.now()
            if status == Status.RESOLVED:
                ticket.resolved_at = now
            elif status == Status.CLOSED:
                ticket.closed_at = now
            elif ticket.status in (Status.RESOLVED, Status.CLOSED):
                ticket.resolved_at = ticket.closed_at = None
            ticket.status = status
            if status in STATUS_MESSAGES:
                notices.append(lambda t, m=STATUS_MESSAGES[status]: emails.status_changed(t, m))
        ticket.save()
        after = {"status": ticket.status, "priority": ticket.priority, "department": ticket.department.slug,
                 "assigned_to": ticket.assigned_to.username if ticket.assigned_to_id else None}
        if after != before:
            audit.record("support.ticket_changed", actor=actor, obj=ticket,
                         previous={k: v for k, v in before.items() if v != after[k]},
                         new={k: v for k, v in after.items() if v != before[k]})
    for notify in notices:
        notify(ticket)
    return ticket


def add_comment(ticket, actor, body: str, internal: bool = False):
    """Staff reply or note, or the requester's reply."""
    body = (body or "").strip()
    if not body:
        raise ValidationError({"body": ["Write something first."]})
    staff = is_staff(actor) and visible_tickets(actor).filter(pk=ticket.pk).exists()
    if not staff and ticket.user_id != actor.pk:
        raise NotFound()
    with transaction.atomic():
        ticket = SupportTicket.objects.select_for_update().select_related("department").get(pk=ticket.pk)
        if staff:
            event = _event(ticket, Kind.NOTE if internal else Kind.COMMENT, actor, body, internal=internal)
            if not internal:
                notify = lambda: emails.public_reply(ticket, body)  # noqa: E731
            else:
                notify = None
        else:
            if internal:
                raise ValidationError({"internal": ["Only staff can add internal notes."]})
            if ticket.status == Status.CLOSED:
                raise ValidationError({"status": ["This ticket is closed. Please open a new request."]})
            event = _event(ticket, Kind.COMMENT, actor, body)
            reopened = {Status.WAITING_FOR_STUDENT: Status.IN_PROGRESS, Status.RESOLVED: Status.OPEN}.get(ticket.status)
            if reopened:
                _event(ticket, Kind.STATUS, actor, data={"from": ticket.status, "to": reopened})
                ticket.status, ticket.resolved_at = reopened, None
                ticket.save(update_fields=["status", "resolved_at", "updated_at"])
            else:
                ticket.save(update_fields=["updated_at"])
            notify = lambda: emails.student_replied(ticket)  # noqa: E731
    if notify:
        notify()
    return event


def close_resolved(days: int, now=None) -> int:
    """Close tickets that have been resolved for `days` days. Returns how many."""
    cutoff = (now or timezone.now()) - timedelta(days=days)
    count = 0
    for ticket in SupportTicket.objects.filter(status=Status.RESOLVED, resolved_at__lte=cutoff):
        with transaction.atomic():
            ticket.status, ticket.closed_at = Status.CLOSED, timezone.now()
            ticket.save(update_fields=["status", "closed_at", "updated_at"])
            _event(ticket, Kind.STATUS, None, data={"from": Status.RESOLVED, "to": Status.CLOSED, "auto": True})
        count += 1
    return count
