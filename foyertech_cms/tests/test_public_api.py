import os
from unittest.mock import patch

from django.test import override_settings
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from foyertech_cms.models import (
    FoyertechIndustry,
    FoyertechMedia,
    FoyertechPage,
    FoyertechService,
)


class PublicApiTests(APITestCase):
    API_BASE = "/api/foyertech-cms/public"
    TENANT_BASE = "/foyertech/foyertech-cms/public"
    API_KEY = "test-public-cms-key"

    def setUp(self):
        self.client = APIClient()

    def _create_media(self, suffix: str = "1") -> FoyertechMedia:
        return FoyertechMedia.objects.create(
            alt=f"Alt text {suffix}",
            filename=f"asset-{suffix}.png",
            r2_key=f"foyertech/asset-{suffix}.png",
            url=f"https://cdn.example.com/foyertech/asset-{suffix}.png",
            mime_type="image/png",
            filesize=4096,
            width=1200,
            height=630,
        )

    def _expected_media_dict(self, media: FoyertechMedia) -> dict:
        return {
            "id": media.id,
            "url": media.url,
            "alt": media.alt,
            "filename": media.filename,
            "mimeType": media.mime_type,
            "filesize": media.filesize,
            "width": media.width,
            "height": media.height,
        }

    def test_public_page_requires_api_key_and_expands_media(self):
        media = self._create_media("hero")
        page = FoyertechPage.objects.create(
            slug="home-page",
            title="Home Page",
            content={
                "hero": {
                    "headline": "Build Smarter Systems",
                    "poster": media.id,
                }
            },
        )

        with patch.dict(
            os.environ, {"FOYERTECH_CMS_API_KEY": self.API_KEY}, clear=False
        ):
            # Missing key -> 403
            resp = self.client.get(f"{self.API_BASE}/pages/home-page/")
            self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

            # Wrong key -> 403
            resp = self.client.get(
                f"{self.API_BASE}/pages/home-page/",
                HTTP_X_FOYERTECH_CMS_KEY="wrong-key",
            )
            self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

            # Valid key -> 200 with expanded media + updatedAt at top level
            resp = self.client.get(
                f"{self.API_BASE}/pages/home-page/",
                HTTP_X_FOYERTECH_CMS_KEY=self.API_KEY,
            )
            self.assertEqual(resp.status_code, status.HTTP_200_OK)
            data = resp.json()
            self.assertEqual(data["hero"]["headline"], "Build Smarter Systems")
            self.assertEqual(data["hero"]["poster"], self._expected_media_dict(media))
            self.assertEqual(data["updatedAt"], page.updated_at.isoformat())

            # Tenant-prefixed route returns identical payload
            tenant_resp = self.client.get(
                f"{self.TENANT_BASE}/pages/home-page/",
                HTTP_X_FOYERTECH_CMS_KEY=self.API_KEY,
            )
            self.assertEqual(tenant_resp.status_code, status.HTTP_200_OK)
            self.assertEqual(tenant_resp.json(), data)

            # Unknown slug -> 404
            missing_resp = self.client.get(
                f"{self.API_BASE}/pages/nonexistent-page/",
                HTTP_X_FOYERTECH_CMS_KEY=self.API_KEY,
            )
            self.assertEqual(missing_resp.status_code, status.HTTP_404_NOT_FOUND)

        # DEBUG=False + unset key -> 403 fail-closed
        with override_settings(DEBUG=False):
            with patch.dict(os.environ, {}, clear=False):
                os.environ.pop("FOYERTECH_CMS_API_KEY", None)
                resp = self.client.get(f"{self.API_BASE}/pages/home-page/")
                self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_public_page_resolves_deleted_media_id_to_none(self):
        FoyertechPage.objects.create(
            slug="home-page",
            title="Home Page",
            content={
                "hero": {
                    "headline": "Dangling Media",
                    "poster": 999999,
                }
            },
        )

        with patch.dict(
            os.environ, {"FOYERTECH_CMS_API_KEY": self.API_KEY}, clear=False
        ):
            resp = self.client.get(
                f"{self.API_BASE}/pages/home-page/",
                HTTP_X_FOYERTECH_CMS_KEY=self.API_KEY,
            )
            self.assertEqual(resp.status_code, status.HTTP_200_OK)
            self.assertIsNone(resp.json()["hero"]["poster"])

    def test_public_services_list_and_detail_match_payload_shape(self):
        svc_media_1 = self._create_media("svc1")
        svc_media_2 = self._create_media("svc2")
        ind_media_1 = self._create_media("ind1")
        ind_media_2 = self._create_media("ind2")

        svc_second = FoyertechService.objects.create(
            slug="software-testing",
            title="Software Testing",
            display_order=2,
            content={
                "theme": {"accent": "#10B981", "accentHover": "#34D399"},
                "hero": {
                    "headline": "Quality Engineering",
                    "heroImage": svc_media_2.id,
                },
            },
        )
        svc_first = FoyertechService.objects.create(
            slug="ai-automation",
            title="AI Automation",
            display_order=1,
            content={
                "theme": {"accent": "#8B5CF6", "accentHover": "#A78BFA"},
                "hero": {
                    "headline": "Intelligent Workflows",
                    "heroImage": svc_media_1.id,
                },
            },
        )

        ind_second = FoyertechIndustry.objects.create(
            slug="manufacturing",
            title="Manufacturing",
            display_order=2,
            content={
                "theme": {"accentColor": "#F59E0B"},
                "hero": {
                    "headline": "Smart Factories",
                    "heroImage": ind_media_2.id,
                },
            },
        )
        ind_first = FoyertechIndustry.objects.create(
            slug="education",
            title="Education",
            display_order=1,
            content={
                "theme": {"accentColor": "#3B82F6"},
                "hero": {
                    "headline": "Modern Learning",
                    "heroImage": ind_media_1.id,
                },
            },
        )

        with patch.dict(
            os.environ, {"FOYERTECH_CMS_API_KEY": self.API_KEY}, clear=False
        ):
            headers = {"HTTP_X_FOYERTECH_CMS_KEY": self.API_KEY}

            # Services list ordered by displayOrder [1, 2], unpaginated list
            svc_list_resp = self.client.get(f"{self.API_BASE}/services/", **headers)
            self.assertEqual(svc_list_resp.status_code, status.HTTP_200_OK)
            services_data = svc_list_resp.json()
            self.assertIsInstance(services_data, list)
            self.assertEqual([item["displayOrder"] for item in services_data], [1, 2])
            self.assertEqual(services_data[0]["id"], svc_first.id)
            self.assertEqual(services_data[0]["title"], "AI Automation")
            self.assertEqual(services_data[0]["slug"], "ai-automation")
            self.assertEqual(
                services_data[0]["updatedAt"], svc_first.updated_at.isoformat()
            )
            self.assertEqual(
                services_data[0]["theme"],
                {"accent": "#8B5CF6", "accentHover": "#A78BFA"},
            )
            self.assertEqual(
                services_data[0]["hero"]["heroImage"],
                self._expected_media_dict(svc_media_1),
            )
            self.assertEqual(services_data[1]["id"], svc_second.id)

            # Service detail
            svc_detail_resp = self.client.get(
                f"{self.API_BASE}/services/ai-automation/", **headers
            )
            self.assertEqual(svc_detail_resp.status_code, status.HTTP_200_OK)
            self.assertEqual(svc_detail_resp.json(), services_data[0])

            # Service missing -> 404
            self.assertEqual(
                self.client.get(
                    f"{self.API_BASE}/services/does-not-exist/", **headers
                ).status_code,
                status.HTTP_404_NOT_FOUND,
            )

            # Industries list ordered by displayOrder [1, 2], unpaginated list
            ind_list_resp = self.client.get(f"{self.API_BASE}/industries/", **headers)
            self.assertEqual(ind_list_resp.status_code, status.HTTP_200_OK)
            industries_data = ind_list_resp.json()
            self.assertIsInstance(industries_data, list)
            self.assertEqual(
                [item["displayOrder"] for item in industries_data], [1, 2]
            )
            self.assertEqual(industries_data[0]["id"], ind_first.id)
            self.assertEqual(industries_data[0]["title"], "Education")
            self.assertEqual(industries_data[0]["slug"], "education")
            self.assertEqual(
                industries_data[0]["updatedAt"], ind_first.updated_at.isoformat()
            )
            self.assertEqual(industries_data[0]["theme"], {"accentColor": "#3B82F6"})
            self.assertEqual(
                industries_data[0]["hero"]["heroImage"],
                self._expected_media_dict(ind_media_1),
            )
            self.assertEqual(industries_data[1]["id"], ind_second.id)

            # Industry detail
            ind_detail_resp = self.client.get(
                f"{self.API_BASE}/industries/education/", **headers
            )
            self.assertEqual(ind_detail_resp.status_code, status.HTTP_200_OK)
            self.assertEqual(ind_detail_resp.json(), industries_data[0])

            # Industry missing -> 404
            self.assertEqual(
                self.client.get(
                    f"{self.API_BASE}/industries/does-not-exist/", **headers
                ).status_code,
                status.HTTP_404_NOT_FOUND,
            )

            # Tenant-mounted list endpoints also work
            self.assertEqual(
                self.client.get(f"{self.TENANT_BASE}/services/", **headers).json(),
                services_data,
            )
            self.assertEqual(
                self.client.get(f"{self.TENANT_BASE}/industries/", **headers).json(),
                industries_data,
            )

    def test_public_endpoints_reject_write_methods(self):
        FoyertechPage.objects.create(
            slug="home-page",
            title="Home Page",
            content={"hero": {"headline": "Read only"}},
        )
        FoyertechService.objects.create(
            slug="ai-automation",
            title="AI Automation",
            display_order=1,
            content={"hero": {"headline": "Read only"}},
        )
        FoyertechIndustry.objects.create(
            slug="education",
            title="Education",
            display_order=1,
            content={"hero": {"headline": "Read only"}},
        )

        urls = [
            f"{self.API_BASE}/pages/home-page/",
            f"{self.API_BASE}/services/",
            f"{self.API_BASE}/services/ai-automation/",
            f"{self.API_BASE}/industries/",
            f"{self.API_BASE}/industries/education/",
        ]

        with patch.dict(
            os.environ, {"FOYERTECH_CMS_API_KEY": self.API_KEY}, clear=False
        ):
            for url in urls:
                for method in ("post", "put", "patch", "delete"):
                    resp = getattr(self.client, method)(
                        url,
                        data={},
                        format="json",
                        HTTP_X_FOYERTECH_CMS_KEY=self.API_KEY,
                    )
                    self.assertEqual(
                        resp.status_code,
                        status.HTTP_405_METHOD_NOT_ALLOWED,
                        f"Expected 405 for {method.upper()} {url}, got {resp.status_code}",
                    )
