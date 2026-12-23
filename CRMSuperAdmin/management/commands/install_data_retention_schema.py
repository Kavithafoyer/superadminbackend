from django.core.management.base import BaseCommand, CommandError
from django.db import DEFAULT_DB_ALIAS, connections, transaction
from django.db.migrations.recorder import MigrationRecorder

from CRMSuperAdmin.models import DataRetentionPolicy, DataRetentionPolicyAuditLog


class Command(BaseCommand):
    help = "Install DataRetentionPolicy and DataRetentionPolicyAuditLog tables."

    def add_arguments(self, parser):
        parser.add_argument("--database", default=DEFAULT_DB_ALIAS)
        parser.add_argument("--check", action="store_true", help="Verify schema without changing it.")

    def handle(self, *args, **options):
        alias = options["database"]
        connection = connections[alias]
        models_to_install = [DataRetentionPolicy, DataRetentionPolicyAuditLog]

        with connection.cursor() as cursor:
            existing_tables = set(connection.introspection.table_names(cursor))

        missing_models = [m for m in models_to_install if m._meta.db_table not in existing_tables]

        if options["check"]:
            if missing_models:
                raise CommandError(
                    "Missing Data Retention tables on "
                    f"{alias}: {', '.join(m._meta.db_table for m in missing_models)}"
                )
            self.stdout.write(self.style.SUCCESS(f"Data Retention schema is ready on {alias}."))
            return

        with transaction.atomic(using=alias):
            with connection.schema_editor() as editor:
                for model in missing_models:
                    editor.create_model(model)
                    self.stdout.write(f"Created table {model._meta.db_table}")

            recorder = MigrationRecorder(connection)
            applied = recorder.applied_migrations()
            if ("CRMSuperAdmin", "0078_data_retention_policies") not in applied:
                recorder.record_applied("CRMSuperAdmin", "0078_data_retention_policies")
                self.stdout.write("Recorded migration CRMSuperAdmin.0078_data_retention_policies")

        self.stdout.write(self.style.SUCCESS(f"Data Retention schema installed on {alias}."))
