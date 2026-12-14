from django.db import IntegrityError
from django.test import TestCase

from pegatto_cms.constants import (
    PAGE_SLUG_CHOICES,
    PAGE_TITLES,
    PRODUCT_PAGE_META,
    PRODUCT_PAGE_SLUG_CHOICES,
)
from pegatto_cms.models import PegattoMedia, PegattoPage, PegattoProductPage


def _collect_field_names(fields: list[dict]) -> set[str]:
    names: set[str] = set()
    for field in fields:
        if "name" in field:
            names.add(field["name"])
        if field.get("fields"):
            names.update(_collect_field_names(field["fields"]))
    return names


class PegattoStaticPageModelTests(TestCase):
    def test_page_and_product_constants_match_spec(self):
        self.assertEqual(
            list(PAGE_TITLES.keys()),
            [
                "home-page",
                "about-page",
                "products-page",
                "partners-page",
                "contact-page",
                "site-settings",
            ],
        )
        self.assertEqual([slug for slug, _ in PAGE_SLUG_CHOICES], list(PAGE_TITLES.keys()))
        self.assertEqual(
            [slug for slug, _ in PRODUCT_PAGE_SLUG_CHOICES],
            ["education", "it", "retail", "real-estate", "people"],
        )
        self.assertEqual([item["order"] for item in PRODUCT_PAGE_META], [1, 2, 3, 4, 5])

    def test_page_slug_is_unique_and_defaults_content_dict(self):
        page = PegattoPage.objects.create(slug="home-page", title="Home Page")
        self.assertEqual(page.content, {})
        self.assertEqual(str(page), "Home Page (home-page)")

        with self.assertRaises(IntegrityError):
            PegattoPage.objects.create(slug="home-page", title="Duplicate")

    def test_product_page_ordering_and_uniqueness(self):
        PegattoProductPage.objects.create(
            slug="people", title="Pegatto People", display_order=5
        )
        PegattoProductPage.objects.create(
            slug="education", title="Pegatto Education", display_order=1
        )
        slugs = list(PegattoProductPage.objects.values_list("slug", flat=True))
        self.assertEqual(slugs, ["education", "people"])

        with self.assertRaises(IntegrityError):
            PegattoProductPage.objects.create(
                slug="education", title="Dup", display_order=2
            )


