"""Install just the referral links on existing databases with legacy migration conflicts."""
from django.core.management.base import BaseCommand, CommandError
from django.db import DEFAULT_DB_ALIAS, connections
from django.db.migrations.recorder import MigrationRecorder

from CRMSuperAdmin.models import ReferralTracking


class Command(BaseCommand):
    help = "Install or check the three nullable referral master links from migration 0073."

    def add_arguments(self, parser):
        parser.add_argument("--database", default=DEFAULT_DB_ALIAS)
        parser.add_argument("--check", action="store_true", help="Only verify the schema and migration record.")

    def handle(self, *args, **options):
        db = connections[options["database"]]
        recorder = MigrationRecorder(db)
        applied = recorder.applied_migrations()
        migration = ("CRMSuperAdmin", "0073_referral_referrers")
        if ("CRMSuperAdmin", "0072_partner_recruitment_campaign") not in applied:
            raise CommandError("Migration 0072 must already be installed.")
        meta = ReferralTracking._meta
        fields = [meta.get_field("referrer_" + key) for key in ("partner", "customer", "employee")]
        with db.cursor() as cursor:
            tables = set(db.introspection.table_names(cursor))
            required = {meta.db_table, *(f.related_model._meta.db_table for f in fields)}
            if required - tables:
                raise CommandError(f"Missing tables: {sorted(required - tables)}")
            columns = {c.name: c for c in db.introspection.get_table_description(cursor, meta.db_table)}
            constraints = db.introspection.get_constraints(cursor, meta.db_table)
        missing = []
        for field in fields:
            if field.column not in columns:
                missing.append(field)
                continue
            target = (field.related_model._meta.db_table, field.target_field.column)
            if not columns[field.column].null_ok or not any(
                c["columns"] == [field.column] and c.get("foreign_key") == target for c in constraints.values()
            ):
                raise CommandError(f"Unexpected schema for {field.column}.")
        if migration in applied:
            if missing:
                raise CommandError("Migration 0073 is recorded but columns are missing.")
            self.stdout.write("Referral links verified.")
            return
        if options["check"]:
            raise CommandError("Migration 0073 is pending.")
        if not db.features.can_rollback_ddl:
            raise CommandError("Transactional schema changes are required.")
        with db.schema_editor(atomic=True) as editor:
            if db.vendor == "postgresql":
                editor.execute("SET LOCAL lock_timeout = '5s'")
            for field in missing:
                editor.add_field(ReferralTracking, field)
            recorder.record_applied(*migration)
        self.stdout.write("Installed referral links and recorded migration 0073.")
