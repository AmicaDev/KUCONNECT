import logging

from django.conf import settings
from django.core.mail import send_mail

logger = logging.getLogger("ku.app")


def _send(subject: str, body: str, recipients) -> bool:
    recipients = [r for r in dict.fromkeys(recipients) if r]
    if not recipients:
        return False
    try:
        send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, recipients, fail_silently=False)
        return True
    except Exception:  # noqa: BLE001 - email trouble must never block a ticket
        logger.exception("Support email failed")
        return False


def staff_recipients(ticket) -> list:
    if ticket.assigned_to_id and ticket.assigned_to.email:
        return [ticket.assigned_to.email]
    if ticket.department.email:
        return [ticket.department.email]
    members = [m.user.email for m in ticket.department.members.select_related("user") if m.user.email]
    return members or ([settings.SUPPORT_NOTIFY_EMAIL] if settings.SUPPORT_NOTIFY_EMAIL else [])


def ticket_created(ticket) -> None:
    _send(f"We received your request {ticket.number}",
          f"Hello {ticket.requester_name},\n\nWe have received your support request.\n\n"
          f"Ticket number: {ticket.number}\nSubject: {ticket.subject}\nHandled by: {ticket.department.name}\n\n"
          "A member of Kampala University staff will reply to this email address. Please keep the ticket number.\n",
          [ticket.requester_email])
    _send(f"New support ticket {ticket.number} ({ticket.department.name})",
          f"A new ticket needs attention.\n\nTicket: {ticket.number}\nSubject: {ticket.subject}\n"
          f"Priority: {ticket.get_priority_display()}\n\nOpen it in the staff tools to read the details.\n",
          staff_recipients(ticket))


def status_changed(ticket, headline: str) -> None:
    _send(f"Update on your request {ticket.number}",
          f"Hello {ticket.requester_name},\n\n{headline}\n\nTicket: {ticket.number}\nSubject: {ticket.subject}\n"
          f"Status: {ticket.get_status_display()}\n",
          [ticket.requester_email])


def public_reply(ticket, body: str) -> None:
    _send(f"Reply to your request {ticket.number}",
          f"Hello {ticket.requester_name},\n\nKU Support replied to your request ({ticket.subject}):\n\n"
          f"{body[:1500]}\n\nTicket: {ticket.number}\n", [ticket.requester_email])


def student_replied(ticket) -> None:
    _send(f"Requester replied on {ticket.number}",
          f"The requester added a reply to {ticket.number} ({ticket.subject}). Open the ticket to read it.\n",
          staff_recipients(ticket))


def assigned(ticket) -> None:
    if ticket.assigned_to_id and ticket.assigned_to.email:
        _send(f"Ticket {ticket.number} was assigned to you",
              f"Ticket {ticket.number} ({ticket.subject}) in {ticket.department.name} is now assigned to you.\n",
              [ticket.assigned_to.email])
