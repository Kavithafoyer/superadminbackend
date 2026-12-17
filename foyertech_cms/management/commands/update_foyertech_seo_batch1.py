"""Idempotent management command to sync Batch 1 SEO metadata across all 20 CMS documents."""

import copy
from collections.abc import Callable
from typing import Any

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from foyertech_cms.models import FoyertechIndustry, FoyertechPage, FoyertechService
from foyertech_cms.schemas import (
    INDUSTRY_SCHEMA,
    SERVICE_SCHEMA,
    get_page_schema,
    validate_content,
)

PHONE_REPLACEMENTS: tuple[tuple[str, str], ...] = (
    ("tel:+919962054567", "tel:+919840954469"),
    ("+91 99620 54567", "+91 98409 54469"),
)

PAGE_SEO_UPDATES: dict[str, dict[str, str]] = {
    "home-page": {
        "metaTitle": "Foyer Technology | AI Automation & Custom Software",
        "metaDescription": (
            "Established in 2011 in Chennai, Foyer Technology builds AI automation, "
            "custom software, QA testing, and SaaS platforms including Pegatto and Qintra."
        ),
    },
    "about-page": {
        "title": "About Foyer Technology | Software Engineering Since 2011",
        "description": (
            "Learn about Foyer Technology Pvt. Ltd., founded in 2011 in Chennai by "
            "N. R. Patnaik. We deliver enterprise software, AI automation, and SaaS products."
        ),
    },
    "services-page": {
        "title": "IT Services, AI & Software Engineering | Foyer Technology",
        "description": (
            "Explore Foyer Technology services: AI automation, custom software development, "
            "QA testing, SaaS engineering, data analytics, and IT consulting in Chennai."
        ),
    },
    "industries-page": {
        "title": "Industry Software & AI Solutions | Foyer Technology",
        "description": (
            "Explore industry software and AI solutions from Foyer Technology for "
            "education, manufacturing, retail, real estate, HR and workforce, and IT services."
        ),
    },
    "pegatto-page": {
        "title": "Pegatto Business Automation Suite | Foyer Technology",
        "description": (
            "Explore Pegatto by Foyer Technology: a modular software suite for CRM, "
            "Education, People HRMS, Retail, Real Estate, and IT Services with ERP integration."
        ),
    },
    "qintra-page": {
        "title": "Qintra AI Software Testing Platform | Foyer Technology",
        "description": (
            "Accelerate QA with Qintra by Foyer Technology: AI-assisted test design, "
            "self-healing Playwright and Cypress automation, API testing, and defect tracking."
        ),
    },
    "careers-page": {
        "title": "Careers in Chennai | Engineering & Tech | Foyer Technology",
        "description": (
            "Explore careers at Foyer Technology in Chennai across software engineering, "
            "solution architecture, QA testing, product development, and IT consulting."
        ),
    },
    "contact-page": {
        "title": "Contact Foyer Technology | Software & AI | Chennai",
        "description": (
            "Contact Foyer Technology in Perungudi, Chennai for custom software, "
            "AI automation, QA testing, SaaS engineering, or Pegatto and Qintra product demos."
        ),
    },
}

SERVICE_SEO_UPDATES: dict[str, dict[str, str]] = {
    "ai-automation": {
        "title": "AI Automation & Enterprise AI Agents | Foyer Technology",
        "description": (
            "Automate enterprise workflows with Foyer Technology AI agents, conversational AI, "
            "document processing, and predictive analytics with privacy oversight."
        ),
    },
    "custom-software-development": {
        "title": "Custom Software Development Services | Foyer Technology",
        "description": (
            "Build scalable web, mobile, and enterprise applications with Foyer Technology. "
            "API integration, legacy modernization, and cloud-ready software delivery."
        ),
    },
    "software-testing": {
        "title": "Software Testing & QA Engineering | Foyer Technology",
        "description": (
            "Improve release quality with Foyer Technology functional testing, test automation, "
            "API and performance testing, and AI-assisted QA powered by Qintra."
        ),
    },
    "saas-product-engineering": {
        "title": "SaaS Product Engineering Services | Foyer Technology",
        "description": (
            "Turn product ideas into scalable multi-tenant SaaS platforms with Foyer Technology. "
            "Strategy, MVP builds, cloud architecture, and AI feature engineering."
        ),
    },
    "data-analytics": {
        "title": "Data Analytics & Business Intelligence | Foyer Technology",
        "description": (
            "Turn business data into decisions with Foyer Technology BI dashboards, "
            "ETL data integration, automated reporting, and predictive analytics solutions."
        ),
    },
    "it-consulting": {
        "title": "IT Consulting & Digital Transformation | Foyer Technology",
        "description": (
            "Align technology with business goals through Foyer Technology IT strategy, "
            "enterprise architecture, cloud modernization, and process automation advisory."
        ),
    },
}

