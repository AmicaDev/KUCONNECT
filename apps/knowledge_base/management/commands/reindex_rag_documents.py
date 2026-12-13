from django.core.management.base import BaseCommand

from apps.knowledge_base.document_parser import digest_uploaded_document
from apps.knowledge_base.models import UploadedDocument


class Command(BaseCommand):
    help = "Re-digest and chunk uploaded Knowledge Base documents (PDF, CSV, TXT, MD) from stored files."

    def add_arguments(self, parser):
        parser.add_argument(
            "--include-archived",
            action="store_true",
            help="Also re-digest archived documents.",
        )

    def handle(self, *args, **options):
        qs = UploadedDocument.objects.all().order_by("id")
        if not options.get("include_archived"):
            qs = qs.filter(is_archived=False)

        total = 0
        ready = 0
        failed = 0
        for doc in qs:
            total += 1
            digest_uploaded_document(doc)
            if doc.status == UploadedDocument.DocStatus.READY:
                ready += 1
                self.stdout.write(
                    self.style.SUCCESS(
                        f"READY: [{doc.id}] {doc.title} ({doc.page_count} pages, {doc.chunk_count} chunks)"
                    )
                )
            else:
                failed += 1
                self.stdout.write(
                    self.style.WARNING(
                        f"FAILED: [{doc.id}] {doc.title} -> {doc.error_message}"
                    )
                )
        self.stdout.write(f"Done. Total={total}, Ready={ready}, Failed={failed}")
