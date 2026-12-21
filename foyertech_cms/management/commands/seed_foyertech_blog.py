"""Idempotent management command to seed Foyertech blog taxonomy, author, and starter posts."""

from django.core.management.base import BaseCommand
from django.db import transaction

from foyertech_cms.management.commands._seed_data_blog import (
    BLOG_CATEGORIES_SEED,
    BLOG_POSTS_SEED,
    BLOG_TAGS_SEED,
    resolve_abdul_author_defaults,
)
from foyertech_cms.models import (
    FoyertechBlogAuthor,
    FoyertechBlogCategory,
    FoyertechBlogPost,
    FoyertechBlogTag,
)
from foyertech_cms.services.blog_utils import format_slug


class Command(BaseCommand):
    help = (
        "Idempotently seed Foyertech blog categories, plain-label tags, "
        "Abdul author profile, and 2 SEO starter articles."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Simulate seeding inside a rolled-back transaction without writing rows.",
        )
        parser.add_argument(
            "--overwrite",
            action="store_true",
            help="Restore canonical seeded fields while preserving uploaded FoyertechMedia assets.",
        )

    def handle(self, *args, **options):
        dry_run = bool(options["dry_run"])
        overwrite = bool(options["overwrite"])

        author_defaults = resolve_abdul_author_defaults()

        counts = {
            "categories": [0, 0],
            "tags": [0, 0],
            "authors": [0, 0],
            "posts": [0, 0],
        }

        with transaction.atomic():
            categories_by_slug: dict[str, FoyertechBlogCategory] = {}
            for slug, name, description, display_order in BLOG_CATEGORIES_SEED:
                cat_defaults = {
                    "name": name,
                    "description": description,
                    "display_order": display_order,
                }
                if overwrite:
                    cat, created = FoyertechBlogCategory.objects.update_or_create(
                        slug=slug, defaults=cat_defaults
                    )
                    counts["categories"][0 if created else 1] += 1
                else:
                    cat, created = FoyertechBlogCategory.objects.get_or_create(
                        slug=slug, defaults=cat_defaults
                    )
                    if created:
                        counts["categories"][0] += 1
                categories_by_slug[slug] = cat

            tags_by_name: dict[str, FoyertechBlogTag] = {}
            for tag_name in BLOG_TAGS_SEED:
                tag_slug = format_slug(tag_name)
                if overwrite:
                    tag, created = FoyertechBlogTag.objects.update_or_create(
                        slug=tag_slug, defaults={"name": tag_name}
                    )
                    counts["tags"][0 if created else 1] += 1
                else:
                    tag = FoyertechBlogTag.objects.filter(name__iexact=tag_name).first()
                    if tag is None:
                        tag, created = FoyertechBlogTag.objects.get_or_create(
                            slug=tag_slug, defaults={"name": tag_name}
                        )
                        if created:
                            counts["tags"][0] += 1
                tags_by_name[tag_name] = tag

            author = FoyertechBlogAuthor.objects.filter(
                email__iexact=author_defaults["email"]
            ).first()
            if author is None:
                author = FoyertechBlogAuthor.objects.create(**author_defaults)
                counts["authors"][0] += 1
            elif overwrite:
                for field, value in author_defaults.items():
                    setattr(author, field, value)
                author.save()
                counts["authors"][1] += 1

            for spec in BLOG_POSTS_SEED:
                category = categories_by_slug[spec["category_slug"]]
                tag_objs = [tags_by_name[name] for name in spec["tag_names"]]
                post_defaults = {
                    "title": spec["title"],
                    "subtitle": spec["subtitle"],
                    "excerpt": spec["excerpt"],
                    "content_html": spec["content_html"],
                    "read_time": "",
                    "category": category,
                    "author": author,
                    "related_services": list(spec["related_services"]),
                    "related_products": list(spec["related_products"]),
                    "faq_items": list(spec["faq_items"]),
                    "cta": dict(spec["cta"]),
                    "status": spec["status"],
                    "featured": spec["featured"],
                    "primary_keyword": spec["primary_keyword"],
                    "secondary_keywords": spec["secondary_keywords"],
                    "meta_title": spec["meta_title"],
                    "meta_description": spec["meta_description"],
                }

                if overwrite:
                    post, created = FoyertechBlogPost.objects.update_or_create(
                        slug=spec["slug"], defaults=post_defaults
                    )
                    post.tags.set(tag_objs)
                    counts["posts"][0 if created else 1] += 1
                else:
                    post, created = FoyertechBlogPost.objects.get_or_create(
                        slug=spec["slug"], defaults=post_defaults
                    )
                    if created:
                        post.tags.set(tag_objs)
                        counts["posts"][0] += 1

            if dry_run:
                transaction.set_rollback(True)

        mode_parts = []
        if dry_run:
            mode_parts.append("dry-run")
        if overwrite:
            mode_parts.append("overwrite=True")
        mode_label = ", ".join(mode_parts) if mode_parts else "standard"

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded foyertech_cms blog ({mode_label}): "
                f"categories +{counts['categories'][0]}/~{counts['categories'][1]}, "
                f"tags +{counts['tags'][0]}/~{counts['tags'][1]}, "
                f"authors +{counts['authors'][0]}/~{counts['authors'][1]}, "
                f"posts +{counts['posts'][0]}/~{counts['posts'][1]}."
            )
        )
