import os
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework import status
from rest_framework.test import APIClient, APITestCase
from rest_framework_simplejwt.tokens import AccessToken

from partner.models import Partner
from pegatto_cms.constants import PAGE_TITLES
from pegatto_cms.models import PegattoMedia, PegattoPage, PegattoProductPage
from pegatto_cms.schemas import PRODUCT_PAGE_SCHEMA, get_page_schema
from pegatto_cms.serializers import build_media_ref_map_by_ids
from pegatto_cms.services.media_refs import (
    find_referencing_documents,
    scrub_media_references,
)
from pegatto_cms.services.media_resolver import (
    collect_media_ids,
    resolve_content_media_map,
    scrub_media_id_from_content,
)

User = get_user_model()


def _create_media(
    suffix: str = "1",
    *,
    resource_type: str = "image",
    width: int | None = 1200,
    height: int | None = 630,
) -> PegattoMedia:
    ext = "mp4" if resource_type == "video" else "png"
    mime = "video/mp4" if resource_type == "video" else "image/png"
    return PegattoMedia.objects.create(
        alt=f"Alt {suffix}",
        filename=f"asset-{suffix}.{ext}",
        r2_key=f"media/asset-{suffix}.{ext}",
        url=f"https://cdn.pegatto.in/media/asset-{suffix}.{ext}",
        mime_type=mime,
        resource_type=resource_type,
        filesize=2048,
        width=width if resource_type == "image" else None,
        height=height if resource_type == "image" else None,
    )


def _valid_home_page_content(
    *,
    video_id: int | None = None,
    poster_id: int | None = None,
    og_image_id: int | None = None,
) -> dict:
    return {
        "hero": {
            "headlinePrefix": "One Platform.",
            "headlineAccent": "Zero Chaos.",
            "subtitle": "Initial hero subtitle.",
            "primaryCta": {"text": "Book a Demo", "href": "/contact"},
            "secondaryCta": {"text": "Explore", "href": "#extensions"},
            "video": video_id,
            "poster": poster_id,
        },
        "extensions": {
            "eyebrow": "EXTENSIONS",
            "headline": "Modular Tools",
            "description": "Pick what you need.",
            "cta": {"text": "See All", "href": "/products"},
            "backgroundVideo": video_id,
            "items": [
                {
                    "name": "CRM",
                    "group": "Sales",
                    "description": "Manage leads",
                    "detail": "Pipeline tracking",
                    "details": "Full lifecycle CRM.",
                    "icon": "UsersRound",
                    "color": "blue",
                }
            ],
        },
        "howItWorks": {
            "eyebrow": "PROCESS",
            "headline": "Start Small.",
            "headlineAccent": "Scale Fast.",
            "description": "Roll out step by step.",
            "steps": [
                {
                    "number": "01",
                    "title": "Select Core",
                    "description": "Activate workspace.",
                    "icon": "Layers",
                }
            ],
        },
        "core": {
            "eyebrow": "CORE",
            "headline": "Unified Data",
            "description": "Single source of truth.",
            "cta": {"text": "Learn More", "href": "/about"},
            "video": video_id,
            "features": [{"title": "RBAC", "icon": "Shield"}],
        },
        "extensionStore": {
            "eyebrow": "STORE",
            "headline": "Add Extensions",
            "headlineAccent": "Anytime",
            "description": "Expand smoothly.",
            "cta": {"text": "Browse", "href": "/products"},
            "windowTitle": "Extension Store",
            "windowSubtitle": "Pick modules",
            "popularExtensions": [
                {
                    "name": "Billing",
                    "copy": "Automate invoices.",
                    "icon": "Receipt",
                    "href": "/products",
                }
            ],
        },
        "aiAutomation": {
            "eyebrow": "AI",
            "headline": "Pegatto AI",
            "headlineAccent": "Built In",
            "description": "Intelligent workflows.",
            "subheading": "Capabilities",
            "cta": {"text": "Explore AI", "href": "/products"},
            "backgroundVideo": video_id,
            "capabilities": [{"text": "Smart routing"}],
        },
        "connectedBusiness": {
            "eyebrow": "CONNECTED",
            "headline": "Connected",
            "headlineAccent": "Business",
            "description": "Everything synced.",
            "pillText": "Unified",
            "nodes": [{"label": "CRM", "x": 50, "y": 50, "primary": True}],
        },
        "industries": {
            "eyebrow": "INDUSTRIES",
            "headline": "Built For",
            "headlineAccent": "Your Sector",
            "description": "Tailored platforms.",
            "items": [{"title": "Education", "copy": "Run campuses smoothly."}],
        },
        "whyPegatto": {
            "eyebrow": "WHY PEGATTO",
            "headline": "Why Teams",
            "headlineAccent": "Choose Us",
            "description": "No spreadsheets.",
            "pillars": [{"title": "Unified", "copy": "One database."}],
        },
        "pricing": {
            "headline": "Modular",
            "headlineAccent": "Pricing",
            "tiers": [
                {
                    "eyebrow": "STARTER",
                    "title": "Starter Plan",
                    "description": "Start fast.",
                    "featuresTitle": "Includes",
                    "features": [{"text": "Core CRM"}],
                    "buttonText": "Start",
                    "buttonPrimary": True,
                    "popular": False,
                    "popularLabel": "",
                    "link": "/contact",
                }
            ],
        },
        "finalCta": {
            "headline": "Ready to switch?",
            "description": "Talk to our team.",
            "primaryCta": {"text": "Book Demo", "href": "/contact"},
            "secondaryCta": {"text": "Contact", "href": "/contact"},
        },
        "seo": {
            "title": "Pegatto Home",
            "description": "Unified business OS.",
            "primaryKeyword": "business platform",
            "ogImage": og_image_id,
        },
    }


