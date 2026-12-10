from django.core.management.base import BaseCommand, CommandError
from django.db import DEFAULT_DB_ALIAS, connections, transaction
from django.db.migrations.recorder import MigrationRecorder

from CRMSuperAdmin.models import Campaign, DemoRequest


class Command(BaseCommand):
    help = "Create Demo_Requests and Campaign_Management tables and record 0057_demorequest_campaign."

    def add_arguments(self, parser):
        parser.add_argument("--database", default=DEFAULT_DB_ALIAS)
        parser.add_argument("--check", action="store_true", help="Verify tables without changing schema.")

    def handle(self, *args, **options):
        alias = options["database"]
        connection = connections[alias]
        models_to_create = [DemoRequest, Campaign]

        with connection.cursor() as cursor:
            tables = set(connection.introspection.table_names(cursor))

        missing_models = [m for m in models_to_create if m._meta.db_table not in tables]

        if options["check"]:
            if missing_models:
                missing_names = ", ".join(m._meta.db_table for m in missing_models)
                raise CommandError(f"Missing tables on {alias}: {missing_names}")
            self.stdout.write(self.style.SUCCESS(f"DemoRequest and Campaign tables are ready on {alias}."))
            return

        with transaction.atomic(using=alias):
            with connection.schema_editor() as editor:
                for model_cls in missing_models:
                    editor.create_model(model_cls)
                    self.stdout.write(f"Created table {model_cls._meta.db_table}")

            recorder = MigrationRecorder(connection)
            applied = recorder.applied_migrations()
            if ("CRMSuperAdmin", "0057_demorequest_campaign") not in applied:
                recorder.record_applied("CRMSuperAdmin", "0057_demorequest_campaign")
                self.stdout.write("Recorded migration CRMSuperAdmin.0057_demorequest_campaign")

        self.stdout.write(self.style.SUCCESS(f"DemoRequest and Campaign schema installed on {alias}."))
