import gzip
import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Creates a compressed database backup for disaster recovery and audits."

    def add_arguments(self, parser):
        parser.add_argument(
            "--output-dir",
            default="backups",
            help="Directory where backup files are saved (default: backups/).",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Validate configuration and output path without generating the backup.",
        )

    def handle(self, *args, **options):
        dry_run = options["dry_run"]
        output_dir = Path(options["output_dir"]).resolve()
        output_dir.mkdir(parents=True, exist_ok=True)

        db_config = settings.DATABASES["default"]
        engine = db_config.get("ENGINE", "")
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")

        self.stdout.write(f"Initiating database backup ({'DRY RUN' if dry_run else 'LIVE'})...")

        if "postgresql" in engine or "postgres" in engine:
            filename = f"ku_connect_pg_{timestamp}.sql.gz"
            filepath = output_dir / filename
            db_name = db_config.get("NAME")
            db_user = db_config.get("USER")
            db_host = db_config.get("HOST", "localhost")
            db_port = str(db_config.get("PORT", "5432"))

            self.stdout.write(f"Target file: {filepath}")
            if dry_run:
                self.stdout.write(self.style.SUCCESS("Dry run successful: PostgreSQL backup configuration valid."))
                return

            env = os.environ.copy()
            if db_config.get("PASSWORD"):
                env["PGPASSWORD"] = db_config["PASSWORD"]

            cmd = ["pg_dump", "-h", db_host, "-p", db_port, "-U", db_user, "-d", db_name]
            try:
                proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
                with gzip.open(filepath, "wb") as gz:
                    shutil.copyfileobj(proc.stdout, gz)
                proc.stdout.close()
                err = proc.stderr.read()
                proc.wait()
                if proc.returncode != 0:
                    raise CommandError(f"pg_dump failed (code {proc.returncode}): {err.decode('utf-8', 'replace')}")
            except FileNotFoundError:
                # If pg_dump CLI is not present in local test environment, perform Django dumpdata as fallback
                self.stdout.write(self.style.WARNING("pg_dump not found on PATH. Falling back to compressed dumpdata."))
                self._dump_data(filepath)

        elif "sqlite" in engine:
            filename = f"ku_connect_sqlite_{timestamp}.db.gz"
            filepath = output_dir / filename
            self.stdout.write(f"Target file: {filepath}")
            if dry_run:
                self.stdout.write(self.style.SUCCESS("Dry run successful: SQLite backup configuration valid."))
                return

            db_file = Path(db_config["NAME"])
            if not db_file.exists():
                raise CommandError(f"SQLite database file {db_file} does not exist.")

            with open(db_file, "rb") as f_in, gzip.open(filepath, "wb") as f_out:
                shutil.copyfileobj(f_in, f_out)
        else:
            filename = f"ku_connect_dump_{timestamp}.json.gz"
            filepath = output_dir / filename
            self.stdout.write(f"Target file: {filepath}")
            if dry_run:
                self.stdout.write(self.style.SUCCESS("Dry run successful: Universal dumpdata configuration valid."))
                return
            self._dump_data(filepath)

        self.stdout.write(self.style.SUCCESS(f"Database backup created successfully: {filepath}"))

    def _dump_data(self, filepath: Path):
        from django.core import management
        import io

        buf = io.StringIO()
        management.call_command("dumpdata", stdout=buf, exclude=["contenttypes", "auth.permission"])
        with gzip.open(filepath, "wt", encoding="utf-8") as gz:
            gz.write(buf.getvalue())
