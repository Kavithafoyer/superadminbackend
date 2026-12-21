"""Tests for declarative schemas, content validator, and media resolver."""

import copy

from django.test import TestCase

from foyertech_cms.constants import PAGE_SLUGS
from foyertech_cms.models import (
    FoyertechIndustry,
    FoyertechMedia,
    FoyertechPage,
    FoyertechService,
)
from foyertech_cms.schemas import (
    INDUSTRY_SCHEMA,
    SERVICE_SCHEMA,
    get_all_schemas,
    get_page_schema,
)
from foyertech_cms.schemas.base import validate_content
from foyertech_cms.services.media_resolver import (
    build_resolved_media_map,
    collect_media_ids,
    expand_content_media,
    find_referencing_documents,
    serialize_media_ref,
)


class SchemasAndValidatorTests(TestCase):
    def _create_media(self, suffix: str = "1") -> FoyertechMedia:
        return FoyertechMedia.objects.create(
            alt=f"Sample image {suffix}",
            filename=f"sample-{suffix}.png",
            r2_key=f"foyertech/sample-{suffix}.png",
            url=f"https://cdn.example.com/foyertech/sample-{suffix}.png",
            mime_type="image/png",
            filesize=2048,
            width=800,
            height=600,
        )

    def test_all_11_schemas_registered(self):
        all_schemas = get_all_schemas()
        self.assertIn("pages", all_schemas)
        self.assertIn("service", all_schemas)
        self.assertIn("industry", all_schemas)
        self.assertEqual(set(all_schemas["pages"].keys()), set(PAGE_SLUGS))
        self.assertEqual(len(all_schemas["pages"]), 11)
        self.assertIn("privacy-policy-page", all_schemas["pages"])
        self.assertIn("terms-of-service-page", all_schemas["pages"])
        self.assertIs(all_schemas["service"], SERVICE_SCHEMA)
        self.assertIs(all_schemas["industry"], INDUSTRY_SCHEMA)

        for slug in PAGE_SLUGS:
            schema = get_page_schema(slug)
            self.assertEqual(schema["slug"], slug)
            self.assertTrue(schema["title"])
            self.assertIsInstance(schema["tabs"], list)
            self.assertGreater(len(schema["tabs"]), 0)
            for tab in schema["tabs"]:
                self.assertIn("name", tab)
                self.assertIn("label", tab)
                self.assertIn("description", tab)
                self.assertIn("fields", tab)

        with self.assertRaises(KeyError):
            get_page_schema("nonexistent-page")

    def test_validate_hex_color_and_max_length(self):
        errors = validate_content(
            SERVICE_SCHEMA,
            {
                "theme": {
                    "accent": "not-a-hex",
                    "accentHover": "#A78BFA\n",
                },
                "hero": {
                    "headline": "A" * 61,  # maxLength is 60
                },
            },
            partial=True,
        )
        self.assertIn("theme.accent", errors)
        self.assertIn("theme.accentHover", errors)
        self.assertIn("hero.headline", errors)

        valid_errors = validate_content(
            SERVICE_SCHEMA,
            {
                "theme": {
                    "accent": "#A78BFA",
                    "accentHover": "#c4b5fd",
                },
                "hero": {
                    "headline": "A" * 60,
                },
            },
            partial=True,
        )
        self.assertEqual(valid_errors, {})

    def test_validate_partial_patch_ignores_omitted_tabs(self):
        home_schema = get_page_schema("home-page")

        # Full validation of an incomplete document fails on omitted minRows arrays
        full_errors = validate_content(
            home_schema,
            {"hero": {"headline": "Build Smarter Systems"}},
            partial=False,
        )
        self.assertNotEqual(full_errors, {})

        # Partial validation only checks top-level keys present in content
        partial_errors = validate_content(
            home_schema,
            {"hero": {"headline": "Build Smarter Systems"}},
            partial=True,
        )
        self.assertEqual(partial_errors, {})

    def test_validate_rejects_nonexistent_media_id(self):
        media = self._create_media("exists")
        home_schema = get_page_schema("home-page")

        errors = validate_content(
            home_schema,
            {
                "hero": {
                    "video": media.id,
                    "poster": 999999,
                },
            },
            partial=True,
        )
        self.assertNotIn("hero.video", errors)
        self.assertIn("hero.poster", errors)

        ok_errors = validate_content(
            home_schema,
            {
                "hero": {
                    "video": media.id,
                    "poster": None,
                },
            },
            partial=True,
        )
        self.assertEqual(ok_errors, {})

    def test_validate_service_callout_triplet(self):
        # All 3 blank -> valid
        self.assertEqual(
            validate_content(
                SERVICE_SCHEMA,
                {"framework": {"callout": {"text": "", "ctaLabel": "", "ctaHref": ""}}},
                partial=True,
            ),
            {},
        )

        # Only 1 filled -> invalid for the 2 missing keys
        partial_callout_errors = validate_content(
            SERVICE_SCHEMA,
            {
                "framework": {
                    "callout": {
                        "text": "Powered by Qintra QA",
                        "ctaLabel": "",
                        "ctaHref": "",
                    }
                }
            },
            partial=True,
        )
        self.assertIn("framework.callout.ctaLabel", partial_callout_errors)
        self.assertIn("framework.callout.ctaHref", partial_callout_errors)
        self.assertNotIn("framework.callout.text", partial_callout_errors)

        # All 3 filled -> valid
        self.assertEqual(
            validate_content(
                SERVICE_SCHEMA,
                {
                    "framework": {
                        "callout": {
                            "text": "Powered by Qintra QA",
                            "ctaLabel": "Explore Qintra",
                            "ctaHref": "/products/qintra",
                        }
                    }
                },
                partial=True,
            ),
            {},
        )

    def test_validate_select_and_array_bounds(self):
        services_page_schema = get_page_schema("services-page")
        errors = validate_content(
            services_page_schema,
            {
                "techStack": {
                    "columns": [
                        {
                            "label": "Frontend",
                            "items": [
                                {"name": "React", "icon": "react"},
                                {"name": "Unknown", "icon": "invalid-icon"},
                                {"name": "Unhashable", "icon": ["react"]},
                            ],
                        }
                    ]
                },
                "whyFoyer": {
                    "pillars": [
                        {"title": "Only One", "description": "Needs at least 2."}
                    ]
                },
            },
            partial=True,
        )
        self.assertIn("techStack.columns[0].items[1].icon", errors)
        self.assertIn("techStack.columns[0].items[2].icon", errors)
        self.assertNotIn("techStack.columns[0].items[0].icon", errors)
        self.assertIn("whyFoyer.pillars", errors)

    def test_expand_content_media_replaces_ids_and_handles_missing_id(self):
        hero_media = self._create_media("hero")
        product_media = self._create_media("product")
        home_schema = get_page_schema("home-page")

        original = {
            "hero": {
                "headline": "Welcome",
                "video": hero_media.id,
                "poster": 888888,  # missing / deleted
            },
            "products": {
                "products": [
                    {
                        "slugId": "pegatto",
                        "name": "Pegatto",
                        "image": product_media.id,
                    },
                    {
                        "slugId": "qintra",
                        "name": "Qintra",
                        "image": 777777,  # missing / deleted
                    },
                ]
            },
        }
        snapshot = copy.deepcopy(original)

        collected = collect_media_ids(home_schema, original)
        self.assertEqual(collected, {hero_media.id, 888888, product_media.id, 777777})

        resolved_map = build_resolved_media_map(collected)
        self.assertEqual(set(resolved_map.keys()), {str(hero_media.id), str(product_media.id)})
        self.assertEqual(resolved_map[str(hero_media.id)], serialize_media_ref(hero_media))

        expanded = expand_content_media(home_schema, original)
        # Original input is not mutated
        self.assertEqual(original, snapshot)

        self.assertEqual(expanded["hero"]["video"], serialize_media_ref(hero_media))
        self.assertIsNone(expanded["hero"]["poster"])
        self.assertEqual(
            expanded["products"]["products"][0]["image"],
            serialize_media_ref(product_media),
        )
        self.assertIsNone(expanded["products"]["products"][1]["image"])

    def test_find_referencing_documents_returns_affected_slugs_and_tags(self):
        shared_media = self._create_media("shared")
        other_media = self._create_media("other")

        FoyertechPage.objects.create(
            slug="about-page",
            title="About Us",
            content={
                "hero": {"image": shared_media.id},
                "leadership": {"founder": {"image": other_media.id}},
            },
        )
        FoyertechPage.objects.create(
            slug="home-page",
            title="Home Page",
            content={"companyIntro": {"image": other_media.id}},
        )
        FoyertechService.objects.create(
            slug="ai-automation",
            title="AI & Intelligent Automation",
            display_order=1,
            content={"hero": {"heroImage": shared_media.id}},
        )
        FoyertechIndustry.objects.create(
            slug="education",
            title="Education",
            display_order=1,
            content={"hero": {"heroImage": shared_media.id}},
        )

        refs = find_referencing_documents(shared_media.id)
        by_key = {(r["type"], r["slug"]): r["tags"] for r in refs}

        self.assertEqual(
            set(by_key.keys()),
            {
                ("page", "about-page"),
                ("service", "ai-automation"),
                ("industry", "education"),
            },
        )
        self.assertEqual(
            by_key[("page", "about-page")],
            ["global:about-page", "global:careers-page"],
        )
        self.assertEqual(
            by_key[("service", "ai-automation")],
            ["collection:services", "collection:services:ai-automation"],
        )
        self.assertEqual(
            by_key[("industry", "education")],
            ["collection:industries", "collection:industries:education"],
        )