INDUSTRY_SEO_UPDATES: dict[str, dict[str, str]] = {
    "education": {
        "title": "Education ERP & School Software | Foyer Technology",
        "description": (
            "Streamline school and college operations with Foyer Technology and Pegatto "
            "Education: admissions, attendance, academics, fees, and parent communication."
        ),
    },
    "manufacturing": {
        "title": "Manufacturing ERP & Plant Automation | Foyer Technology",
        "description": (
            "Modernize plant operations with Foyer Technology custom manufacturing ERP, "
            "procurement, inventory, production tracking, quality workflows, and analytics."
        ),
    },
    "retail": {
        "title": "Retail Management & POS Software | Foyer Technology",
        "description": (
            "Unify retail stores and warehouses with Pegatto Retail by Foyer Technology: "
            "POS billing, inventory control, vendor orders, loyalty, and AI forecasting."
        ),
    },
    "real-estate": {
        "title": "Real Estate CRM & Property Software | Foyer Technology",
        "description": (
            "Connect property sales from enquiry to handover with Pegatto Real Estate: "
            "lead tracking, site visits, unit booking, milestone billing, and collections."
        ),
    },
    "hr-workforce": {
        "title": "HR, Payroll & Workforce Software | Foyer Technology",
        "description": (
            "Automate HR and payroll with Pegatto People by Foyer Technology: recruitment, "
            "onboarding, biometric attendance, statutory payroll, and self-service."
        ),
    },
    "it-technology": {
        "title": "IT Delivery & Project Management Software | Foyer Technology",
        "description": (
            "Manage IT service delivery with Pegatto IT by Foyer Technology: opportunity "
            "tracking, Agile sprints, resource planning, Qintra QA, and milestone billing."
        ),
    },
}


def _replace_dormant_phone(value: Any) -> Any:
    """Recursively replace dormant Chennai phone strings inside JSON-like values."""
    if isinstance(value, str):
        updated = value
        for old, new in PHONE_REPLACEMENTS:
            updated = updated.replace(old, new)
        return updated
    if isinstance(value, list):
        return [_replace_dormant_phone(item) for item in value]
    if isinstance(value, dict):
        return {key: _replace_dormant_phone(val) for key, val in value.items()}
    return value


def _build_updated_content(
    content: Any,
    seo_fields: dict[str, str],
    *,
    clean_phone: bool,
) -> dict[str, Any]:
    """Return a deep-copied content dict with merged SEO fields and optional phone cleanup."""
    updated: dict[str, Any] = copy.deepcopy(content) if isinstance(content, dict) else {}
    if clean_phone:
        updated = _replace_dormant_phone(updated)

    existing_seo = updated.get("seo")
    merged_seo: dict[str, Any] = (
        copy.deepcopy(existing_seo) if isinstance(existing_seo, dict) else {}
    )
    merged_seo.update(seo_fields)
    updated["seo"] = merged_seo
    return updated


class Command(BaseCommand):
    help = (
        "Idempotently sync Batch 1 SEO titles/descriptions across the 8 content "
        "FoyertechPage, 6 FoyertechService, and 6 FoyertechIndustry documents, and "
        "clean dormant +91 99620 54567 references in industry documents."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Preview planned SEO and phone updates without writing to the database.",
        )

    def _sync_group(
        self,
        *,
        doc_label: str,
        model: Any,
        updates: dict[str, dict[str, str]],
        schema_getter: Callable[[str], dict[str, Any]],
        clean_phone: bool,
        dry_run: bool,
    ) -> tuple[int, int, int]:
        """Validate and sync a group of CMS documents; return (updated, unchanged, missing)."""
        updated_count = 0
        unchanged_count = 0
        missing_count = 0

        existing_docs = {
            doc.slug: doc for doc in model.objects.filter(slug__in=updates.keys())
        }

        for slug, seo_fields in updates.items():
            doc = existing_docs.get(slug)
            if doc is None:
                missing_count += 1
                self.stderr.write(
                    self.style.WARNING(
                        f"Missing {doc_label} document for slug {slug!r}; skipping."
                    )
                )
                continue

            original_content = doc.content if isinstance(doc.content, dict) else {}
            updated_content = _build_updated_content(
                original_content,
                seo_fields,
                clean_phone=clean_phone,
            )

            errors = validate_content(schema_getter(slug), updated_content, partial=True)
            if errors:
                raise CommandError(
                    f"Schema validation failed for {doc_label} {slug!r}: {errors}"
                )

            if updated_content == original_content:
                unchanged_count += 1
                self.stdout.write(f"  [unchanged] {doc_label}:{slug}")
                continue

            updated_count += 1
            action = "would update" if dry_run else "updated"
            self.stdout.write(f"  [{action}] {doc_label}:{slug}")

            if not dry_run:
                doc.content = updated_content
                doc.save(update_fields=["content", "updated_at"])

        return updated_count, unchanged_count, missing_count

    def handle(self, *args, **options):
        dry_run = bool(options["dry_run"])

        groups: tuple[
            tuple[
                str,
                str,
                Any,
                dict[str, dict[str, str]],
                Callable[[str], dict[str, Any]],
                bool,
            ],
            ...,
        ] = (
            ("page", "pages", FoyertechPage, PAGE_SEO_UPDATES, get_page_schema, False),
            (
                "service",
                "services",
                FoyertechService,
                SERVICE_SEO_UPDATES,
                lambda _slug: SERVICE_SCHEMA,
                False,
            ),
            (
                "industry",
                "industries",
                FoyertechIndustry,
                INDUSTRY_SEO_UPDATES,
                lambda _slug: INDUSTRY_SCHEMA,
                True,
            ),
        )

        counts: list[tuple[str, tuple[int, int, int]]] = []
        with transaction.atomic():
            for doc_label, plural_label, model, updates, schema_getter, clean_phone in groups:
                counts.append(
                    (
                        plural_label,
                        self._sync_group(
                            doc_label=doc_label,
                            model=model,
                            updates=updates,
                            schema_getter=schema_getter,
                            clean_phone=clean_phone,
                            dry_run=dry_run,
                        ),
                    )
                )

        mode_label = "Dry-run" if dry_run else "Applied"
        summary_parts = [
            f"{plural_label} ~{u}/={unchanged}/!{missing}"
            for plural_label, (u, unchanged, missing) in counts
        ]
        self.stdout.write(
            self.style.SUCCESS(
                f"{mode_label} Batch 1 SEO sync: {', '.join(summary_parts)}."
            )
        )
