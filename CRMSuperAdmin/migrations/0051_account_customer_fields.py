from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('CRMSuperAdmin', '0050_merge_20261130_1524'),
    ]

    operations = [
        migrations.AddField(
            model_name='account',
            name='Account_Status',
            field=models.CharField(blank=True, max_length=1000, null=True),
        ),
        migrations.AddField(
            model_name='account',
            name='Account_Classification',
            field=models.CharField(blank=True, max_length=1000, null=True),
        ),
        migrations.AddField(
            model_name='account',
            name='Primary_Product',
            field=models.CharField(blank=True, max_length=1000, null=True),
        ),
        migrations.AddField(
            model_name='account',
            name='Subscribed_Plan',
            field=models.CharField(blank=True, max_length=1000, null=True),
        ),
        migrations.AddField(
            model_name='account',
            name='Annual_Contract_ARR',
            field=models.CharField(blank=True, max_length=1000, null=True),
        ),
        migrations.AddField(
            model_name='account',
            name='Next_Renewal',
            field=models.CharField(blank=True, max_length=1000, null=True),
        ),
        migrations.AddField(
            model_name='account',
            name='Licensed_User_Seats',
            field=models.CharField(blank=True, max_length=1000, null=True),
        ),
        migrations.AddField(
            model_name='account',
            name='SLA_Tier',
            field=models.CharField(blank=True, max_length=1000, null=True),
        ),
        migrations.AddField(
            model_name='account',
            name='Description',
            field=models.CharField(blank=True, max_length=1000, null=True),
        ),
    ]
