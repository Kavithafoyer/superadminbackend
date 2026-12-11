from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("CRMSuperAdmin", "0051_account_customer_fields"),
        ("CRMSuperAdmin", "0055_activationqueuerequest_approval_fields"),
    ]

    operations = [
        migrations.AddField(
            model_name="subscriptions",
            name="Suspended_Date",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="subscriptions",
            name="Suspension_Reason",
            field=models.TextField(blank=True, null=True),
        ),
        migrations.AlterField(
            model_name="subscriptions",
            name="status",
            field=models.CharField(
                blank=True,
                choices=[
                    ("pending_payment", "Pending Payment"),
                    ("trial", "Trial"),
                    ("active", "Active"),
                    ("grace_period", "Grace Period"),
                    ("suspended", "Suspended"),
                    ("expired", "Expired"),
                    ("cancelled", "Cancelled"),
                ],
                max_length=20,
                null=True,
            ),
        ),
    ]
