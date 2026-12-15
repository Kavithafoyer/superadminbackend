from django.db import migrations, models
import django.db.models.deletion


class AddFieldIfMissing(migrations.AddField):
    """Add column only if it does not already exist in the database table."""

    def database_forwards(self, app_label, schema_editor, from_state, to_state):
        model = to_state.apps.get_model(app_label, self.model_name)
        column = model._meta.get_field(self.name).column
        connection = schema_editor.connection
        with connection.cursor() as cursor:
            columns = connection.introspection.get_table_description(cursor, model._meta.db_table)
        if not any(existing.name == column for existing in columns):
            super().database_forwards(app_label, schema_editor, from_state, to_state)


class Migration(migrations.Migration):

    dependencies = [
        ('CRMSuperAdmin', '0058_sync_existing_schema_state'),
    ]

    operations = [
        AddFieldIfMissing(
            model_name='leads',
            name='Next_Followup_Date',
            field=models.DateField(blank=True, null=True),
        ),
        AddFieldIfMissing(
            model_name='leads',
            name='Product_Id',
            field=models.ForeignKey(
                blank=True,
                db_column='Product_Id',
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name='leads',
                to='CRMSuperAdmin.productmaster',
            ),
        ),
        AddFieldIfMissing(
            model_name='leads',
            name='Product_Name',
            field=models.CharField(blank=True, max_length=100, null=True),
        ),
    ]
