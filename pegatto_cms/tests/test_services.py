import base64
import hashlib
import os
import secrets
import tempfile
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import requests
from botocore.exceptions import ClientError
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase, override_settings
from PIL import Image

from pegatto_cms.constants import MAX_IMAGE_UPLOAD_BYTES, MAX_VIDEO_UPLOAD_BYTES
from pegatto_cms.models import (
    PegattoAuthor,
    PegattoCategory,
    PegattoLandingPage,
    PegattoMedia,
    PegattoPost,
    PegattoProductDemo,
)
from pegatto_cms.services.crypto import (
    decrypt_secret,
    encrypt_secret,
    is_encrypted_secret,
)
from pegatto_cms.services.indexnow import (
    build_landing_page_url,
    build_post_url,
    ping_indexnow,
)
from pegatto_cms.services.lexical_converter import lexical_to_html, sanitize_html
from pegatto_cms.services.media_refs import find_referencing_documents
from pegatto_cms.services.r2_storage import (
    delete_media_file,
    upload_bytes_to_r2,
    upload_media_file,
    validate_media_upload,
)
from pegatto_cms.services.revalidation import trigger_revalidation


class CryptoServiceTest(SimpleTestCase):
    @override_settings(SECRET_KEY="django-pegatto-fallback-secret")
    def test_encrypt_decrypt_roundtrip_with_64_char_env_key_and_scrypt_params(self):
        env_key = secrets.token_urlsafe(48)
        self.assertEqual(len(env_key), 64)

        with patch.dict(os.environ, {"PEGATTO_EMAIL_ENCRYPTION_KEY": env_key}, clear=False):
            token = encrypt_secret("super-smtp-password")
            self.assertTrue(is_encrypted_secret(token))
            self.assertFalse(is_encrypted_secret("plain-text"))
            self.assertFalse(is_encrypted_secret(None))

            parts = token.split(":")
            self.assertEqual(len(parts), 5)
            self.assertEqual(parts[0], "enc")
            self.assertEqual(parts[1], "v1")
            iv = base64.b64decode(parts[2])
            tag = base64.b64decode(parts[3])
            ct = base64.b64decode(parts[4])
            self.assertEqual(len(iv), 12)
            self.assertEqual(len(tag), 16)
            self.assertGreater(len(ct), 0)

            self.assertEqual(decrypt_secret(token), "super-smtp-password")

            derived = hashlib.scrypt(
                env_key.encode("utf-8"),
                salt=b"pegatto-email-config-v1",
                n=16384,
                r=8,
                p=1,
                dklen=32,
            )
            self.assertEqual(
                AESGCM(derived).decrypt(iv, ct + tag, None).decode("utf-8"),
                "super-smtp-password",
            )

            with self.assertRaises(ValueError):
                decrypt_secret(token, key_material="wrong-key")

            # Tampered ciphertext fails authentication tag verification
            tampered_ct = base64.b64encode(bytes([ct[0] ^ 0xFF]) + ct[1:]).decode("ascii")
            with self.assertRaises(ValueError):
                decrypt_secret(f"enc:v1:{parts[2]}:{parts[3]}:{tampered_ct}")

            # Explicit key_material overrides env var
            override_token = encrypt_secret("override-secret", key_material="explicit-override")
            self.assertEqual(
                decrypt_secret(override_token, key_material="explicit-override"),
                "override-secret",
            )
            with self.assertRaises(ValueError):
                decrypt_secret(override_token)

    @override_settings(SECRET_KEY="django-pegatto-fallback-secret")
    def test_fallback_to_secret_key_and_rejects_invalid_inputs(self):
        with patch.dict(os.environ, {"PEGATTO_EMAIL_ENCRYPTION_KEY": "   "}, clear=False):
            token = encrypt_secret("fallback-secret")
            self.assertEqual(decrypt_secret(token), "fallback-secret")
            self.assertEqual(
                decrypt_secret(token, key_material="django-pegatto-fallback-secret"),
                "fallback-secret",
            )

        with override_settings(SECRET_KEY=""):
            with patch.dict(os.environ, {"PEGATTO_EMAIL_ENCRYPTION_KEY": ""}, clear=False):
                with self.assertRaises(ValueError):
                    encrypt_secret("needs-key")

        with self.assertRaises(ValueError):
            encrypt_secret("")
        with self.assertRaises(ValueError):
            decrypt_secret("not-encrypted")
        with self.assertRaises(ValueError):
            decrypt_secret("enc:v1:only:two")
        with self.assertRaises(ValueError):
            decrypt_secret("enc:v1:!!!:aaaa:bbbb")
        with self.assertRaises(ValueError):
            decrypt_secret(f"enc:v1:{base64.b64encode(b'short').decode()}:aaaa:bbbb")


