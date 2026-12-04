from django.conf import settings
from django.core.management.base import BaseCommand

from apps.support import services


class Command(BaseCommand):
    help = "Close tickets that have been resolved for TICKET_AUTO_CLOSE_DAYS days. Schedule it daily."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=settings.TICKET_AUTO_CLOSE_DAYS)

    def handle(self, *args, **options):
        count = services.close_resolved(options["days"])
        self.stdout.write(self.style.SUCCESS(f"Closed {count} ticket(s)."))
