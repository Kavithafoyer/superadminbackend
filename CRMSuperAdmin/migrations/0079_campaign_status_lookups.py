from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('CRMSuperAdmin', '0078_merge_20261223_0945')]

    operations = [
        migrations.AlterField(
            model_name='campaign', name='Status',
            field=models.CharField(max_length=50, default='Draft'),
        ),
        migrations.AlterField(
            model_name='partnerrecruitmentcampaign', name='Status',
            field=models.CharField(max_length=30, default='Planned'),
        ),
    ]
