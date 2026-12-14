from django.core.management.base import BaseCommand, CommandError
from django.db import DEFAULT_DB_ALIAS, connections

from CRMSuperAdmin.models import PurchaseInvoice, PurchasePaymentTransaction


class Command(BaseCommand):
    help = "Install the invoice link and retry key on existing purchase payment transactions."

    def add_arguments(self, parser):
        parser.add_argument("--database", default=DEFAULT_DB_ALIAS)
        parser.add_argument("--check", action="store_true", help="Verify schema without changing it.")

    def handle(self, *args, **options):
        connection = connections[options["database"]]
        if connection.vendor != "postgresql":
            raise CommandError("This repair command requires PostgreSQL.")

        model = PurchasePaymentTransaction
        table = model._meta.db_table
        fields = [model._meta.get_field(name) for name in ("Invoice_Id", "Request_Key")]

        def missing_fields():
            with connection.cursor() as cursor:
                tables = set(connection.introspection.table_names(cursor))
                if not {table, PurchaseInvoice._meta.db_table} <= tables:
                    raise CommandError("Purchase payment and invoice tables must already exist.")
                columns = {column.name for column in connection.introspection.get_table_description(cursor, table)}
                return [field for field in fields if field.column not in columns]

        if not options["check"]:
            with connection.schema_editor() as editor:
                editor.execute("SET LOCAL lock_timeout = '5s'")
                editor.execute(f"LOCK TABLE {editor.quote_name(table)} IN ACCESS EXCLUSIVE MODE")
                for field in missing_fields():
                    editor.add_field(model, field)

        missing = missing_fields()
        if missing:
            raise CommandError("Missing columns: " + ", ".join(field.column for field in missing))

        with connection.cursor() as cursor:
            constraints = connection.introspection.get_constraints(cursor, table)
        if not any(
            constraint["columns"] == ["Invoice_Id_id"]
            and constraint["foreign_key"] == (PurchaseInvoice._meta.db_table, "id")
            for constraint in constraints.values()
        ):
            raise CommandError("Missing invoice foreign key on Invoice_Id_id.")
        if not any(
            constraint["columns"] == ["Request_Key"] and constraint["unique"]
            for constraint in constraints.values()
        ):
            raise CommandError("Missing unique constraint on Request_Key.")
        self.stdout.write(self.style.SUCCESS(f"Invoice payment schema is ready on {connection.alias}."))