class R2StorageServiceTest(SimpleTestCase):
    def _make_png_bytes(self, width=48, height=24) -> bytes:
        buf = BytesIO()
        Image.new("RGB", (width, height), color=(10, 120, 220)).save(buf, format="PNG")
        return buf.getvalue()

    def test_validate_media_upload_type_and_size_boundaries(self):
        self.assertEqual(
            validate_media_upload("hero.png", "image/png", MAX_IMAGE_UPLOAD_BYTES),
            "image",
        )
        self.assertEqual(
            validate_media_upload("pic.webp", "application/octet-stream", 1024),
            "image",
        )
        self.assertEqual(
            validate_media_upload("demo.mp4", "video/mp4", MAX_VIDEO_UPLOAD_BYTES),
            "video",
        )
        self.assertEqual(
            validate_media_upload("walkthrough.mov", "application/octet-stream", 1024),
            "video",
        )

        with self.assertRaises(ValueError):
            validate_media_upload("doc.pdf", "application/pdf", 512)

        with self.assertRaises(ValueError):
            validate_media_upload("empty.png", "image/png", 0)

        with self.assertRaises(ValueError):
            validate_media_upload("large.jpg", "image/jpeg", MAX_IMAGE_UPLOAD_BYTES + 1)

        with self.assertRaises(ValueError):
            validate_media_upload("huge.mp4", "video/mp4", MAX_VIDEO_UPLOAD_BYTES + 1)

    def test_r2_upload_falls_back_to_foyertech_credentials_and_deletes(self):
        png_bytes = self._make_png_bytes(width=64, height=32)
        uploaded = SimpleUploadedFile("hero banner.png", png_bytes, content_type="image/png")

        mock_client = MagicMock()
        env = {
            "PEGATTO_R2_BUCKET": "pegatto-website",
            "PEGATTO_R2_PUBLIC_URL": "https://cdn.pegatto.in/",
            "PEGATTO_R2_PREFIX": "media",
            "PEGATTO_R2_ACCESS_KEY_ID": "",
            "PEGATTO_R2_SECRET_ACCESS_KEY": "   ",
            "PEGATTO_R2_ENDPOINT": "",
            "FOYERTECH_R2_ACCESS_KEY_ID": "shared-access",
            "FOYERTECH_R2_SECRET_ACCESS_KEY": "shared-secret",
            "FOYERTECH_R2_ENDPOINT": "https://acct.r2.cloudflarestorage.com",
        }
        with patch.dict(os.environ, env, clear=False), patch(
            "pegatto_cms.services.r2_storage.boto3.client", return_value=mock_client
        ) as mock_boto:
            result = upload_media_file(uploaded, "hero banner.png", "image/png")

            mock_boto.assert_called_once()
            call_args, call_kwargs = mock_boto.call_args
            self.assertEqual(call_args[0], "s3")
            self.assertEqual(call_kwargs["endpoint_url"], "https://acct.r2.cloudflarestorage.com")
            self.assertEqual(call_kwargs["aws_access_key_id"], "shared-access")
            self.assertEqual(call_kwargs["aws_secret_access_key"], "shared-secret")
            self.assertEqual(call_kwargs["region_name"], "auto")
            self.assertEqual(call_kwargs["config"].s3, {"addressing_style": "path"})

            mock_client.put_object.assert_called_once()
            put_kwargs = mock_client.put_object.call_args.kwargs
            self.assertEqual(put_kwargs["Bucket"], "pegatto-website")
            self.assertTrue(put_kwargs["Key"].startswith("media/"))
            self.assertEqual(put_kwargs["ContentType"], "image/png")
            self.assertEqual(put_kwargs["Body"], png_bytes)

            self.assertEqual(result["r2_key"], put_kwargs["Key"])
            self.assertEqual(result["url"], f"https://cdn.pegatto.in/{put_kwargs['Key']}")
            self.assertEqual(result["mime_type"], "image/png")
            self.assertEqual(result["resource_type"], "image")
            self.assertEqual(result["filesize"], len(png_bytes))
            self.assertEqual(result["width"], 64)
            self.assertEqual(result["height"], 32)
            self.assertTrue(result["filename"].endswith(".png"))

            delete_media_file(result["r2_key"])
            mock_client.delete_object.assert_called_once_with(
                Bucket="pegatto-website", Key=result["r2_key"]
            )

            # Missing R2 object (404 / NoSuchKey) is tolerated gracefully
            mock_client.delete_object.side_effect = ClientError(
                {"Error": {"Code": "NoSuchKey", "Message": "Not found"}},
                "DeleteObject",
            )
            delete_media_file(result["r2_key"])

    def test_r2_upload_prefers_pegatto_credentials_and_handles_video(self):
        video_bytes = b"\x00\x00\x00\x18ftypmp42"
        uploaded = SimpleUploadedFile("demo.mp4", video_bytes, content_type="video/mp4")

        mock_client = MagicMock()
        env = {
            "PEGATTO_R2_BUCKET": "pegatto-website",
            "PEGATTO_R2_PUBLIC_URL": "https://cdn.pegatto.in",
            "PEGATTO_R2_PREFIX": "cms/assets",
            "PEGATTO_R2_ACCESS_KEY_ID": "pegatto-access",
            "PEGATTO_R2_SECRET_ACCESS_KEY": "pegatto-secret",
            "PEGATTO_R2_ENDPOINT": "https://pegatto.r2.cloudflarestorage.com",
            "FOYERTECH_R2_ACCESS_KEY_ID": "foyertech-access",
            "FOYERTECH_R2_SECRET_ACCESS_KEY": "foyertech-secret",
            "FOYERTECH_R2_ENDPOINT": "https://foyertech.r2.cloudflarestorage.com",
        }
        with patch.dict(os.environ, env, clear=False), patch(
            "pegatto_cms.services.r2_storage.boto3.client", return_value=mock_client
        ) as mock_boto:
            result = upload_media_file(uploaded, "demo.mp4", "video/mp4")

            call_kwargs = mock_boto.call_args.kwargs
            self.assertEqual(call_kwargs["aws_access_key_id"], "pegatto-access")
            self.assertEqual(call_kwargs["aws_secret_access_key"], "pegatto-secret")
            self.assertEqual(call_kwargs["endpoint_url"], "https://pegatto.r2.cloudflarestorage.com")
            self.assertEqual(result["resource_type"], "video")
            self.assertIsNone(result["width"])
            self.assertIsNone(result["height"])
            self.assertTrue(result["r2_key"].startswith("cms/assets/"))

    def test_upload_bytes_to_r2_deterministic_key_hint_and_local_fallback(self):
        png_bytes = self._make_png_bytes(width=80, height=40)

        mock_client = MagicMock()
        env = {
            "PEGATTO_R2_BUCKET": "pegatto-website",
            "PEGATTO_R2_PUBLIC_URL": "https://cdn.pegatto.in",
            "PEGATTO_R2_PREFIX": "media",
            "PEGATTO_R2_ACCESS_KEY_ID": "pegatto-access",
            "PEGATTO_R2_SECRET_ACCESS_KEY": "pegatto-secret",
            "PEGATTO_R2_ENDPOINT": "https://pegatto.r2.cloudflarestorage.com",
        }
        with patch.dict(os.environ, env, clear=False), patch(
            "pegatto_cms.services.r2_storage.boto3.client", return_value=mock_client
        ):
            first = upload_bytes_to_r2(
                png_bytes,
                "School Hero.png",
                "image/png",
                key_hint="../42/School Hero.png",
            )
            second = upload_bytes_to_r2(
                png_bytes,
                "School Hero.png",
                "image/png",
                key_hint="../42/School Hero.png",
            )

            self.assertEqual(first["r2_key"], "media/42/School_Hero.png")
            self.assertEqual(second["r2_key"], "media/42/School_Hero.png")
            self.assertEqual(first["url"], "https://cdn.pegatto.in/media/42/School_Hero.png")
            self.assertEqual(first["width"], 80)
            self.assertEqual(first["height"], 40)
            self.assertEqual(first["resource_type"], "image")

        with tempfile.TemporaryDirectory() as tmp_dir:
            with override_settings(MEDIA_ROOT=tmp_dir), patch.dict(
                os.environ, {"PEGATTO_R2_BUCKET": ""}, clear=False
            ):
                svg_bytes = b'<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"></svg>'
                local_res = upload_bytes_to_r2(
                    svg_bytes,
                    "logo.svg",
                    "image/svg+xml",
                    key_hint="brand/logo.svg",
                )
                self.assertEqual(local_res["r2_key"], "pegatto/brand/logo.svg")
                self.assertEqual(local_res["url"], "/media/pegatto/brand/logo.svg")
                self.assertIsNone(local_res["width"])
                self.assertIsNone(local_res["height"])
                self.assertEqual(local_res["resource_type"], "image")

                saved_path = Path(tmp_dir) / local_res["r2_key"]
                self.assertTrue(saved_path.is_file())
                self.assertEqual(saved_path.read_bytes(), svg_bytes)

                delete_media_file(local_res["r2_key"])
                self.assertFalse(saved_path.exists())
                # Deleting missing local file or traversal path does not raise
                delete_media_file(local_res["r2_key"])
                delete_media_file("../outside.txt")

    def test_upload_media_file_rejects_oversized_image_and_video(self):
        oversized_img = SimpleNamespace(
            size=MAX_IMAGE_UPLOAD_BYTES + 1,
            read=lambda n=-1: b"",
        )
        with self.assertRaises(ValueError):
            upload_media_file(oversized_img, "big.png", "image/png")

        oversized_vid = SimpleNamespace(
            size=MAX_VIDEO_UPLOAD_BYTES + 1,
            read=lambda n=-1: b"",
        )
        with self.assertRaises(ValueError):
            upload_media_file(oversized_vid, "big.mp4", "video/mp4")

    def test_upload_bytes_to_r2_unbounded_and_fallback_resource_type(self):
        oversized_bytes = b"x" * (MAX_IMAGE_UPLOAD_BYTES + 1024)

        with self.assertRaises(ValueError):
            upload_bytes_to_r2(oversized_bytes, "legacy-hero.png", "image/png")

        with tempfile.TemporaryDirectory() as tmp_dir, override_settings(
            MEDIA_ROOT=tmp_dir
        ), patch.dict(os.environ, {"PEGATTO_R2_BUCKET": ""}, clear=False):
            large_res = upload_bytes_to_r2(
                oversized_bytes,
                "legacy-hero.png",
                "image/png",
                key_hint="101-legacy-hero.png",
                enforce_size_limit=False,
            )
            self.assertEqual(large_res["resource_type"], "image")
            self.assertEqual(large_res["filesize"], len(oversized_bytes))

            extless_img = upload_bytes_to_r2(
                oversized_bytes,
                "legacy-hero",
                "application/octet-stream",
                key_hint="102-legacy-hero",
                enforce_size_limit=False,
                fallback_resource_type="image",
            )
            self.assertEqual(extless_img["resource_type"], "image")

            extless_vid = upload_bytes_to_r2(
                b"\x00\x00\x00\x18ftypmp42",
                "legacy-clip",
                "",
                key_hint="103-legacy-clip",
                enforce_size_limit=False,
                fallback_resource_type="video",
            )
            self.assertEqual(extless_vid["resource_type"], "video")

            with self.assertRaises(ValueError):
                upload_bytes_to_r2(
                    b"%PDF-1.4",
                    "doc.pdf",
                    "application/pdf",
                    enforce_size_limit=False,
                    fallback_resource_type="image",
                )

            with self.assertRaises(ValueError):
                upload_bytes_to_r2(
                    b"",
                    "legacy-hero",
                    "application/octet-stream",
                    enforce_size_limit=False,
                    fallback_resource_type="image",
                )


