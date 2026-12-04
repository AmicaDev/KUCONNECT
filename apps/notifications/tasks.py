import logging
from celery import shared_task
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import send_mail

from .models import Notification

logger = logging.getLogger("ku.notifications")


@shared_task(name="apps.notifications.tasks.send_email_async")
def send_email_async(subject, recipient_list, body, html_message=None):
    """Deliver an email asynchronously through the configured backend."""
    try:
        from_email = getattr(settings, "DEFAULT_FROM_EMAIL", "KU Connect <noreply@ku.ac.ug>")
        sent = send_mail(
            subject=subject,
            message=body,
            from_email=from_email,
            recipient_list=recipient_list,
            html_message=html_message,
            fail_silently=False,
        )
        logger.info("Sent email '%s' to %d recipients", subject, len(recipient_list))
        return sent
    except Exception as exc:
        logger.exception("Failed to send email '%s' to %s: %s", subject, recipient_list, exc)
        raise exc


@shared_task(name="apps.notifications.tasks.create_notification_async")
def create_notification_async(user_id, title, message, category=Notification.Category.SYSTEM, link=""):
    """Create a persistent in-app notification for a user."""
    User = get_user_model()
    try:
        user = User.objects.get(pk=user_id)
        notif = Notification.objects.create(
            recipient=user,
            title=title,
            message=message,
            category=category,
            link=link,
        )
        return notif.id
    except User.DoesNotExist:
        logger.warning("create_notification_async called for non-existent user_id: %s", user_id)
        return None
