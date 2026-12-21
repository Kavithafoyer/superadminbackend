import copy

from django.core.management.base import BaseCommand
from django.db import transaction

from foyertech_cms.constants import (
    INDUSTRY_SLUGS,
    INDUSTRY_TITLES,
    PAGE_SLUGS,
    PAGE_TITLES,
    SERVICE_SLUGS,
    SERVICE_TITLES,
)
from foyertech_cms.legal_defaults import LEGAL_PAGE_DEFAULTS
from foyertech_cms.models import FoyertechIndustry, FoyertechPage, FoyertechService


def _seed_documents(model, slugs, titles, *, reset: bool, ordered: bool) -> tuple[int, int]:
    """Ensure canonical slug documents exist; return (created_count, reset_count)."""
    created_count = 0
    reset_count = 0

    for idx, slug in enumerate(slugs, start=1):
        default_content = (
            copy.deepcopy(LEGAL_PAGE_DEFAULTS[slug])
            if model is FoyertechPage and slug in LEGAL_PAGE_DEFAULTS
            else {}
        )
        defaults = {
            "title": titles[slug],
            "content": default_content,
        }
        if ordered:
            defaults["display_order"] = idx

        if reset:
            _, created = model.objects.update_or_create(slug=slug, defaults=defaults)
            if created:
                created_count += 1
            else:
                reset_count += 1
        else:
            _, created = model.objects.get_or_create(slug=slug, defaults=defaults)
            if created:
                created_count += 1

    return created_count, reset_count


class Command(BaseCommand):
    help = (
        "Idempotently seed the 11 FoyertechPage, 6 FoyertechService, and "
        "6 FoyertechIndustry canonical documents."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Reset existing documents' content to {} and restore canonical titles and display_order.",
        )

    def handle(self, *args, **options):
        reset = bool(options["reset"])

        with transaction.atomic():
            pages_created, pages_reset = _seed_documents(
                FoyertechPage, PAGE_SLUGS, PAGE_TITLES, reset=reset, ordered=False
            )
            services_created, services_reset = _seed_documents(
                FoyertechService, SERVICE_SLUGS, SERVICE_TITLES, reset=reset, ordered=True
            )
            industries_created, industries_reset = _seed_documents(
                FoyertechIndustry, INDUSTRY_SLUGS, INDUSTRY_TITLES, reset=reset, ordered=True
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded foyertech_cms (reset={reset}): "
                f"pages +{pages_created}/~{pages_reset}, "
                f"services +{services_created}/~{services_reset}, "
                f"industries +{industries_created}/~{industries_reset}."
            )
        )