def _valid_product_page_content(
    *,
    og_image_id: int | None = None,
    sector_image_id: int | None = None,
    pillar_image_id: int | None = None,
) -> dict:
    return {
        "metadata": {
            "title": "Pegatto Education",
            "description": "Campus management platform.",
            "primaryKeyword": "school erp",
            "ogImage": og_image_id,
        },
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
            "titleHighlight": "Student Success.",
            "description": "One connected campus platform.",
            "primaryCta": {"text": "Book a Demo", "href": "/contact"},
            "secondaryCta": {"text": "Talk to Team", "href": "#enquiry"},
        },
        "intro": {
            "badge": "PLATFORM",
            "headline": "Built for campuses",
            "image": sector_image_id,
            "sectors": [
                {
                    "title": "K-12 Schools",
                    "desc": "Manage admissions and fees.",
                    "image": sector_image_id,
                    "icon": "School",
                }
            ],
        },
        "lifecycle": {
            "badge": "LIFECYCLE",
            "stages": [
                {
                    "title": "Admissions",
                    "desc": "Lead to enrollment.",
                    "bg": "#09090B",
                    "accent": "#CAFB01",
                    "iconImage": sector_image_id,
                    "fallbackImage": og_image_id,
                    "items": [{"text": "Application tracking"}],
                }
            ],
        },
        "features": {
            "badge": "FEATURES",
            "clusters": [
                {
                    "id": "admissions",
                    "title": "Admissions CRM",
                    "desc": "Capture inquiries.",
                    "image": sector_image_id,
                    "items": [{"text": "Lead capture", "icon": "UserCheck"}],
                }
            ],
        },
        "portals": {
            "badge": "PORTALS",
            "portals": [
                {
                    "eyebrow": "STUDENT PORTAL",
                    "title": "Student Hub",
                    "desc": "Timetables and results.",
                    "bullets": [{"text": "Attendance view"}],
                    "image": sector_image_id,
                }
            ],
        },
        "operations": {
            "badge": "OPERATIONS",
            "modules": [
                {
                    "id": "academics",
                    "title": "Attendance",
                    "image": sector_image_id,
                    "items": [{"text": "Daily roll call"}],
                }
            ],
        },
        "analytics": {
            "badge": "ANALYTICS",
            "commItems": [{"text": "Circulars", "icon": "Bell"}],
            "commImage": sector_image_id,
            "analyticsItems": [{"text": "Enrolment trend", "icon": "UserPlus"}],
            "analyticsImage": sector_image_id,
        },
        "showcase": {
            "badge": "SHOWCASE",
            "features": [{"text": "Multi-campus ready", "icon": "Building2"}],
        },
        "whyPegatto": {
            "badge": "WHY",
            "pillars": [
                {
                    "title": "Connected",
                    "desc": "No duplicate entries.",
                    "image": pillar_image_id,
                }
            ],
        },
        "implementation": {
            "badge": "ROLLOUT",
            "steps": [{"text": "Discovery & setup"}],
        },
        "finalCta": {
            "headline": "Build a Smarter Campus",
            "primaryBtn": {"text": "Book Demo", "href": "/contact"},
            "secondaryBtn": {"text": "Contact Sales", "href": "/contact"},
        },
    }