class LexicalConverterServiceTest(SimpleTestCase):
    def test_lexical_to_html_converts_all_12_node_types_and_rewrites_uploads(self):
        media_lookup = {
            42: {
                "url": "https://cdn.pegatto.in/media/42-dashboard.png",
                "alt": "Migrated Dashboard Alt",
            }
        }
        lexical_doc = {
            "root": {
                "type": "root",
                "children": [
                    {
                        "type": "heading",
                        "tag": "h2",
                        "children": [{"type": "text", "text": "Why ERP Matters", "format": 0}],
                    },
                    {
                        "type": "paragraph",
                        "children": [
                            {"type": "text", "text": "Plain ", "format": 0},
                            {"type": "text", "text": "bold", "format": 1},
                            {"type": "text", "text": "italic", "format": 2},
                            {"type": "text", "text": "under", "format": 8},
                            {"type": "text", "text": "strike", "format": 16},
                            {"type": "text", "text": "code()", "format": 64},
                            {"type": "text", "text": " <script>xss</script>", "format": 3},
                            {"type": "linebreak"},
                            {
                                "type": "link",
                                "fields": {
                                    "url": "https://pegatto.in/contact",
                                    "newTab": True,
                                },
                                "children": [{"type": "text", "text": "Book Demo", "format": 0}],
                            },
                        ],
                    },
                    {
                        "type": "list",
                        "listType": "number",
                        "children": [
                            {
                                "type": "listitem",
                                "children": [{"type": "text", "text": "Step one", "format": 0}],
                            }
                        ],
                    },
                    {
                        "type": "list",
                        "listType": "bullet",
                        "children": [
                            {
                                "type": "listitem",
                                "children": [{"type": "text", "text": "Bullet one", "format": 0}],
                            }
                        ],
                    },
                    {
                        "type": "quote",
                        "children": [{"type": "text", "text": "Single source of truth", "format": 0}],
                    },
                    {
                        "type": "table",
                        "children": [
                            {
                                "type": "tablerow",
                                "children": [
                                    {
                                        "type": "tablecell",
                                        "headerState": 1,
                                        "children": [{"type": "text", "text": "Feature", "format": 0}],
                                    },
                                    {
                                        "type": "tablecell",
                                        "headerState": 1,
                                        "children": [{"type": "text", "text": "Status", "format": 0}],
                                    },
                                ],
                            },
                            {
                                "type": "tablerow",
                                "children": [
                                    {
                                        "type": "tablecell",
                                        "headerState": 0,
                                        "children": [{"type": "text", "text": "Fees", "format": 0}],
                                    },
                                    {
                                        "type": "tablecell",
                                        "headerState": 0,
                                        "colSpan": 2,
                                        "children": [{"type": "text", "text": "Live", "format": 0}],
                                    },
                                ],
                            },
                        ],
                    },
                    {
                        "type": "upload",
                        "relationTo": "media",
                        "value": {
                            "id": 42,
                            "url": "https://res.cloudinary.com/demo/image/upload/old.png",
                            "alt": "Old Alt",
                        },
                    },
                    {
                        "type": "upload",
                        "relationTo": "media",
                        "value": {
                            "url": "https://cdn.pegatto.in/media/fallback.png",
                            "alt": "Fallback Alt",
                        },
                    },
                ],
            }
        }

        rendered = lexical_to_html(lexical_doc, media_lookup=media_lookup)

        self.assertIn("<h2>Why ERP Matters</h2>", rendered)
        self.assertIn("<strong>bold</strong>", rendered)
        self.assertIn("<em>italic</em>", rendered)
        self.assertIn("<u>under</u>", rendered)
        self.assertIn("<s>strike</s>", rendered)
        self.assertIn("<code>code()</code>", rendered)
        self.assertIn("<em><strong> &lt;script&gt;xss&lt;/script&gt;</strong></em>", rendered)
        self.assertNotIn("<script>xss</script>", rendered)
        self.assertIn("<br />", rendered)
        self.assertIn(
            '<a href="https://pegatto.in/contact" target="_blank" rel="noopener noreferrer">Book Demo</a>',
            rendered,
        )
        self.assertIn("<ol><li>Step one</li></ol>", rendered)
        self.assertIn("<ul><li>Bullet one</li></ul>", rendered)
        self.assertIn("<blockquote>Single source of truth</blockquote>", rendered)
        self.assertIn(
            '<div class="overflow-x-auto my-6"><table class="blog-table w-full text-left border-collapse border border-white/10 rounded-xl overflow-hidden">',
            rendered,
        )
        self.assertIn("<th>Feature</th>", rendered)
        self.assertIn('<td colspan="2">Live</td>', rendered)
        self.assertIn(
            '<img src="https://cdn.pegatto.in/media/42-dashboard.png" alt="Migrated Dashboard Alt" class="rounded-2xl my-8 w-full border border-white/10" />',
            rendered,
        )
        self.assertIn(
            '<img src="https://cdn.pegatto.in/media/fallback.png" alt="Fallback Alt" class="rounded-2xl my-8 w-full border border-white/10" />',
            rendered,
        )
        self.assertNotIn("res.cloudinary.com", rendered)

    def test_lexical_to_html_handles_integer_upload_value_and_string_passthrough(self):
        media_lookup = {
            7: {"url": "https://cdn.pegatto.in/media/7-chart.webp", "alt": "Chart"}
        }
        doc = {"root": {"type": "root", "children": [{"type": "upload", "value": 7}]}}
        self.assertEqual(
            lexical_to_html(doc, media_lookup=media_lookup),
            '<img src="https://cdn.pegatto.in/media/7-chart.webp" alt="Chart" class="rounded-2xl my-8 w-full border border-white/10" />',
        )

        raw = '<p onclick="evil()">Keep me</p><script>alert(1)</script>'
        self.assertEqual(lexical_to_html(raw), "<p>Keep me</p>")

        top_level_link = {
            "root": {
                "type": "root",
                "children": [
                    {
                        "type": "paragraph",
                        "children": [
                            {
                                "type": "link",
                                "url": "https://pegatto.in/pricing",
                                "newTab": False,
                                "children": [{"type": "text", "text": "Pricing", "format": 0}],
                            }
                        ],
                    }
                ],
            }
        }
        self.assertEqual(
            lexical_to_html(top_level_link),
            '<p><a href="https://pegatto.in/pricing">Pricing</a></p>',
        )

    def test_sanitize_html_strips_dangerous_tags_events_and_urls(self):
        dirty = (
            '<div class="wrap" onclick="steal()">'
            "<h1>Heading</h1>"
            "<script>alert(1);</script>"
            "<style>body{display:none}</style>"
            '<iframe src="https://evil.test">nested</iframe>'
            '<object data="x">bad</object>'
            '<embed src="bad.swf">'
            '<p onmouseover="bad()" data-x="1">Safe <strong>text</strong></p>'
            '<a href="  JaVaScRiPt:alert(1)" target="_blank" rel="noopener">Bad JS</a>'
            '<a href="&#106;&#97;vascript:alert(2)">Entity JS</a>'
            '<a href="data:text/html,<script>1</script>">Data HTML</a>'
            '<a href="https://pegatto.in/blog" target="_blank" rel="noopener">Good</a>'
            '<img src="javascript:alert(1)" alt="x" onerror="boom()" />'
            '<img src="https://cdn.pegatto.in/media/a.png" alt="Pic" class="img-cls" style="max-width:100%" onclick="x()" />'
            '<table class="blog-table"><thead><tr><th colspan="2" rowspan="1" class="hdr" onclick="y()">Col</th></tr></thead>'
            '<tbody><tr><td colspan="2" class="cell">Val</td></tr></tbody></table>'
            "<hr />"
            "</div>"
        )
        clean = sanitize_html(dirty)

        self.assertNotIn("<script", clean.lower())
        self.assertNotIn("alert(1)", clean)
        self.assertNotIn("<style", clean.lower())
        self.assertNotIn("display:none", clean)
        self.assertNotIn("<iframe", clean.lower())
        self.assertNotIn("nested", clean)
        self.assertNotIn("<object", clean.lower())
        self.assertNotIn("<embed", clean.lower())
        self.assertNotIn("onclick", clean.lower())
        self.assertNotIn("onmouseover", clean.lower())
        self.assertNotIn("onerror", clean.lower())
        self.assertNotIn("javascript:", clean.lower())
        self.assertNotIn("data:text/html", clean.lower())
        self.assertNotIn("data-x", clean.lower())

        self.assertIn('<div class="wrap">', clean)
        self.assertIn("<h1>Heading</h1>", clean)
        self.assertIn("<p>Safe <strong>text</strong></p>", clean)
        self.assertIn('<a href="https://pegatto.in/blog" target="_blank" rel="noopener">Good</a>', clean)
        self.assertIn(
            '<img src="https://cdn.pegatto.in/media/a.png" alt="Pic" class="img-cls" style="max-width:100%" />',
            clean,
        )
        self.assertIn('<th colspan="2" rowspan="1" class="hdr">Col</th>', clean)
        self.assertIn('<td colspan="2" class="cell">Val</td>', clean)
        self.assertIn("<hr />", clean)

    def test_sanitize_html_blocks_data_urls_on_links_and_svg_images_but_allows_raster_images(self):
        raw = (
            '<a href="data:image/png;base64,iVBORw0KGgo=">ImgLink</a>'
            '<a href="data:text/plain;base64,SGk=">TextLink</a>'
            '<img src="data:image/svg+xml;base64,PHN2Zz4=" alt="svg64" />'
            '<img src="data:image/svg+xml,<svg></svg>" alt="svgraw" />'
            '<img src="data:image/png;base64,iVBORw0KGgo=" alt="png" />'
            '<img src="data:image/jpeg;base64,/9j/4AAQ" alt="jpg" />'
            '<img src="data:image/gif;base64,R0lGODlh" alt="gif" />'
            '<img src="data:image/webp;base64,UklGRg==" alt="webp" />'
        )
        clean = sanitize_html(raw)

        self.assertIn("<a>ImgLink</a>", clean)
        self.assertIn("<a>TextLink</a>", clean)
        self.assertIn('<img alt="svg64" />', clean)
        self.assertIn('<img alt="svgraw" />', clean)
        self.assertIn('<img src="data:image/png;base64,iVBORw0KGgo=" alt="png" />', clean)
        self.assertIn('<img src="data:image/jpeg;base64,/9j/4AAQ" alt="jpg" />', clean)
        self.assertIn('<img src="data:image/gif;base64,R0lGODlh" alt="gif" />', clean)
        self.assertIn('<img src="data:image/webp;base64,UklGRg==" alt="webp" />', clean)