class PegattoSchemasAndValidationTests(TestCase):
    def _create_media(self, suffix: str = "1", resource_type: str = "image") -> PegattoMedia:
        ext = "mp4" if resource_type == "video" else "png"
        mime = "video/mp4" if resource_type == "video" else "image/png"
        return PegattoMedia.objects.create(
            alt=f"Sample {suffix}",
            filename=f"sample-{suffix}.{ext}",
            r2_key=f"pegatto-static/sample-{suffix}.{ext}",
            url=f"https://cdn.example.com/pegatto-static/sample-{suffix}.{ext}",
            mime_type=mime,
            resource_type=resource_type,
            filesize=1024,
        )

    def test_get_all_schemas_registers_all_6_pages_and_product_page(self):
        from pegatto_cms.schemas import (
            PAGE_SCHEMAS,
            PRODUCT_PAGE_SCHEMA,
            get_all_schemas,
            get_page_schema,
        )

        all_schemas = get_all_schemas()
        self.assertEqual(set(all_schemas.keys()), {"pages", "product"})
        self.assertEqual(set(all_schemas["pages"].keys()), set(PAGE_TITLES.keys()))
        self.assertEqual(set(PAGE_SCHEMAS.keys()), set(PAGE_TITLES.keys()))
        self.assertIs(all_schemas["product"], PRODUCT_PAGE_SCHEMA)
        self.assertEqual(all_schemas["product"]["slug"], "product-page")

        for slug in PAGE_TITLES:
            schema = get_page_schema(slug)
            self.assertEqual(schema["slug"], slug)
            self.assertEqual(schema["title"], PAGE_TITLES[slug])
            self.assertIs(all_schemas["pages"][slug], schema)
            self.assertGreater(len(schema["tabs"]), 0)
            for tab in schema["tabs"]:
                self.assertIn("name", tab)
                self.assertIn("label", tab)
                self.assertIn("description", tab)
                self.assertIn("fields", tab)

        with self.assertRaises(KeyError):
            get_page_schema("nonexistent-page")

    def test_site_settings_schema_omits_header_cta_and_has_expected_tabs(self):
        from pegatto_cms.schemas import get_page_schema

        site_schema = get_page_schema("site-settings")
        tab_names = [tab["name"] for tab in site_schema["tabs"]]
        self.assertEqual(
            tab_names, ["brand", "contact", "social", "footerLinks", "seo"]
        )
        seo_tab = next(tab for tab in site_schema["tabs"] if tab["name"] == "seo")
        self.assertTrue(seo_tab.get("nested", True))
        seo_field_names = [field["name"] for field in seo_tab["fields"]]
        self.assertEqual(
            seo_field_names,
            ["defaultTitle", "titleTemplate", "defaultDescription", "ogImage", "keywords"],
        )
        og_field = next(f for f in seo_tab["fields"] if f["name"] == "ogImage")
        self.assertEqual(og_field["type"], "media")
        self.assertEqual(og_field["accept"], "image")

        all_field_names: set[str] = set()
        for tab in site_schema["tabs"]:
            all_field_names.update(_collect_field_names(tab["fields"]))
        self.assertNotIn("headerCta", all_field_names)

    def test_product_page_schema_tabs_and_excludes_hero_video_fields(self):
        from pegatto_cms.schemas import PRODUCT_PAGE_SCHEMA

        self.assertEqual(PRODUCT_PAGE_SCHEMA["slug"], "product-page")
        self.assertEqual(PRODUCT_PAGE_SCHEMA["title"], "Product Overview Page")

        tab_names = [tab["name"] for tab in PRODUCT_PAGE_SCHEMA["tabs"]]
        self.assertEqual(
            tab_names,
            [
                "themeMeta",
                "hero",
                "intro",
                "lifecycle",
                "features",
                "portals",
                "operations",
                "analytics",
                "showcase",
                "whyPegatto",
                "implementation",
                "finalCta",
            ],
        )

        all_field_names: set[str] = set()
        for tab in PRODUCT_PAGE_SCHEMA["tabs"]:
            all_field_names.update(_collect_field_names(tab["fields"]))
        self.assertNotIn("videoSrc", all_field_names)
        self.assertNotIn("videoPoster", all_field_names)

    def test_builders_media_accept_cta_variants_and_iter_top_level_fields(self):
        from pegatto_cms.schemas import PRODUCT_PAGE_SCHEMA, get_page_schema
        from pegatto_cms.schemas.base import (
            cta_fields,
            iter_top_level_fields,
            media_field,
        )

        home_schema = get_page_schema("home-page")
        hero_tab = next(t for t in home_schema["tabs"] if t["name"] == "hero")
        video_f = next(f for f in hero_tab["fields"] if f["name"] == "video")
        poster_f = next(f for f in hero_tab["fields"] if f["name"] == "poster")
        self.assertEqual(video_f["accept"], "video")
        self.assertEqual(poster_f["accept"], "image")

        any_media = media_field("attachment", "Attachment", accept="any")
        self.assertEqual(any_media["accept"], "any")
        with self.assertRaises(ValueError):
            media_field("bad", "Bad", accept="audio")

        cta_with_variant = cta_fields("cta", "CTA", include_variant=True)
        child_names = [f["name"] for f in cta_with_variant["fields"]]
        self.assertEqual(child_names, ["text", "href", "variant"])

        top_level_names = [f["name"] for f in iter_top_level_fields(PRODUCT_PAGE_SCHEMA)]
        self.assertIn("metadata", top_level_names)
        self.assertIn("theme", top_level_names)
        self.assertNotIn("themeMeta", top_level_names)
        self.assertIn("hero", top_level_names)

    def test_validate_content_rejects_non_dict_and_unknown_keys(self):
        from pegatto_cms.schemas import get_page_schema, validate_content

        home_schema = get_page_schema("home-page")

        normalized, errors = validate_content(home_schema, ["not", "an", "object"])
        self.assertEqual(normalized, {})
        self.assertEqual(errors, {"content": "Content must be a JSON object."})

        _, unknown_errors = validate_content(
            home_schema,
            {
                "unknownSection": {},
                "hero": {"headlinePrefix": "One Platform.", "bogusField": "typo"},
            },
            partial=True,
        )
        self.assertIn("unknownSection", unknown_errors)
        self.assertIn("hero.bogusField", unknown_errors)

    def test_validate_content_hex_strings_numbers_checkbox_select_and_arrays(self):
        from pegatto_cms.schemas import PRODUCT_PAGE_SCHEMA, get_page_schema, validate_content

        _, product_errors = validate_content(
            PRODUCT_PAGE_SCHEMA,
            {
                "theme": {
                    "accentColor": "#ZZZZZZ",
                    "blobColor1": "#12345",
                    "blobColor2": "#aabbcc\n",
                },
                "hero": {
                    "badge": "X" * 121,
                },
            },
            partial=True,
        )
        self.assertIn("theme.accentColor", product_errors)
        self.assertIn("theme.blobColor1", product_errors)
        self.assertIn("theme.blobColor2", product_errors)
        self.assertIn("hero.badge", product_errors)

        home_schema = get_page_schema("home-page")
        _, home_errors = validate_content(
            home_schema,
            {
                "connectedBusiness": {
                    "nodes": [
                        {"label": "CRM", "x": True, "y": 50, "primary": "yes"},
                        {"label": "Sales", "x": 120, "y": float("nan"), "primary": False},
                    ]
                },
                "whyPegatto": {"pillars": []},  # min_rows=1
            },
            partial=True,
        )
        self.assertIn("connectedBusiness.nodes[0].x", home_errors)
        self.assertIn("connectedBusiness.nodes[0].primary", home_errors)
        self.assertIn("connectedBusiness.nodes[1].x", home_errors)
        self.assertIn("connectedBusiness.nodes[1].y", home_errors)
        self.assertIn("whyPegatto.pillars", home_errors)

        products_schema = get_page_schema("products-page")
        _, select_errors = validate_content(
            products_schema,
            {
                "catalog": [
                    {
                        "id": "p1",
                        "name": "Test",
                        "category": "invalid-cat",
                        "categoryLabel": "Invalid",
                        "headline": "Headline",
                        "description": "Desc",
                        "href": "/products/test",
                    },
                    {
                        "id": "p2",
                        "name": "Test 2",
                        "category": ["core"],
                        "categoryLabel": "Core",
                        "headline": "Headline",
                        "description": "Desc",
                        "href": "/products/test-2",
                    },
                ]
            },
            partial=True,
        )
        self.assertIn("catalog[0].category", select_errors)
        self.assertIn("catalog[1].category", select_errors)

        # Exceeding max_rows on trustBadges (max_rows=6)
        contact_schema = get_page_schema("contact-page")
        _, max_rows_errors = validate_content(
            contact_schema,
            {"hero": {"trustBadges": [{"text": f"Badge {i}"} for i in range(7)]}},
            partial=True,
        )
        self.assertIn("hero.trustBadges", max_rows_errors)

    def test_validate_content_media_bulk_query_and_missing_id_error(self):
        from pegatto_cms.schemas import get_page_schema, validate_content

        video = self._create_media("hero-vid", resource_type="video")
        poster = self._create_media("hero-poster", resource_type="image")
        home_schema = get_page_schema("home-page")

        with self.assertNumQueries(1):
            normalized, errors = validate_content(
                home_schema,
                {
                    "hero": {"video": video.id, "poster": 999},
                    "core": {"video": True},
                    "seo": {"ogImage": poster.id},
                },
                partial=True,
            )

        self.assertNotIn("hero.video", errors)
        self.assertEqual(errors.get("hero.poster"), "Media 999 does not exist.")
        self.assertIn("core.video", errors)
        self.assertNotIn("seo.ogImage", errors)
        self.assertEqual(normalized["hero"]["video"], video.id)

        with self.assertNumQueries(1):
            normalized_ok, ok_errors = validate_content(
                home_schema,
                {
                    "hero": {"video": video.id, "poster": None},
                    "seo": {"ogImage": poster.id},
                },
                partial=True,
            )
        self.assertEqual(ok_errors, {})
        self.assertEqual(normalized_ok["hero"]["video"], video.id)
        self.assertIsNone(normalized_ok["hero"]["poster"])

    def test_validate_content_rejects_out_of_range_media_ids_without_db_query(self):
        from pegatto_cms.schemas import get_page_schema, validate_content

        home_schema = get_page_schema("home-page")

        with self.assertNumQueries(0):
            normalized, errors = validate_content(
                home_schema,
                {
                    "hero": {"video": 0, "poster": -1},
                    "seo": {"ogImage": 1 << 64},
                },
                partial=True,
            )

        self.assertIn("hero.video", errors)
        self.assertIn("hero.poster", errors)
        self.assertIn("seo.ogImage", errors)
        self.assertIsNone(normalized["hero"]["video"])
        self.assertIsNone(normalized["hero"]["poster"])
        self.assertIsNone(normalized["seo"]["ogImage"])

    def test_validate_content_partial_true_leaves_omitted_sections_absent_vs_partial_false(self):
        from pegatto_cms.schemas import get_page_schema, validate_content

        home_schema = get_page_schema("home-page")

        # partial=False fails when sections containing min_rows>=1 arrays are omitted
        _, full_errors = validate_content(
            home_schema,
            {"hero": {"headlinePrefix": "One Platform."}},
            partial=False,
        )
        self.assertIn("extensions.items", full_errors)
        self.assertIn("pricing.tiers", full_errors)

        # partial=True validates only submitted sections and leaves omitted sections absent
        normalized_partial, partial_errors = validate_content(
            home_schema,
            {"hero": {"headlinePrefix": "One Platform."}},
            partial=True,
        )
        self.assertEqual(partial_errors, {})
        self.assertEqual(normalized_partial, {"hero": {"headlinePrefix": "One Platform."}})
        self.assertNotIn("extensions", normalized_partial)
        self.assertNotIn("seo", normalized_partial)

        # partial=False on a schema when an optional section (e.g. seo) is omitted succeeds
        contact_schema = get_page_schema("contact-page")
        full_contact_payload = {
            "hero": {
                "eyebrow": "GET IN TOUCH",
                "headlineLine1": "Let's Connect.",
                "headlineLine2": "Automate. Grow.",
                "subtitle": "Talk to our team.",
                "trustBadges": [],
            },
            "channelsSection": {
                "eyebrow": "DIRECT CHANNELS",
                "headline": "Connect Directly",
                "description": "Choose a channel.",
                "channels": [
                    {
                        "id": "sales",
                        "title": "Sales",
                        "email": "info@foyertech.com",
                        "description": "Sales help.",
                        "guide": {
                            "name": "David L.",
                            "role": "Architect",
                        },
                    }
                ],
            },
            "valuesSection": {
                "values": [
                    {
                        "number": "01",
                        "title": "Modular",
                        "tagline": "Your stack.",
                        "description": "Only what you need.",
                    }
                ]
            },
            "statsSection": {
                "stats": [
                    {
                        "value": "10+",
                        "label": "Extensions",
                        "subtext": "Unified modules",
                    }
                ]
            },
            # Omit optional `seo` section intentionally
        }
        normalized_full, contact_errors = validate_content(
            contact_schema, full_contact_payload, partial=False
        )
        self.assertEqual(contact_errors, {})
        self.assertIn("seo", normalized_full)
        self.assertEqual(normalized_full["seo"]["title"], "")
        self.assertIsNone(normalized_full["seo"]["ogImage"])

    def test_all_7_schemas_have_unique_top_level_keys_and_valid_field_specs(self):
        from pegatto_cms.schemas import get_all_schemas
        from pegatto_cms.schemas.base import VALID_MEDIA_ACCEPT, iter_top_level_fields

        def _check_fields(fields: list[dict], context: str):
            seen: set[str] = set()
            for field in fields:
                name = field["name"]
                self.assertNotIn(name, seen, f"Duplicate field {name!r} in {context}")
                seen.add(name)
                ftype = field["type"]
                self.assertIn(
                    ftype,
                    {
                        "text",
                        "textarea",
                        "hex_color",
                        "media",
                        "checkbox",
                        "select",
                        "number",
                        "group",
                        "array",
                    },
                )
                if ftype == "media":
                    self.assertIn(field.get("accept"), VALID_MEDIA_ACCEPT)
                if ftype == "select":
                    valid_vals = {opt["value"] for opt in field["options"]}
                    if "default" in field:
                        self.assertIn(field["default"], valid_vals)
                if ftype in ("group", "array"):
                    _check_fields(field["fields"], f"{context}.{name}")

        all_schemas = get_all_schemas()
        registered = {**all_schemas["pages"], "product": all_schemas["product"]}
        for schema_key, schema in registered.items():
            tab_names = [t["name"] for t in schema["tabs"]]
            self.assertEqual(
                len(tab_names), len(set(tab_names)), f"Duplicate tab in {schema_key}"
            )
            top_level = iter_top_level_fields(schema)
            _check_fields(top_level, schema_key)

    def test_validate_content_full_documents_and_array_item_errors(self):
        from pegatto_cms.schemas import PRODUCT_PAGE_SCHEMA, get_page_schema, validate_content

        img = self._create_media("logo")
        site_payload = {
            "brand": {
                "logo": img.id,
                "companyName": "Pegatto",
                "legalName": "Foyer Technology Pvt. Ltd.",
                "tagline": "Connect. Automate. Grow.",
                "description": "One platform.",
                "copyright": "© 2026 Pegatto.",
                "productLineTagline": "CRM · Sales · HRM",
            },
            "contact": {
                "email": "info@foyertech.com",
                "hqCity": "Chennai",
                "hqCountry": "India",
            },
            "footerLinks": {
                "columns": [
                    {
                        "title": "Products",
                        "links": [{"label": "Pegatto People", "href": "/products/pegatto-people"}],
                    }
                ]
            },
        }
        normalized_site, site_errors = validate_content(
            get_page_schema("site-settings"), site_payload, partial=False
        )
        self.assertEqual(site_errors, {})
        self.assertEqual(normalized_site["brand"]["logo"], img.id)
        self.assertIn("social", normalized_site)

        product_payload = {
            "metadata": {"title": "Pegatto Education", "description": "Campus platform", "ogImage": img.id},
            "theme": {
                "accentColor": "#CAFB01",
                "accentGlow": "rgba(202,251,1,0.15)",
                "blobColor1": "#CAFB01",
                "blobColor2": "#84CC16",
                "blobColor3": "#CAFB01",
            },
            "hero": {
                "badge": "PEGATTO EDUCATION",
                "title": "Empowering Education.",
                "titleHighlight": "Improving Student Success.",
                "description": "One Connected Platform.",
                "primaryCta": {"text": "Book a Demo", "href": "/contact"},
                "secondaryCta": {"text": "Talk to Team", "href": "#product-enquiry"},
            },
            "intro": {
                "badge": "PLATFORM",
                "sectors": [{"title": "Schools", "desc": "Manage admissions", "image": img.id, "icon": "School"}],
            },
            "lifecycle": {
                "stages": [
                    {
                        "title": "Enquiry",
                        "desc": "Pipeline",
                        "bg": "#09090B",
                        "accent": "#CAFB01",
                        "items": [{"text": "Lead management"}],
                    }
                ]
            },
            "features": {
                "clusters": [
                    {
                        "id": "admissions",
                        "title": "Convert Enquiries",
                        "desc": "Capture leads",
                        "items": [{"text": "Assign counsellors", "icon": "UserCheck"}],
                    }
                ]
            },
            "portals": {
                "portals": [
                    {
                        "eyebrow": "STUDENT PORTAL",
                        "title": "Student Access",
                        "desc": "Academic records",
                        "bullets": [{"text": "View timetables"}],
                        "image": img.id,
                    }
                ]
            },
            "operations": {
                "modules": [
                    {
                        "id": "academics",
                        "title": "Attendance",
                        "items": [{"text": "Daily attendance"}],
                    }
                ]
            },
            "analytics": {
                "commItems": [{"text": "Circulars", "icon": "Bell"}],
                "analyticsItems": [{"text": "Enrolment", "icon": "UserPlus"}],
            },
            "showcase": {
                "features": [{"text": "Centralised administration", "icon": "Building2"}],
            },
            "whyPegatto": {
                "pillars": [{"title": "Connected", "desc": "Unified platform", "image": img.id}],
            },
            "implementation": {
                "steps": [{"text": "Requirement study"}],
            },
            "finalCta": {
                "headline": "Build a Smarter Institution.",
                "primaryBtn": {"text": "Book a Demo", "href": "/contact"},
            },
        }
        _, product_errors = validate_content(
            PRODUCT_PAGE_SCHEMA, product_payload, partial=False
        )
        self.assertEqual(product_errors, {})

        # Non-dict array item & unknown field inside array item & None on checkbox
        _, item_errors = validate_content(
            get_page_schema("home-page"),
            {
                "industries": {"items": ["not-an-object"]},
                "pricing": {
                    "tiers": [
                        {
                            "eyebrow": "Core",
                            "title": "Free",
                            "description": "Start free",
                            "features": [{"text": "Dashboard"}],
                            "popular": None,
                            "extraKey": "bad",
                        }
                    ]
                },
            },
            partial=True,
        )
        self.assertIn("industries.items[0]", item_errors)
        self.assertIn("pricing.tiers[0].popular", item_errors)
        self.assertIn("pricing.tiers[0].extraKey", item_errors)