class MediaResolverServiceTests(TestCase):
    def test_collect_scrub_and_resolve_across_groups_arrays_and_nested_tabs(self):
        m1 = _create_media("m1")
        m2 = _create_media("m2")
        m3 = _create_media("m3")

        contact_schema = get_page_schema("contact-page")
        contact_content = {
            "hero": {"eyebrow": "Contact"},
            "channelsSection": {
                "channels": [
                    {
                        "id": "sales",
                        "title": "Sales",
                        "email": "sales@pegatto.in",
                        "description": "Talk to sales",
                        "guide": {"name": "Asha", "role": "Lead", "image": m1.id},
                    },
                    {
                        "id": "support",
                        "title": "Support",
                        "email": "support@pegatto.in",
                        "description": "Support",
                        "guide": {"name": "Ravi", "role": "Engineer", "image": m2.id},
                    },
                ]
            },
            "seo": {"ogImage": m1.id},
        }
        self.assertEqual(collect_media_ids(contact_schema, contact_content), {m1.id, m2.id})

        # Non-dict / booleans / None are ignored cleanly
        self.assertEqual(collect_media_ids(contact_schema, None), set())  # type: ignore[arg-type]
        self.assertEqual(
            collect_media_ids(
                contact_schema, {"seo": {"ogImage": True}, "hero": {"eyebrow": "hi"}}
            ),
            set(),
        )

        # Scrubbing m1 sets all m1 occurrences to None, leaves m2 intact, and deep-copies
        scrubbed, changed = scrub_media_id_from_content(
            contact_schema, contact_content, m1.id
        )
        self.assertTrue(changed)
        self.assertIsNone(scrubbed["channelsSection"]["channels"][0]["guide"]["image"])
        self.assertEqual(
            scrubbed["channelsSection"]["channels"][1]["guide"]["image"], m2.id
        )
        self.assertIsNone(scrubbed["seo"]["ogImage"])
        # Original dict was not mutated
        self.assertEqual(
            contact_content["channelsSection"]["channels"][0]["guide"]["image"], m1.id
        )

        # Bool target_media_id=True must not scrub media id 1
        unchanged, bool_changed = scrub_media_id_from_content(
            contact_schema, {"seo": {"ogImage": 1}}, True  # type: ignore[arg-type]
        )
        self.assertFalse(bool_changed)
        self.assertEqual(unchanged["seo"]["ogImage"], 1)

        # Missing target returns changed=False
        same_content, no_change = scrub_media_id_from_content(
            contact_schema, contact_content, m3.id
        )
        self.assertFalse(no_change)
        self.assertEqual(same_content, contact_content)

        # resolve_content_media_map uses snake_case PegattoMediaRef keys and honors media_by_id
        resolved = resolve_content_media_map(contact_schema, contact_content)
        self.assertEqual(set(resolved.keys()), {str(m1.id), str(m2.id)})
        self.assertEqual(
            resolved[str(m1.id)],
            {
                "id": m1.id,
                "url": m1.url,
                "alt": m1.alt,
                "filename": m1.filename,
                "mime_type": m1.mime_type,
                "resource_type": m1.resource_type,
                "filesize": m1.filesize,
                "width": m1.width,
                "height": m1.height,
            },
        )

        # Passing pre-fetched empty media_by_id={} performs 0 DB queries
        with self.assertNumQueries(0):
            empty_resolved = resolve_content_media_map(
                contact_schema, contact_content, media_by_id={}
            )
        self.assertEqual(empty_resolved, {})

        # build_media_ref_map_by_ids resolves existing IDs in 1 query and skips missing IDs
        with self.assertNumQueries(0):
            self.assertEqual(build_media_ref_map_by_ids(set()), {})
        with self.assertNumQueries(1):
            by_ids = build_media_ref_map_by_ids({m1.id, 999999})
        self.assertEqual(set(by_ids.keys()), {str(m1.id)})
        self.assertEqual(by_ids[str(m1.id)]["url"], m1.url)

        # Product page nested=False metadata.ogImage + arrays
        prod_content = {
            "metadata": {"ogImage": m3.id},
            "intro": {"sectors": [{"title": "S1", "desc": "D1", "image": m1.id}]},
        }
        self.assertEqual(
            collect_media_ids(PRODUCT_PAGE_SCHEMA, prod_content), {m1.id, m3.id}
        )


