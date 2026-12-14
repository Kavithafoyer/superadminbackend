from django.db import migrations, models
import django.db.models.deletion


class AddFieldIfMissing(migrations.AddField):
    """Allow the migration to run after the targeted legacy database repair."""

    def database_forwards(self, app_label, schema_editor, from_state, to_state):
        model = to_state.apps.get_model(app_label, self.model_name)
        column = model._meta.get_field(self.name).column
        connection = schema_editor.connection
        with connection.cursor() as cursor:
            columns = connection.introspection.get_table_description(cursor, model._meta.db_table)
        if not any(existing.name == column for existing in columns):
            super().database_forwards(app_label, schema_editor, from_state, to_state)


class Migration(migrations.Migration):
    dependencies = [('CRMSuperAdmin', '0055_activationqueuerequest_approval_fields')]

    operations = [
        AddFieldIfMissing(
            model_name='purchasepaymenttransaction',
            name='Invoice_Id',
            field=models.ForeignKey(
                blank=True, null=True, on_delete=django.db.models.deletion.PROTECT,
                related_name='payment_transactions', to='CRMSuperAdmin.purchaseinvoice',
            ),
        ),
        AddFieldIfMissing(
            model_name='purchasepaymenttransaction',
            name='Request_Key',
            field=models.UUIDField(blank=True, editable=False, null=True, unique=True),
        ),
    ]
