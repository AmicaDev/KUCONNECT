from django.core.management.base import BaseCommand

from apps.knowledge_base import services


class Command(BaseCommand):
    help = "Mark verified or published knowledge as EXPIRED when its review date has passed."

    def handle(self, *args, **options):
        count = services.expire_overdue()
        self.stdout.write(self.style.SUCCESS(f"Expired {count} record(s)."))
