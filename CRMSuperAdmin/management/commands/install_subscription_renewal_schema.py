from django.core.management.base import BaseCommand, CommandError
from django.db import DEFAULT_DB_ALIAS, connections, transaction
from django.db.migrations.recorder import MigrationRecorder

from CRMSuperAdmin.models import RenewalReminderLog, Subscriptions


class Command(BaseCommand):
    help = "Install subscription renewal columns (Scheduled_Plan_Id, Renewal_Remarks) and RenewalReminderLog table."

    def add_arguments(self, parser):
        parser.add_argument("--database", default=DEFAULT_DB_ALIAS)
        parser.add_argument("--check", action="store_true", help="Verify schema without changing it.")

    def handle(self, *args, **options):
        alias = options["database"]
        connection = connections[alias]
        sub_table = Subscriptions._meta.db_table
        rem_table = RenewalReminderLog._meta.db_table
        fields = [Subscriptions._meta.get_field(name) for name in ("Scheduled_Plan_Id", "Renewal_Remarks")]

        with connection.cursor() as cursor:
            tables = set(connection.introspection.table_names(cursor))
            if sub_table not in tables:
                raise CommandError(f"Base table {sub_table} does not exist on {alias}.")
            sub_cols = {col.name for col in connection.introspection.get_table_description(cursor, sub_table)}

        missing_fields = [f for f in fields if f.column not in sub_cols]
        missing_reminder_table = rem_table not in tables

        if options["check"]:
            if missing_fields or missing_reminder_table:
                parts = [f"{sub_table}.{f.column}" for f in missing_fields]
                if missing_reminder_table:
                    parts.append(rem_table)
                raise CommandError(f"Missing renewal schema on {alias}: {', '.join(parts)}")
            self.stdout.write(self.style.SUCCESS(f"Subscription renewal schema is ready on {alias}."))
            return

        with transaction.atomic(using=alias):
            with connection.schema_editor() as editor:
                for field in missing_fields:
                    editor.add_field(Subscriptions, field)
                    self.stdout.write(f"Added {sub_table}.{field.column}")
                if missing_reminder_table:
                    editor.create_model(RenewalReminderLog)
                    self.stdout.write(f"Created table {rem_table}")

            recorder = MigrationRecorder(connection)
            applied = recorder.applied_migrations()
            if ("CRMSuperAdmin", "0057_subscription_renewal_workflow") not in applied:
                recorder.record_applied("CRMSuperAdmin", "0057_subscription_renewal_workflow")
                self.stdout.write("Recorded migration CRMSuperAdmin.0057_subscription_renewal_workflow")

        self.stdout.write(self.style.SUCCESS(f"Subscription renewal schema installed on {alias}."))