class PegattoPagesAndProductsAdminApiTests(APITestCase):
    BASE = "/pegatto/pegatto-cms/admin"

    def setUp(self):
        self.client = APIClient()
        self.admin_user = User.objects.create_user(
            username="pegatto_superadmin_p3",
            email="admin3@pegatto.in",
            password="StrongPassword123!",
            UserType="SuperAdmin",
        )
        self.partner = Partner.objects.create(
            Partner_Code="PEGPART03",
            Legal_Name="Pegatto Partner 3 LLC",
            Primary_Email="partner3@pegatto.in",
        )
        self.partner_user = User.objects.create_user(
            username="pegatto_partner_user_3",
            email="partneruser3@pegatto.in",
            password="StrongPassword123!",
            UserType="Admin",
            Partner_Id=self.partner,
        )
        self.admin_token = str(AccessToken.for_user(self.admin_user))
        self.partner_token = str(AccessToken.for_user(self.partner_user))

        self.video = _create_media("hero-vid", resource_type="video")
        self.poster = _create_media("hero-poster")
        self.og_img = _create_media("seo-og")
        self.sector_img = _create_media("sector")
        self.pillar_img = _create_media("pillar")

        self.home_page = PegattoPage.objects.create(
            slug="home-page",
            title="Home Page",
            content=_valid_home_page_content(
                video_id=self.video.id,
                poster_id=self.poster.id,
                og_image_id=self.og_img.id,
            ),
        )
        self.about_page = PegattoPage.objects.create(
            slug="about-page",
            title="About Us Page",
            content={"hero": {"title": "About Pegatto"}},
        )
        self.edu_product = PegattoProductPage.objects.create(
            slug="education",
            title="Pegatto Education",
            display_order=1,
            content=_valid_product_page_content(
                og_image_id=self.og_img.id,
                sector_image_id=self.sector_img.id,
                pillar_image_id=self.pillar_img.id,
            ),
        )
        self.people_product = PegattoProductPage.objects.create(
            slug="people",
            title="Pegatto People",
            display_order=5,
            content={"hero": {"badge": "PEGATTO PEOPLE"}},
        )

    def _auth_admin(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.admin_token}")

    def _auth_partner(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.partner_token}")

    def test_admin_permissions_on_schemas_pages_and_product_pages(self):
        endpoints = [
            ("get", f"{self.BASE}/schemas/"),
            ("get", f"{self.BASE}/pages/"),
            ("get", f"{self.BASE}/pages/home-page/"),
            ("put", f"{self.BASE}/pages/home-page/"),
            ("patch", f"{self.BASE}/pages/home-page/"),
            ("get", f"{self.BASE}/product-pages/"),
            ("get", f"{self.BASE}/product-pages/education/"),
            ("put", f"{self.BASE}/product-pages/education/"),
            ("patch", f"{self.BASE}/product-pages/education/"),
        ]

        self.client.credentials()
        for method, url in endpoints:
            resp = getattr(self.client, method)(url)
            self.assertEqual(
                resp.status_code,
                status.HTTP_401_UNAUTHORIZED,
                f"Expected 401 for {method.upper()} {url}, got {resp.status_code}",
            )

        self._auth_partner()
        for method, url in endpoints:
            resp = getattr(self.client, method)(url)
            self.assertEqual(
                resp.status_code,
                status.HTTP_403_FORBIDDEN,
                f"Expected 403 for partner {method.upper()} {url}, got {resp.status_code}",
            )

        self._auth_admin()
        for url in (
            f"{self.BASE}/schemas/",
            f"{self.BASE}/pages/",
            f"{self.BASE}/pages/home-page/",
            f"{self.BASE}/product-pages/",
            f"{self.BASE}/product-pages/education/",
        ):
            self.assertEqual(self.client.get(url).status_code, status.HTTP_200_OK)

    def test_schema_list_and_unpaginated_list_views_with_405_on_post_delete(self):
        self._auth_admin()

        schemas_resp = self.client.get(f"{self.BASE}/schemas/")
        self.assertEqual(schemas_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(set(schemas_resp.data.keys()), {"pages", "product"})
        self.assertEqual(
            set(schemas_resp.data["pages"].keys()),
            set(PAGE_TITLES.keys()),
        )
        self.assertEqual(schemas_resp.data["product"]["slug"], "product-page")
        site_tabs = schemas_resp.data["pages"]["site-settings"]["tabs"]
        self.assertIn("seo", [tab["name"] for tab in site_tabs])
        site_field_names = {
            f["name"] for tab in site_tabs for f in tab.get("fields", [])
        }
        self.assertNotIn("headerCta", site_field_names)

        pages_resp = self.client.get(f"{self.BASE}/pages/")
        self.assertEqual(pages_resp.status_code, status.HTTP_200_OK)
        self.assertIsInstance(pages_resp.data, list)
        self.assertEqual(
            [item["slug"] for item in pages_resp.data], ["home-page", "about-page"]
        )
        self.assertEqual(
            set(pages_resp.data[0].keys()),
            {"id", "slug", "title", "updated_at", "updated_by"},
        )

        products_resp = self.client.get(f"{self.BASE}/product-pages/")
        self.assertEqual(products_resp.status_code, status.HTTP_200_OK)
        self.assertIsInstance(products_resp.data, list)
        self.assertEqual(
            [item["slug"] for item in products_resp.data], ["education", "people"]
        )
        self.assertEqual(
            set(products_resp.data[0].keys()),
            {"id", "slug", "title", "display_order", "updated_at", "updated_by"},
        )

        # POST and DELETE are disallowed (405)
        self.assertEqual(
            self.client.post(f"{self.BASE}/pages/", {}, format="json").status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )
        self.assertEqual(
            self.client.post(
                f"{self.BASE}/product-pages/", {}, format="json"
            ).status_code,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )
        for detail_url in (
            f"{self.BASE}/pages/home-page/",
            f"{self.BASE}/product-pages/education/",
        ):
            self.assertEqual(
                self.client.post(detail_url, {}, format="json").status_code,
                status.HTTP_405_METHOD_NOT_ALLOWED,
            )
            self.assertEqual(
                self.client.delete(detail_url).status_code,
                status.HTTP_405_METHOD_NOT_ALLOWED,
            )

    def test_page_detail_put_patch_validation_deep_merge_and_revalidation(self):
        self._auth_admin()

        # Unknown slug -> 404
        self.assertEqual(
            self.client.get(f"{self.BASE}/pages/nonexistent/").status_code,
            status.HTTP_404_NOT_FOUND,
        )

        # GET returns resolved_media with snake_case keys
        get_resp = self.client.get(f"{self.BASE}/pages/home-page/")
        self.assertEqual(get_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(
            set(get_resp.data["resolved_media"].keys()),
            {str(self.video.id), str(self.poster.id), str(self.og_img.id)},
        )

        # Invalid media ID -> 400
        bad_media_resp = self.client.patch(
            f"{self.BASE}/pages/home-page/",
            {"content": {"seo": {"ogImage": 999999}}},
            format="json",
        )
        self.assertEqual(bad_media_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("content", bad_media_resp.data)

        # PUT without content -> 400
        missing_content_put = self.client.put(
            f"{self.BASE}/pages/home-page/",
            {"title": "Updated Title"},
            format="json",
        )
        self.assertEqual(missing_content_put.status_code, status.HTTP_400_BAD_REQUEST)

        # PATCH updates one nested field inside hero & primaryCta while preserving siblings + untouched sections
        with patch(
            "pegatto_cms.views.trigger_revalidation",
            return_value={
                "triggered": True,
                "tags": ["pegatto:pages", "pegatto:page:home-page"],
                "error": None,
            },
        ) as mock_reval:
            patch_resp = self.client.patch(
                f"{self.BASE}/pages/home-page/",
                {
                    "content": {
                        "hero": {
                            "subtitle": "Patched hero subtitle.",
                            "primaryCta": {"text": "Get Started"},
                        }
                    }
                },
                format="json",
            )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        mock_reval.assert_called_once_with(["pegatto:pages", "pegatto:page:home-page"])
        self.assertEqual(patch_resp.data["updated_by"], self.admin_user.pk)
        self.assertTrue(patch_resp.data["revalidation"]["triggered"])

        self.home_page.refresh_from_db()
        hero = self.home_page.content["hero"]
        self.assertEqual(hero["subtitle"], "Patched hero subtitle.")
        self.assertEqual(hero["headlinePrefix"], "One Platform.")
        self.assertEqual(hero["video"], self.video.id)
        self.assertEqual(hero["poster"], self.poster.id)
        self.assertEqual(
            hero["primaryCta"], {"text": "Get Started", "href": "/contact"}
        )
        self.assertEqual(self.home_page.content["seo"]["ogImage"], self.og_img.id)
        self.assertEqual(len(self.home_page.content["pricing"]["tiers"]), 1)

        # PATCH title-only (without content) & PATCH array replacement (preserves sibling scalars)
        with patch(
            "pegatto_cms.views.trigger_revalidation",
            return_value={
                "triggered": True,
                "tags": ["pegatto:pages", "pegatto:page:home-page"],
                "error": None,
            },
        ):
            title_only = self.client.patch(
                f"{self.BASE}/pages/home-page/",
                {"title": "Home Title Patch"},
                format="json",
            )
            arr_patch = self.client.patch(
                f"{self.BASE}/pages/home-page/",
                {
                    "content": {
                        "industries": {
                            "items": [
                                {"title": "Retail", "copy": "Omnichannel POS."},
                                {"title": "IT", "copy": "Managed delivery."},
                            ]
                        }
                    }
                },
                format="json",
            )
        self.assertEqual(title_only.status_code, status.HTTP_200_OK)
        self.assertEqual(arr_patch.status_code, status.HTTP_200_OK)
        self.home_page.refresh_from_db()
        self.assertEqual(self.home_page.title, "Home Title Patch")
        self.assertEqual(self.home_page.content["industries"]["eyebrow"], "INDUSTRIES")
        self.assertEqual(
            [row["title"] for row in self.home_page.content["industries"]["items"]],
            ["Retail", "IT"],
        )

        # PUT full replacement works and survives revalidation exception gracefully
        new_full_content = _valid_home_page_content(
            video_id=self.video.id, poster_id=None, og_image_id=self.og_img.id
        )
        new_full_content["hero"]["headlinePrefix"] = "Replaced Headline."
        with patch(
            "pegatto_cms.views.trigger_revalidation",
            side_effect=RuntimeError("revalidate down"),
        ), self.assertLogs("pegatto_cms.views", level="WARNING"):
            put_resp = self.client.put(
                f"{self.BASE}/pages/home-page/",
                {"title": "Home Page Updated", "content": new_full_content},
                format="json",
            )
        self.assertEqual(put_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(put_resp.data["title"], "Home Page Updated")
        self.assertFalse(put_resp.data["revalidation"]["triggered"])
        self.assertIn("revalidate down", put_resp.data["revalidation"]["error"])
        self.assertNotIn(str(self.poster.id), put_resp.data["resolved_media"])

    def test_product_page_detail_validation_patch_merge_and_revalidation(self):
        self._auth_admin()

        # Invalid hex -> 400
        bad_hex = self.client.patch(
            f"{self.BASE}/product-pages/education/",
            {"content": {"theme": {"accentColor": "#ZZZZZZ"}}},
            format="json",
        )
        self.assertEqual(bad_hex.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("content", bad_hex.data)

        # Invalid media ID -> 400
        bad_media = self.client.put(
            f"{self.BASE}/product-pages/education/",
            {
                "content": _valid_product_page_content(
                    og_image_id=888888,
                    sector_image_id=self.sector_img.id,
                    pillar_image_id=self.pillar_img.id,
                )
            },
            format="json",
        )
        self.assertEqual(bad_media.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("content", bad_media.data)

        # PATCH one theme key preserves sibling theme keys and other sections
        with patch(
            "pegatto_cms.views.trigger_revalidation",
            return_value={
                "triggered": True,
                "tags": ["pegatto:products", "pegatto:product:education"],
                "error": None,
            },
        ) as mock_reval:
            patch_resp = self.client.patch(
                f"{self.BASE}/product-pages/education/",
                {"content": {"theme": {"accentColor": "#158BFF"}}},
                format="json",
            )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        mock_reval.assert_called_once_with(
            ["pegatto:products", "pegatto:product:education"]
        )
        self.assertEqual(patch_resp.data["updated_by"], self.admin_user.pk)

        self.edu_product.refresh_from_db()
        self.assertEqual(self.edu_product.content["theme"]["accentColor"], "#158BFF")
        self.assertEqual(self.edu_product.content["theme"]["blobColor1"], "#CAFB01")
        self.assertEqual(
            self.edu_product.content["metadata"]["ogImage"], self.og_img.id
        )

    def test_media_detail_references_409_guard_and_force_delete_scrubs_pages_and_products(
        self,
    ):
        self._auth_admin()

        # Check referencing documents include page & product_page (deduplicated)
        refs = find_referencing_documents(self.og_img)
        ref_pairs = {(r["type"], r["slug"], tuple(r["tags"])) for r in refs}
        self.assertEqual(
            ref_pairs,
            {
                (
                    "page",
                    "home-page",
                    ("pegatto:pages", "pegatto:page:home-page"),
                ),
                (
                    "product_page",
                    "education",
                    ("pegatto:products", "pegatto:product:education"),
                ),
            },
        )

        # GET admin/media/<pk>/ returns referenced_by with page & product_page
        media_detail = self.client.get(f"{self.BASE}/media/{self.og_img.id}/")
        self.assertEqual(media_detail.status_code, status.HTTP_200_OK)
        detail_types = {
            (entry["type"], entry["slug"])
            for entry in media_detail.data["referenced_by"]
        }
        self.assertEqual(
            detail_types, {("page", "home-page"), ("product_page", "education")}
        )

        # DELETE without ?force=true -> 409 Conflict
        blocked = self.client.delete(f"{self.BASE}/media/{self.og_img.id}/")
        self.assertEqual(blocked.status_code, status.HTTP_409_CONFLICT)
        self.assertTrue(PegattoMedia.objects.filter(pk=self.og_img.id).exists())

        about_updated_before = self.about_page.updated_at

        # DELETE with ?force=true -> deletes R2 + DB, scrubs og_img to None on home-page & education, triggers revalidation
        with patch("pegatto_cms.views.delete_media_file") as mock_r2_del, patch(
            "pegatto_cms.views.trigger_revalidation",
            return_value={"triggered": True, "tags": [], "error": None},
        ) as mock_reval:
            forced = self.client.delete(
                f"{self.BASE}/media/{self.og_img.id}/?force=true"
            )
        self.assertEqual(forced.status_code, status.HTTP_204_NO_CONTENT)
        mock_r2_del.assert_called_once_with(self.og_img.r2_key)
        mock_reval.assert_called_once()
        reval_tags = mock_reval.call_args[0][0]
        self.assertEqual(
            set(reval_tags),
            {
                "pegatto:pages",
                "pegatto:page:home-page",
                "pegatto:products",
                "pegatto:product:education",
            },
        )
        self.assertEqual(len(reval_tags), len(set(reval_tags)))
        self.assertFalse(PegattoMedia.objects.filter(pk=self.og_img.id).exists())

        # Scrubbed fields are None while other media IDs stay intact
        self.home_page.refresh_from_db()
        self.assertIsNone(self.home_page.content["seo"]["ogImage"])
        self.assertEqual(self.home_page.content["hero"]["poster"], self.poster.id)

        self.edu_product.refresh_from_db()
        self.assertIsNone(self.edu_product.content["metadata"]["ogImage"])
        self.assertIsNone(
            self.edu_product.content["lifecycle"]["stages"][0]["fallbackImage"]
        )
        self.assertEqual(
            self.edu_product.content["intro"]["sectors"][0]["image"],
            self.sector_img.id,
        )

        # Unrelated page not referencing og_img is untouched
        self.about_page.refresh_from_db()
        self.assertEqual(self.about_page.updated_at, about_updated_before)

        # Subsequent PATCH / PUT saves on scrubbed docs succeed without missing-media 400
        with patch(
            "pegatto_cms.views.trigger_revalidation",
            return_value={"triggered": True, "tags": [], "error": None},
        ):
            resave_page = self.client.patch(
                f"{self.BASE}/pages/home-page/",
                {"content": {"seo": {"title": "New Home SEO Title"}}},
                format="json",
            )
            resave_prod = self.client.put(
                f"{self.BASE}/product-pages/education/",
                {"content": self.edu_product.content},
                format="json",
            )
        self.assertEqual(resave_page.status_code, status.HTTP_200_OK)
        self.assertEqual(resave_prod.status_code, status.HTTP_200_OK)

        # Calling scrub_media_references when nothing matches returns []
        self.assertEqual(scrub_media_references(self.og_img.id), [])


class PegattoPagesAndProductsPublicApiTests(APITestCase):
    BASE = "/api/pegatto-cms/public"
    API_KEY = "test-public-pages-key"

    def setUp(self):
        super().setUp()
        self.env_patcher = patch.dict(
            os.environ, {"PEGATTO_CMS_API_KEY": self.API_KEY}, clear=False
        )
        self.env_patcher.start()
        self.addCleanup(self.env_patcher.stop)

        self.client = APIClient()
        self.client.credentials(HTTP_X_PEGATTO_CMS_KEY=self.API_KEY)

        self.media_a = _create_media("pub-a")
        self.media_b = _create_media("pub-b")
        self.media_c = _create_media("pub-c")

        self.home_page = PegattoPage.objects.create(
            slug="home-page",
            title="Home Page",
            content={
                "hero": {"headlinePrefix": "Hello", "poster": self.media_a.id},
                "seo": {"ogImage": self.media_b.id},
            },
        )
        # Create out of order to verify display_order, id sorting
        self.prod_people = PegattoProductPage.objects.create(
            slug="people",
            title="Pegatto People",
            display_order=5,
            content={
                "metadata": {"ogImage": self.media_c.id},
                "hero": {"badge": "PEOPLE"},
            },
        )
        self.prod_edu = PegattoProductPage.objects.create(
            slug="education",
            title="Pegatto Education",
            display_order=1,
            content={
                "metadata": {"ogImage": self.media_a.id},
                "intro": {"sectors": [{"title": "S1", "desc": "D1", "image": self.media_b.id}]},
            },
        )

    @override_settings(DEBUG=False)
    def test_public_endpoints_require_api_key_and_reject_writes(self):
        urls = [
            f"{self.BASE}/pages/home-page/",
            f"{self.BASE}/product-pages/",
            f"{self.BASE}/product-pages/education/",
        ]

        self.client.credentials()
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, status.HTTP_403_FORBIDDEN)

        self.client.credentials(HTTP_X_PEGATTO_CMS_KEY="wrong-key")
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, status.HTTP_403_FORBIDDEN)

        # Fail-closed in prod when env key unset
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("PEGATTO_CMS_API_KEY", None)
            self.client.credentials()
            for url in urls:
                self.assertEqual(
                    self.client.get(url).status_code, status.HTTP_403_FORBIDDEN
                )

        # Write methods disallowed -> 405
        self.client.credentials(HTTP_X_PEGATTO_CMS_KEY=self.API_KEY)
        for url in urls:
            self.assertEqual(
                self.client.post(url, {}, format="json").status_code,
                status.HTTP_405_METHOD_NOT_ALLOWED,
            )

    def test_public_page_and_product_pages_payload_ordering_and_bulk_query(self):
        # Unknown slugs -> 404
        self.assertEqual(
            self.client.get(f"{self.BASE}/pages/unknown-slug/").status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.get(f"{self.BASE}/product-pages/unknown-slug/").status_code,
            status.HTTP_404_NOT_FOUND,
        )

        # Public page detail
        page_resp = self.client.get(f"{self.BASE}/pages/home-page/")
        self.assertEqual(page_resp.status_code, status.HTTP_200_OK)
        page_data = page_resp.json()
        self.assertEqual(
            set(page_data.keys()),
            {"slug", "title", "updated_at", "content", "resolved_media"},
        )
        self.assertEqual(page_data["slug"], "home-page")
        self.assertEqual(page_data["title"], "Home Page")
        self.assertEqual(page_data["updated_at"], self.home_page.updated_at.isoformat())
        self.assertEqual(page_data["content"]["hero"]["poster"], self.media_a.id)
        self.assertEqual(
            set(page_data["resolved_media"].keys()),
            {str(self.media_a.id), str(self.media_b.id)},
        )
        self.assertEqual(
            page_data["resolved_media"][str(self.media_a.id)],
            {
                "id": self.media_a.id,
                "url": self.media_a.url,
                "alt": self.media_a.alt,
                "filename": self.media_a.filename,
                "mime_type": self.media_a.mime_type,
                "resource_type": self.media_a.resource_type,
                "filesize": self.media_a.filesize,
                "width": self.media_a.width,
                "height": self.media_a.height,
            },
        )

        # Public product-pages list: unpaginated, ordered by display_order, uses 2 SQL queries (1 list + 1 bulk media)
        with self.assertNumQueries(2):
            list_resp = self.client.get(f"{self.BASE}/product-pages/")
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        list_data = list_resp.json()
        self.assertIsInstance(list_data, list)
        self.assertEqual([item["slug"] for item in list_data], ["education", "people"])
        self.assertEqual([item["display_order"] for item in list_data], [1, 5])
        self.assertEqual(
            set(list_data[0]["resolved_media"].keys()),
            {str(self.media_a.id), str(self.media_b.id)},
        )
        self.assertEqual(
            set(list_data[1]["resolved_media"].keys()),
            {str(self.media_c.id)},
        )

        # Public product-page detail
        detail_resp = self.client.get(f"{self.BASE}/product-pages/education/")
        self.assertEqual(detail_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(detail_resp.json(), list_data[0])

        # Dangling/nonexistent media ID in content is safely omitted from resolved_media
        PegattoPage.objects.create(
            slug="about-page",
            title="About Us Page",
            content={"ourStory": {"image": 999999}},
        )
        dangling_resp = self.client.get(f"{self.BASE}/pages/about-page/")
        self.assertEqual(dangling_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(dangling_resp.json()["resolved_media"], {})
