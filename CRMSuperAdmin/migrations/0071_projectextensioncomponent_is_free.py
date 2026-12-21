from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('CRMSuperAdmin', '0070_merge_incident_profiles_and_invoice_tax'),
    ]

    operations = [
        migrations.AddField(
            model_name='projectextensioncomponent',
            name='Is_Free',
            field=models.BooleanField(default=False),
        ),
    ]
