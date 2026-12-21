# Generated manually matching foyertech_cms/migrations/0002_foyertechemailsettings.py

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("foyertech_cms", "0003_alter_foyertechpage_slug"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="FoyertechBlogCategory",
            fields=[
                ("id", models.BigAutoField(primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("name", models.CharField(max_length=120, unique=True)),
                ("slug", models.SlugField(blank=True, max_length=140, unique=True)),
                ("description", models.TextField(blank=True, default="")),
                ("display_order", models.PositiveSmallIntegerField(default=1)),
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
                "verbose_name": "Foyertech Blog Category",
                "verbose_name_plural": "Foyertech Blog Categories",
                "db_table": "foyertech_cms_blog_category",
                "ordering": ["display_order", "name", "id"],
            },
        ),
        migrations.CreateModel(
            name="FoyertechBlogTag",
            fields=[
                ("id", models.BigAutoField(primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("name", models.CharField(max_length=100, unique=True)),
                ("slug", models.SlugField(blank=True, max_length=120, unique=True)),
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
                "verbose_name": "Foyertech Blog Tag",
                "verbose_name_plural": "Foyertech Blog Tags",
                "db_table": "foyertech_cms_blog_tag",
                "ordering": ["name", "id"],
            },
        ),
        migrations.CreateModel(
            name="FoyertechBlogAuthor",
            fields=[
                ("id", models.BigAutoField(primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("name", models.CharField(max_length=150)),
                ("slug", models.SlugField(blank=True, max_length=160, unique=True)),
                ("email", models.EmailField(max_length=254, unique=True)),
                (
                    "role",
                    models.CharField(
                        choices=[
                            ("super_admin", "Super Admin"),
                            ("admin", "Admin"),
                            ("editor", "Editor"),
                            ("contributor", "Contributor"),
                        ],
                        default="contributor",
                        max_length=32,
                    ),
                ),
                ("job_title", models.CharField(blank=True, default="", max_length=150)),
                ("credentials", models.CharField(blank=True, default="", max_length=300)),
                ("bio", models.TextField(blank=True, default="")),
                ("linkedin", models.CharField(blank=True, default="", max_length=500)),
                (
                    "avatar",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="blog_author_avatars",
                        to="foyertech_cms.foyertechmedia",
                    ),
                ),
                (
                    "created_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="foyertech_cms_foyertechblogauthor_created",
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
                "verbose_name": "Foyertech Blog Author",
                "verbose_name_plural": "Foyertech Blog Authors",
                "db_table": "foyertech_cms_blog_author",
                "ordering": ["name", "id"],
            },
        ),
        migrations.CreateModel(
            name="FoyertechBlogPost",
            fields=[
                ("id", models.BigAutoField(primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("title", models.CharField(max_length=255)),
                ("subtitle", models.CharField(blank=True, default="", max_length=300)),
                ("slug", models.SlugField(blank=True, max_length=255, unique=True)),
                ("excerpt", models.TextField(blank=True, default="")),
                ("content_html", models.TextField(blank=True, default="")),
                ("word_count", models.PositiveIntegerField(default=0)),
                ("read_time", models.CharField(blank=True, default="", max_length=60)),
                ("related_services", models.JSONField(blank=True, default=list)),
                ("related_products", models.JSONField(blank=True, default=list)),
                ("faq_items", models.JSONField(blank=True, default=list)),
                ("cta", models.JSONField(blank=True, default=dict)),
                (
                    "status",
                    models.CharField(
                        choices=[("draft", "Draft"), ("published", "Published")],
                        db_index=True,
                        default="draft",
                        max_length=20,
                    ),
                ),
                (
                    "published_at",
                    models.DateTimeField(blank=True, db_index=True, null=True),
                ),
                ("featured", models.BooleanField(default=False)),
                (
                    "primary_keyword",
                    models.CharField(blank=True, default="", max_length=120),
                ),
                (
                    "secondary_keywords",
                    models.CharField(blank=True, default="", max_length=300),
                ),
                (
                    "canonical_url",
                    models.CharField(blank=True, default="", max_length=500),
                ),
                ("meta_title", models.CharField(blank=True, default="", max_length=255)),
                ("meta_description", models.TextField(blank=True, default="")),
                (
                    "author",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="posts",
                        to="foyertech_cms.foyertechblogauthor",
                    ),
                ),
                (
                    "category",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="posts",
                        to="foyertech_cms.foyertechblogcategory",
                    ),
                ),
                (
                    "created_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="foyertech_cms_foyertechblogpost_created",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "featured_image",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="blog_post_featured_images",
                        to="foyertech_cms.foyertechmedia",
                    ),
                ),
                (
                    "meta_image",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="blog_post_meta_images",
                        to="foyertech_cms.foyertechmedia",
                    ),
                ),
                (
                    "tags",
                    models.ManyToManyField(
                        blank=True,
                        related_name="posts",
                        to="foyertech_cms.foyertechblogtag",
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
                "verbose_name": "Foyertech Blog Post",
                "verbose_name_plural": "Foyertech Blog Posts",
                "db_table": "foyertech_cms_blog_post",
                "ordering": ["-published_at", "-created_at", "-id"],
            },
        ),
    ]
