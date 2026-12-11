from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("CRMSuperAdmin", "0062_deal_contact_email"),
    ]

    operations = [
        migrations.AlterField(
            model_name="referraltracking",
            name="Status",
            field=models.CharField(
                choices=[
                    ("Submitted", "Submitted"),
                    ("Contacted", "Contacted"),
                    ("Qualified", "Qualified"),
                    ("Demo Scheduled", "Demo Scheduled"),
                    ("Proposal Sent", "Proposal Sent"),
                    ("Converted", "Converted"),
                    ("Rejected", "Rejected"),
                    ("Expired", "Expired"),
                ],
                default="Submitted",
                max_length=1000,
            ),
        ),
    ]
