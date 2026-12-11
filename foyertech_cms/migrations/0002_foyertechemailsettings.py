# Generated manually matching foyertech_cms/migrations/0001_initial.py

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

import foyertech_cms.models


class Migration(migrations.Migration):

    dependencies = [
        ("foyertech_cms", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="FoyertechEmailSettings",
            fields=[
                ("id", models.BigAutoField(primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("enabled", models.BooleanField(default=True)),
                (
                    "recipient_emails",
                    models.JSONField(default=foyertech_cms.models._default_recipient_emails),
                ),
                ("notify_contact", models.BooleanField(default=True)),
                ("send_visitor_confirmation", models.BooleanField(default=True)),
                (
                    "updated_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="%(app_label)s_%(class)s_updated",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "verbose_name": "Foyertech Email Settings",
                "verbose_name_plural": "Foyertech Email Settings",
                "db_table": "foyertech_cms_email_settings",
            },
        ),
    ]
