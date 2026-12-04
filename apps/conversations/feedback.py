"""Feedback on assistant answers."""
from django.db import IntegrityError, transaction
from rest_framework.exceptions import NotFound

from apps.core.privacy import redact_personal

from . import services
from .models import ChatMessage, Feedback


def submit_feedback(request, message_public_id, rating, reason="", comment=""):
    """Create or update the caller's feedback on one of their own assistant messages."""
    message = ChatMessage.objects.filter(
        public_id=message_public_id, sender=ChatMessage.Sender.ASSISTANT,
        session__in=services.sessions_for(request),
    ).first()
    if message is None:
        raise NotFound("That answer was not found.")
    owner = services.owner_filter(request)  # {"user": u} or {"guest_id": g}
    values = {"rating": rating, "reason": reason if rating == Feedback.Rating.DOWN else "",
              "comment": redact_personal(comment or "")[:500]}
    try:
        with transaction.atomic():
            feedback, _ = Feedback.objects.update_or_create(message=message, **owner, defaults=values)
    except IntegrityError:  # two quick clicks at once
        feedback = Feedback.objects.get(message=message, **owner)
    return feedback