class MediaRefsServiceTest(TestCase):
    def test_find_referencing_documents_covers_all_consumers_and_deduplicates(self):
        media = PegattoMedia.objects.create(
            alt="Target Asset",
            filename="asset.png",
            r2_key="media/asset-123.png",
            url="https://cdn.pegatto.in/media/asset-123.png",
            mime_type="image/png",
            filesize=2048,
        )
        other_media = PegattoMedia.objects.create(
            alt="Other Asset",
            filename="other.png",
            r2_key="media/other-999.png",
            url="https://cdn.pegatto.in/media/other-999.png",
            mime_type="image/png",
            filesize=1024,
        )
        category = PegattoCategory.objects.create(name="EdTech")

        author = PegattoAuthor.objects.create(
            name="Asha Rao",
            email="asha@pegatto.in",
            avatar=media,
        )
        post_fk = PegattoPost.objects.create(
            title="FK Post",
            slug="fk-post",
            featured_image=media,
            meta_image=media,
            category=category,
            author=author,
        )
        post_inline = PegattoPost.objects.create(
            title="Inline Post",
            slug="inline-post",
            content_html=(
                f'<p>See <img src="https://cdn.pegatto.in/{media.r2_key}" /> '
                f'and <img src="{media.url}" /></p>'
            ),
        )
        post_meta = PegattoPost.objects.create(
            title="Meta Post",
            slug="meta-post",
            meta_image=media,
        )
        lp_hero = PegattoLandingPage.objects.create(
            title="Schools LP",
            slug="schools-lp",
            industry="pegatto-education",
            hero_image=media,
        )
        lp_inside = PegattoLandingPage.objects.create(
            title="IT LP",
            slug="it-lp",
            industry="pegatto-it",
            inside_image=media,
        )
        lp_roles = PegattoLandingPage.objects.create(
            title="People LP",
            slug="people-lp",
            industry="pegatto-people",
            roles_image=media,
        )
        lp_meta = PegattoLandingPage.objects.create(
            title="Retail LP",
            slug="retail-lp",
            industry="pegatto-retail",
            meta_image=media,
        )
        demo_vid = PegattoProductDemo.objects.create(
            title="Demo Video",
            slug="demo-video",
            product="education",
            video=media,
        )
        demo_thumb = PegattoProductDemo.objects.create(
            title="Demo Thumb",
            slug="demo-thumb",
            product="it",
            video=other_media,
            custom_thumbnail=media,
        )

        refs = find_referencing_documents(media)

        expected = {
            ("author", author.id, None, "Asha Rao", ("pegatto:posts",)),
            ("post", post_fk.id, "fk-post", "FK Post", ("pegatto:posts", "pegatto:post:fk-post")),
            ("post", post_meta.id, "meta-post", "Meta Post", ("pegatto:posts", "pegatto:post:meta-post")),
            (
                "post_inline",
                post_inline.id,
                "inline-post",
                "Inline Post",
                ("pegatto:posts", "pegatto:post:inline-post"),
            ),
            (
                "landing_page",
                lp_hero.id,
                "schools-lp",
                "Schools LP",
                ("pegatto:landing-pages:pegatto-education", "pegatto:landing-page:pegatto-education:schools-lp"),
            ),
            (
                "landing_page",
                lp_inside.id,
                "it-lp",
                "IT LP",
                ("pegatto:landing-pages:pegatto-it", "pegatto:landing-page:pegatto-it:it-lp"),
            ),
            (
                "landing_page",
                lp_roles.id,
                "people-lp",
                "People LP",
                ("pegatto:landing-pages:pegatto-people", "pegatto:landing-page:pegatto-people:people-lp"),
            ),
            (
                "landing_page",
                lp_meta.id,
                "retail-lp",
                "Retail LP",
                ("pegatto:landing-pages:pegatto-retail", "pegatto:landing-page:pegatto-retail:retail-lp"),
            ),
            ("product_demo", demo_vid.id, "demo-video", "Demo Video", ("pegatto:product-demos",)),
            ("product_demo", demo_thumb.id, "demo-thumb", "Demo Thumb", ("pegatto:product-demos",)),
        }
        actual = {
            (r["type"], r["id"], r["slug"], r["title"], tuple(r["tags"]))
            for r in refs
        }
        self.assertEqual(len(refs), len(expected))
        self.assertEqual(actual, expected)

        unreferenced = PegattoMedia.objects.create(
            alt="Unused",
            filename="unused.png",
            r2_key="media/unused.png",
            url="https://cdn.pegatto.in/media/unused.png",
            mime_type="image/png",
            filesize=500,
        )
        self.assertEqual(find_referencing_documents(unreferenced), [])


