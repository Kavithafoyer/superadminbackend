from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('CRMSuperAdmin', '0053_purchase_payment_and_invoice'),
    ]

    operations = [
        migrations.AddField(
            model_name='activationqueuerequest',
            name='Approval_Status',
            field=models.CharField(blank=True, default='Pending', max_length=50, null=True),
        ),
        migrations.AddField(
            model_name='activationqueuerequest',
            name='Is_Approved',
            field=models.BooleanField(blank=True, default=False, null=True),
        ),
    ]
