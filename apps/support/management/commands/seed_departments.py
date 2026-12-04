from django.core.management.base import BaseCommand

from apps.support.models import Department

# Structure only: names and routing slugs. Add emails and members in the admin.
DEPARTMENTS = [
    ("Admissions", "admissions", "Applications, entry requirements and intakes"),
    ("Finance", "finance", "Tuition, fees, payments and receipts"),
    ("ICT Support", "ict", "Student portal, passwords, email and Wi-Fi"),
    ("Academic Registrar", "registrar", "Registration, results, transcripts and graduation"),
    ("Library", "library", "Library accounts and resources"),
    ("Accommodation", "accommodation", "Hostels and housing"),
    ("Student Affairs", "student-affairs", "Welfare, complaints and student life"),
    ("General Support", "general", "Anything else"),
]


class Command(BaseCommand):
    help = "Create the standard support departments if they do not exist."

    def handle(self, *args, **options):
        created = 0
        for order, (name, slug, description) in enumerate(DEPARTMENTS, start=1):
            _, was_created = Department.objects.get_or_create(
                slug=slug, defaults={"name": name, "description": description, "sort_order": order})
            created += was_created
        self.stdout.write(self.style.SUCCESS(f"{created} department(s) created, {len(DEPARTMENTS) - created} already existed."))
