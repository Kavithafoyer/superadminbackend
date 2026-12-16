from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("CRMSuperAdmin", "0066_country_currency"),
        ("tenant_management", "0004_sync_existing_schema_state"),
    ]
    operations = [
        migrations.AddField(
            model_name="incidentmaster",
            name="Affected_Profiles",
            field=models.ManyToManyField(
                blank=True, db_table="incident_affected_profiles",
                related_name="affected_incidents", to="tenant_management.tenantlifecycleprofile",
            ),
        ),
    ]
