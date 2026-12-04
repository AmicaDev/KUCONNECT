from celery import shared_task

from . import services


@shared_task
def expire_overdue_records() -> int:
    """Schedule daily (Render cron job or Celery beat in Phase 11)."""
    return services.expire_overdue()
