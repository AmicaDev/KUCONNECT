from django.core.management.base import BaseCommand

from apps.knowledge_base.models import Category

# Structure only (no facts about the university), so it is safe in production.
CATEGORIES = ["Admissions", "Fees", "Programmes", "Accommodation", "Academics", "Campus", "ICT",
              "Library", "Scholarships", "Student Affairs", "General"]


class Command(BaseCommand):
    help = "Create the standard knowledge categories if they do not exist."

    def handle(self, *args, **options):
        created = 0
        for order, name in enumerate(CATEGORIES, start=1):
            _, was_created = Category.objects.get_or_create(name=name, defaults={"sort_order": order})
            created += was_created
        self.stdout.write(self.style.SUCCESS(f"{created} category(ies) created, {len(CATEGORIES) - created} already existed."))
