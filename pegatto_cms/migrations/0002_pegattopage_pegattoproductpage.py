# Generated manually matching pegatto_cms/migrations/0001_initial.py

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("pegatto_cms", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="PegattoPage",
            fields=[
                ("id", models.BigAutoField(primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "slug",
                    models.CharField(
                        choices=[
                            ("home-page", "Home Page"),
                            ("about-page", "About Us Page"),
                            ("products-page", "Products & Solutions Hub"),
                            ("partners-page", "Implementation Partners Page"),
                            ("contact-page", "Contact Us & Channel Guides"),
                            ("site-settings", "Site Settings & Footer"),
                        ],
                        max_length=64,
                        unique=True,
                    ),
                ),
                ("title", models.CharField(max_length=128)),
                ("content", models.JSONField(blank=True, default=dict)),
                (
                    "created_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="%(app_label)s_%(class)s_created",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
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
                "verbose_name": "Pegatto Page",
                "verbose_name_plural": "Pegatto Pages",
                "db_table": "pegatto_cms_page",
                "ordering": ["id"],
            },
        ),
        migrations.CreateModel(
            name="PegattoProductPage",
            fields=[
                ("id", models.BigAutoField(primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "slug",
                    models.CharField(
                        choices=[
                            ("education", "Pegatto Education"),
                            ("it", "Pegatto IT"),
                            ("retail", "Pegatto Retail"),
                            ("real-estate", "Pegatto Real Estate"),
                            ("people", "Pegatto People"),
                        ],
                        max_length=64,
                        unique=True,
                    ),
                ),
                ("title", models.CharField(max_length=128)),
                ("display_order", models.PositiveSmallIntegerField(default=1)),
                ("content", models.JSONField(blank=True, default=dict)),
                (
                    "created_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="%(app_label)s_%(class)s_created",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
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
                "verbose_name": "Pegatto Product Page",
                "verbose_name_plural": "Pegatto Product Pages",
                "db_table": "pegatto_cms_product_page",
                "ordering": ["display_order", "id"],
            },
        ),
    ]
