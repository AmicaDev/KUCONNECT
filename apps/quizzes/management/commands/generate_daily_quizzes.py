from datetime import date
from django.core.management.base import BaseCommand

from apps.quizzes.ai_generator import generate_daily_quizzes_all


class Command(BaseCommand):
    help = "Generate daily 5-question AI quizzes for every registered Department, Course, and Course Unit."

    def add_arguments(self, parser):
        parser.add_argument("--date", type=str, default="", help="Optional YYYY-MM-DD quiz date.")
        parser.add_argument("--campus", type=str, default="Kampala University", help="Target campus tag.")
        parser.add_argument("--department-id", type=int, default=None, help="Optional Department ID filter.")

    def handle(self, *args, **options):
        target_date = None
        if options.get("date"):
            target_date = date.fromisoformat(options["date"])
        summary = generate_daily_quizzes_all(
            target_date=target_date,
            campus=options.get("campus") or "Kampala University",
            department_id=options.get("department_id"),
        )
        self.stdout.write(
            self.style.SUCCESS(
                f"Daily AI quizzes for {summary['date']}: {summary['created']} created, "
                f"{summary['existing']} already existed ({summary['total_units']} units total)."
            )
        )
