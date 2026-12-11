from django.db import migrations, models
import django.utils.timezone


class Migration(migrations.Migration):
    dependencies = [
        ("CRMSuperAdmin", "0057_knowledgebase_models"),
        ("CRMSuperAdmin", "0063_referral_tracking_stages"),
    ]

    operations = [
        migrations.AlterField(
            model_name="leads",
            name="Created_Date",
            field=models.DateField(blank=True, default=django.utils.timezone.localdate, null=True),
        ),
        migrations.AlterField(
            model_name="deal",
            name="Created_Date",
            field=models.DateField(blank=True, default=django.utils.timezone.localdate, null=True),
        ),
        migrations.AlterField(
            model_name="deal",
            name="Won_Deal_Date",
            field=models.DateField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="referraltracking",
            name="Payout_Date",
            field=models.DateField(blank=True, null=True),
        ),
    ]
