from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("CRMSuperAdmin", "0072_partner_recruitment_campaign"),
        ("partner", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    # Keep historic name-only records intact until a user selects the matching ID.
    operations = [
        migrations.AddField(
            model_name="referraltracking",
            name=field,
            field=models.ForeignKey(to=model, null=True, blank=True, related_name="+", on_delete=models.SET_NULL),
        )
        for field, model in (
            ("referrer_partner", "partner.partner"),
            ("referrer_customer", "CRMSuperAdmin.account"),
            ("referrer_employee", settings.AUTH_USER_MODEL),
        )
    ]
