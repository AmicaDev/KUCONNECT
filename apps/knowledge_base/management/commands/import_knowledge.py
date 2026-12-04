from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from rest_framework.exceptions import ValidationError

from apps.accounts import roles
from apps.accounts.models import User
from apps.knowledge_base import markdown_import


class Command(BaseCommand):
    help = (
        "Import the Markdown files in knowledge/ as DRAFT records. Never verifies or publishes, "
        "and never changes live content unless --allow-review-changes is given."
    )

    def add_arguments(self, parser):
        parser.add_argument("--actor", required=True,
                            help="Username of the knowledge manager recorded as the editor.")
        parser.add_argument("--path", default=str(settings.BASE_DIR / "knowledge"),
                            help="Directory containing the .md files (default: knowledge/).")
        parser.add_argument("--file", action="append", dest="files", metavar="NAME",
                            help="Import only this file (repeatable), for example ADMISSIONS.md.")
        parser.add_argument("--dry-run", action="store_true", help="Validate and report; write nothing.")
        parser.add_argument("--allow-review-changes", action="store_true",
                            help="Submit changed text for live records as a new version for review.")
        parser.add_argument("--skip-placeholders", action="store_true",
                            help="Do not import records that still contain [placeholders].")

    def handle(self, *args, **options):
        actor = User.objects.filter(username=options["actor"], is_active=True).first()
        if actor is None or actor.role not in roles.KNOWLEDGE_ROLES:
            raise CommandError("--actor must be an active user with a knowledge manager role.")
        try:
            report = markdown_import.import_directory(
                options["path"], actor, files=options["files"], dry_run=options["dry_run"],
                allow_review_changes=options["allow_review_changes"],
                skip_placeholders=options["skip_placeholders"],
            )
        except ValidationError as exc:
            raise CommandError(str(exc.detail)) from exc

        out = self.stdout.write
        if report.dry_run:
            out(self.style.WARNING("DRY RUN: nothing was written."))
        for f in report.files:
            kind = f" ({f.kind})" if f.kind else ""
            out(f"{f.name}{kind}: created {f.created}, updated {f.updated}, unchanged {f.unchanged}, "
                f"skipped {len(f.skipped)}, with placeholders {f.placeholder_records}")
            if f.note:
                out(f"  note: {f.note}")
            for line in f.skipped:
                out(self.style.WARNING(f"  skipped: {line}"))
            for line in f.warnings:
                out(self.style.WARNING(f"  warning: {line}"))
            for line in f.errors:
                out(self.style.ERROR(f"  ERROR: {line}"))
        out(f"Total: created {report.total('created')}, updated {report.total('updated')}, "
            f"unchanged {report.total('unchanged')}, sent to review {report.total('sent_to_review')}.")
        out("Imported records are DRAFT. Verify and publish them in the admin once filled in and checked.")
        if report.errors:
            raise CommandError(f"{len(report.errors)} error(s). Files with errors were not imported.")
