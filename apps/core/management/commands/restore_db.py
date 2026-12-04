import gzip
import os
import shutil
import subprocess
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Restores a database from a compressed backup archive."

    def add_arguments(self, parser):
        parser.add_argument("backup_file", help="Path to the .gz backup file to restore.")
        parser.add_argument(
            "--no-input",
            action="store_true",
            help="Do not prompt for user confirmation before overwriting database.",
        )

    def handle(self, *args, **options):
        backup_path = Path(options["backup_file"]).resolve()
        no_input = options["no_input"]

        if not backup_path.exists():
            raise CommandError(f"Backup file not found: {backup_path}")

        if not no_input:
            confirm = input(
                f"WARNING: This will overwrite data in '{settings.DATABASES['default']['NAME']}' with '{backup_path.name}'.\n"
                "Type 'yes' to proceed: "
            )
            if confirm.strip().lower() != "yes":
                self.stdout.write(self.style.WARNING("Database restore cancelled."))
                return

        db_config = settings.DATABASES["default"]
        engine = db_config.get("ENGINE", "")

        self.stdout.write(f"Restoring database from {backup_path}...")

        if "postgresql" in engine or "postgres" in engine:
            db_name = db_config.get("NAME")
            db_user = db_config.get("USER")
            db_host = db_config.get("HOST", "localhost")
            db_port = str(db_config.get("PORT", "5432"))

            env = os.environ.copy()
            if db_config.get("PASSWORD"):
                env["PGPASSWORD"] = db_config["PASSWORD"]

            cmd = ["psql", "-h", db_host, "-p", db_port, "-U", db_user, "-d", db_name]
            try:
                proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
                with gzip.open(backup_path, "rb") as gz:
                    shutil.copyfileobj(gz, proc.stdin)
                proc.stdin.close()
                err = proc.stderr.read()
                proc.wait()
                if proc.returncode != 0:
                    raise CommandError(f"psql restore failed (code {proc.returncode}): {err.decode('utf-8', 'replace')}")
            except FileNotFoundError:
                self.stdout.write(self.style.WARNING("psql CLI not found. Attempting loaddata if file is JSON."))
                self._load_data(backup_path)

        elif "sqlite" in engine:
            db_file = Path(db_config["NAME"])
            with gzip.open(backup_path, "rb") as f_in, open(db_file, "wb") as f_out:
                shutil.copyfileobj(f_in, f_out)
        else:
            self._load_data(backup_path)

        self.stdout.write(self.style.SUCCESS("Database restore completed successfully."))

    def _load_data(self, backup_path: Path):
        from django.core import management
        import tempfile

        with gzip.open(backup_path, "rt", encoding="utf-8") as gz:
            content = gz.read()
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tmp:
            tmp.write(content)
            tmp_path = tmp.name

        try:
            management.call_command("loaddata", tmp_path)
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