class RevalidationServiceTest(SimpleTestCase):
    def test_revalidation_posts_tags_and_never_raises(self):
        with patch.dict(
            os.environ,
            {
                "PEGATTO_REVALIDATE_URL": "https://pegatto.in/api/revalidate",
                "PEGATTO_REVALIDATE_SECRET": "pegatto-reval-secret",
            },
            clear=False,
        ):
            ok_resp = MagicMock(status_code=200, ok=True, text="ok")
            with patch(
                "pegatto_cms.services.revalidation.requests.post", return_value=ok_resp
            ) as mock_post:
                res = trigger_revalidation(["pegatto:posts", "", "pegatto:post:a", "pegatto:posts"])
                self.assertEqual(
                    res,
                    {
                        "triggered": True,
                        "tags": ["pegatto:posts", "pegatto:post:a"],
                        "error": None,
                    },
                )
                mock_post.assert_called_once_with(
                    "https://pegatto.in/api/revalidate",
                    json={"tags": ["pegatto:posts", "pegatto:post:a"]},
                    headers={"X-Revalidate-Secret": "pegatto-reval-secret"},
                    timeout=5,
                )

            with patch(
                "pegatto_cms.services.revalidation.requests.post",
                side_effect=requests.Timeout("timed out"),
            ), self.assertLogs("pegatto_cms.services.revalidation", level="WARNING") as logs:
                res = trigger_revalidation(["pegatto:posts"])
                self.assertFalse(res["triggered"])
                self.assertEqual(res["tags"], ["pegatto:posts"])
                self.assertIn("timed out", res["error"])
                self.assertTrue(logs.output)

            bad_resp = MagicMock(status_code=500, ok=False, text="server error")
            with patch(
                "pegatto_cms.services.revalidation.requests.post",
                return_value=bad_resp,
            ), self.assertLogs("pegatto_cms.services.revalidation", level="WARNING"):
                res = trigger_revalidation(["pegatto:product-demos"])
                self.assertFalse(res["triggered"])
                self.assertEqual(res["tags"], ["pegatto:product-demos"])
                self.assertIn("500", res["error"])

        with patch.dict(os.environ, {"PEGATTO_REVALIDATE_URL": ""}, clear=False), patch(
            "pegatto_cms.services.revalidation.requests.post"
        ) as mock_post:
            res = trigger_revalidation(["pegatto:posts"])
            self.assertEqual(res, {"triggered": False, "tags": ["pegatto:posts"], "error": None})
            mock_post.assert_not_called()

        with patch.dict(
            os.environ, {"PEGATTO_REVALIDATE_URL": "https://pegatto.in/api/revalidate"}, clear=False
        ), patch("pegatto_cms.services.revalidation.requests.post") as mock_post:
            res = trigger_revalidation([])
            self.assertEqual(res, {"triggered": False, "tags": [], "error": None})
            mock_post.assert_not_called()


