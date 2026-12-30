from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('CRMSuperAdmin', '0079_campaign_status_lookups')]

    operations = [
        migrations.AlterField(
            model_name='communicationtemplate',
            name='Status',
            field=models.CharField(
                choices=[('Active', 'Active'), ('Inactive', 'Inactive'), ('Draft', 'Draft')],
                default='Active',
                max_length=20,
            ),
        ),
    ]