class IndexNowServiceTest(SimpleTestCase):
    def test_url_builders_and_ping_indexnow(self):
        with patch.dict(os.environ, {"PEGATTO_SITE_URL": ""}, clear=False):
            self.assertEqual(build_post_url("erp-guide"), "https://pegatto.in/blog/erp-guide")
            self.assertEqual(
                build_landing_page_url("pegatto-people", "hr-ops"),
                "https://pegatto.in/products/pegatto-people/hr-ops",
            )
            self.assertEqual(
                build_landing_page_url("pegatto-education", "school-erp"),
                "https://pegatto.in/industries/pegatto-education/school-erp",
            )

        with patch.dict(os.environ, {"PEGATTO_SITE_URL": "https://staging.pegatto.in/"}, clear=False):
            self.assertEqual(
                build_post_url("erp-guide"),
                "https://staging.pegatto.in/blog/erp-guide",
            )
            self.assertEqual(
                build_landing_page_url("pegatto-people", "payroll"),
                "https://staging.pegatto.in/products/pegatto-people/payroll",
            )

        # Missing key skips without HTTP call
        with patch.dict(os.environ, {"PEGATTO_INDEXNOW_API_KEY": ""}, clear=False), patch(
            "pegatto_cms.services.indexnow.requests.get"
        ) as mock_get:
            res = ping_indexnow("https://pegatto.in/blog/erp-guide")
            self.assertEqual(
                res,
                {"pinged": False, "url": "https://pegatto.in/blog/erp-guide", "error": None},
            )
            mock_get.assert_not_called()

        with patch.dict(os.environ, {"PEGATTO_INDEXNOW_API_KEY": "idx-key-123"}, clear=False):
            ok_resp = MagicMock(status_code=202, text="")
            with patch(
                "pegatto_cms.services.indexnow.requests.get", return_value=ok_resp
            ) as mock_get:
                res = ping_indexnow("https://pegatto.in/blog/erp-guide")
                self.assertEqual(
                    res,
                    {"pinged": True, "url": "https://pegatto.in/blog/erp-guide", "error": None},
                )
                mock_get.assert_called_once_with(
                    "https://api.indexnow.org/indexnow",
                    params={"url": "https://pegatto.in/blog/erp-guide", "key": "idx-key-123"},
                    timeout=3,
                )

            with patch(
                "pegatto_cms.services.indexnow.requests.get",
                side_effect=requests.Timeout("indexnow timeout"),
            ), self.assertLogs("pegatto_cms.services.indexnow", level="WARNING"):
                res = ping_indexnow("https://pegatto.in/blog/erp-guide")
                self.assertFalse(res["pinged"])
                self.assertIn("indexnow timeout", res["error"])

            err_resp = MagicMock(status_code=429, text="rate limited")
            with patch(
                "pegatto_cms.services.indexnow.requests.get", return_value=err_resp
            ), self.assertLogs("pegatto_cms.services.indexnow", level="WARNING"):
                res = ping_indexnow("https://pegatto.in/blog/erp-guide")
                self.assertFalse(res["pinged"])
                self.assertIn("429", res["error"])
