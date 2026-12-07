# Foyertech CMS Backend (`foyertech_cms`) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a completely self-contained Django app `foyertech_cms` inside `superadminbackend` that provides full backend parity for Foyertech's Payload CMS (9 global pages, 6 locked services, 6 locked industries, Cloudflare R2 media library, encrypted SMTP email configs with test-email, and on-save Next.js cache revalidation).

**Architecture:** Five PostgreSQL tables (`foyertech_cms_*`) store media metadata, validated JSONB page/service/industry documents, and AES-256-GCM encrypted SMTP profiles. Dedicated service modules isolate R2 storage (`FOYERTECH_R2_*`), encryption (`FOYERTECH_EMAIL_ENCRYPTION_KEY`), SMTP testing (`smtplib`), media reference scanning/expansion, and cache revalidation (`FOYERTECH_REVALIDATE_URL`) so no existing `superadminbackend` app or setting is disturbed.

**Tech Stack:** Python 3.11, Django 5.2.11, Django REST Framework 3.16.0, `djangorestframework-simplejwt`, PostgreSQL (`JSONField`), `boto3`, `Pillow`, `cryptography`, `requests` (all already installed in `requirements.txt`).

**Spec:** `D:\Abdul\CORE\foyertech-website\GIT\superadminbackend\docs\superpowers\specs\2026-12-07-foyertech-cms-backend-design.md`

## Global Constraints

- Only touch two files outside `foyertech_cms/`: `CRM/settings.py` (`INSTALLED_APPS`) and `CRM/urls.py` (URL mounts). Never modify existing apps, models, migrations, `STORAGES["academy_videos"]`, or global `EMAIL_*` settings.
- All environment variables are prefixed with `FOYERTECH_`.
- Every `foyertech_cms` view must explicitly declare `authentication_classes` and `permission_classes` (never rely on DRF defaults, because `CRM/settings.py` leaves `DEFAULT_PERMISSION_CLASSES` unset).
- Never return `password` or `password_encrypted` from any `FoyertechEmailConfig` endpoint; return `has_password: bool` only.
- Database table names must be prefixed `foyertech_cms_*`.
- Upload file size limit: 50 MB (`50 * 1024 * 1024` bytes).
- Locked slugs:
  - 9 pages: `home-page`, `about-page`, `careers-page`, `services-page`, `industries-page`, `pegatto-page`, `qintra-page`, `contact-page`, `site-settings`
  - 6 services: `ai-automation`, `custom-software-development`, `software-testing`, `saas-product-engineering`, `data-analytics`, `it-consulting`
  - 6 industries: `education`, `manufacturing`, `retail`, `real-estate`, `hr-workforce`, `it-technology`

## Review Focus

1. External Partner user (`Partner_Id` set) calling admin endpoints with a valid JWT -> must return `403 Forbidden` (tested in Task 2 & Task 5).
2. `FOYERTECH_CMS_API_KEY` unset when `DEBUG=False` -> public read endpoints must fail closed (`403`/`503`), never fall open (tested in Task 2 & Task 7).
3. `PATCH` on a single tab of a populated or freshly seeded `{}` page -> must preserve untouched tabs and validate only submitted top-level sections (tested in Task 4 & Task 6).
4. Revalidation webhook timeout or HTTP 500 from `foyertech` -> admin save must still commit (`200 OK`) and return `"revalidation": {"triggered": False, "error": "..."}` (tested in Task 3 & Task 6).
5. Deleting a `FoyertechMedia` referenced in any page/service/industry JSONB -> `DELETE` returns `409 Conflict` with referencing slugs; `DELETE ?force=true` deletes media, emits revalidation tags for referencing docs, and public reads resolve the missing ID to `null` (tested in Task 5 & Task 7).

---

## File Structure

- Modify: `CRM/settings.py:121-124` — register `'foyertech_cms'` in `INSTALLED_APPS`
- Modify: `CRM/urls.py:89-108` — mount `<str:tenant_name>/foyertech-cms/` and `api/foyertech-cms/public/`
- Create: `foyertech_cms/__init__.py`, `apps.py`, `admin.py`, `constants.py`
- Create: `foyertech_cms/models.py`, `migrations/0001_initial.py`
- Create: `foyertech_cms/permissions.py`
- Create: `foyertech_cms/services/__init__.py`, `crypto.py`, `r2_storage.py`, `revalidation.py`, `email_tester.py`, `media_resolver.py`
- Create: `foyertech_cms/schemas/__init__.py`, `base.py`, `pages.py`, `collections.py`
- Create: `foyertech_cms/serializers.py`
- Create: `foyertech_cms/views.py`, `urls.py`, `public_urls.py`
- Create: `foyertech_cms/management/commands/seed_foyertech_cms.py`, `import_foyertech_payload.py`
- Create: `foyertech_cms/tests/__init__.py`, `test_models_and_permissions.py`, `test_services.py`, `test_schemas_and_media_resolver.py`, `test_admin_api.py`, `test_public_api.py`, `test_management_commands.py`

---

### Task 1: App Scaffold, Constants, Models & Initial Migration

**Files:**
- Modify: `CRM/settings.py:118-124`
- Create: `foyertech_cms/__init__.py`, `foyertech_cms/apps.py`, `foyertech_cms/constants.py`, `foyertech_cms/models.py`, `foyertech_cms/admin.py`, `foyertech_cms/migrations/__init__.py`, `foyertech_cms/migrations/0001_initial.py`
- Test: `foyertech_cms/tests/__init__.py`, `foyertech_cms/tests/test_models_and_permissions.py`

**Interfaces:**
- Produces:
  - `foyertech_cms.constants`: `PAGE_SLUGS`, `SERVICE_SLUGS`, `INDUSTRY_SLUGS`, `EMAIL_PURPOSES`, `MAX_UPLOAD_BYTES = 50 * 1024 * 1024`, `PAGE_TITLES`, `SERVICE_TITLES`, `INDUSTRY_TITLES`
  - `foyertech_cms.models`: `FoyertechMedia`, `FoyertechPage`, `FoyertechService`, `FoyertechIndustry`, `FoyertechEmailConfig` (all with `db_table="foyertech_cms_*"`)

- [ ] **Step 1: Write the failing model tests**

In `foyertech_cms/tests/test_models_and_permissions.py`:
```python
from django.test import TestCase
from foyertech_cms.constants import PAGE_SLUGS, SERVICE_SLUGS, INDUSTRY_SLUGS
from foyertech_cms.models import (
    FoyertechMedia,
    FoyertechPage,
    FoyertechService,
    FoyertechIndustry,
    FoyertechEmailConfig,
)


class FoyertechModelsTest(TestCase):
    def test_slug_constants_match_spec(self):
        self.assertEqual(len(PAGE_SLUGS), 9)
        self.assertEqual(len(SERVICE_SLUGS), 6)
        self.assertEqual(len(INDUSTRY_SLUGS), 6)

    def test_table_names_are_prefixed(self):
        self.assertEqual(FoyertechMedia._meta.db_table, "foyertech_cms_media")
        self.assertEqual(FoyertechPage._meta.db_table, "foyertech_cms_page")
        self.assertEqual(FoyertechService._meta.db_table, "foyertech_cms_service")
        self.assertEqual(FoyertechIndustry._meta.db_table, "foyertech_cms_industry")
        self.assertEqual(FoyertechEmailConfig._meta.db_table, "foyertech_cms_email_config")

    def test_single_default_email_config_enforced_on_save(self):
        first = FoyertechEmailConfig.objects.create(
            name="Primary", host="smtp.a.com", port=587, user="a@a.com",
            from_email="a@a.com", is_default=True,
        )
        second = FoyertechEmailConfig.objects.create(
            name="Secondary", host="smtp.b.com", port=587, user="b@b.com",
            from_email="b@b.com", is_default=True,
        )
        first.refresh_from_db()
        second.refresh_from_db()
        self.assertFalse(first.is_default)
        self.assertTrue(second.is_default)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python manage.py test foyertech_cms.tests.test_models_and_permissions --keepdb -v 2`
Expected: FAIL with `ModuleNotFoundError: No module named 'foyertech_cms'`

- [ ] **Step 3: Implement `constants.py`, `apps.py`, `models.py`, `admin.py`, register in `CRM/settings.py`, and generate `0001_initial.py`**

  - Add `'foyertech_cms'` to `INSTALLED_APPS` in `CRM/settings.py`.
  - Implement all 5 models matching Spec Section 4.2 exact fields, constraints, `db_table` names, `ordering = ["display_order"]` on `FoyertechService`/`FoyertechIndustry`, and atomic `save()` on `FoyertechEmailConfig` that unsets `is_default` on sibling rows inside `transaction.atomic()` whenever `self.is_default` is `True`.
  - Run `python manage.py makemigrations foyertech_cms` to create `0001_initial.py`.

- [ ] **Step 4: Run test to verify it passes**

Run: `python manage.py test foyertech_cms.tests.test_models_and_permissions -v 2`
Expected: PASS (3 tests)

- [ ] **Step 5: Commit**

```bash
git add CRM/settings.py foyertech_cms/
git commit -m "feat(foyertech_cms): scaffold app, models, and initial migration"
```

---

### Task 2: Permissions & Security (`permissions.py`)

**Files:**
- Create: `foyertech_cms/permissions.py`
- Test: `foyertech_cms/tests/test_models_and_permissions.py` (append permission test class)

**Interfaces:**
- Produces:
  - `FoyertechCmsAdminPermission(BasePermission)`: allows `user.is_authenticated and not getattr(user, "Partner_Id", None)`
  - `FoyertechCmsPublicApiKeyPermission(BasePermission)`: validates `X-Foyertech-CMS-Key` against `os.getenv("FOYERTECH_CMS_API_KEY")` using `hmac.compare_digest`; if env var unset and `settings.DEBUG` is `True`, logs warning and allows; if unset and `settings.DEBUG` is `False`, denies (`False`, returning 403).

- [ ] **Step 1: Write the failing permission tests**

Append `FoyertechPermissionsTest` to `foyertech_cms/tests/test_models_and_permissions.py`:
```python
from types import SimpleNamespace
from unittest.mock import patch
from django.test import override_settings
from rest_framework.test import APIRequestFactory
from foyertech_cms.permissions import (
    FoyertechCmsAdminPermission,
    FoyertechCmsPublicApiKeyPermission,
)


class FoyertechPermissionsTest(TestCase):
    def setUp(self):
        self.factory = APIRequestFactory()

    def test_admin_permission_allows_authenticated_non_partner(self):
        req = self.factory.get("/")
        req.user = SimpleNamespace(is_authenticated=True, Partner_Id=None)
        self.assertTrue(FoyertechCmsAdminPermission().has_permission(req, None))

    def test_admin_permission_rejects_anonymous_and_partner(self):
        perm = FoyertechCmsAdminPermission()
        anon_req = self.factory.get("/")
        anon_req.user = SimpleNamespace(is_authenticated=False, Partner_Id=None)
        self.assertFalse(perm.has_permission(anon_req, None))

        partner_req = self.factory.get("/")
        partner_req.user = SimpleNamespace(is_authenticated=True, Partner_Id=42)
        self.assertFalse(perm.has_permission(partner_req, None))

    @patch.dict("os.environ", {"FOYERTECH_CMS_API_KEY": "secret-123"}, clear=False)
    def test_public_key_matches_or_rejects(self):
        perm = FoyertechCmsPublicApiKeyPermission()
        ok_req = self.factory.get("/", HTTP_X_FOYERTECH_CMS_KEY="secret-123")
        bad_req = self.factory.get("/", HTTP_X_FOYERTECH_CMS_KEY="wrong")
        self.assertTrue(perm.has_permission(ok_req, None))
        self.assertFalse(perm.has_permission(bad_req, None))

    @override_settings(DEBUG=False)
    @patch.dict("os.environ", {"FOYERTECH_CMS_API_KEY": ""}, clear=False)
    def test_public_key_fails_closed_in_production_when_unset(self):
        req = self.factory.get("/")
        self.assertFalse(FoyertechCmsPublicApiKeyPermission().has_permission(req, None))

    @override_settings(DEBUG=True)
    @patch.dict("os.environ", {"FOYERTECH_CMS_API_KEY": ""}, clear=False)
    def test_public_key_allows_local_debug_when_unset(self):
        req = self.factory.get("/")
        self.assertTrue(FoyertechCmsPublicApiKeyPermission().has_permission(req, None))
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python manage.py test foyertech_cms.tests.test_models_and_permissions.FoyertechPermissionsTest -v 2`
Expected: FAIL with `ModuleNotFoundError: No module named 'foyertech_cms.permissions'`

- [ ] **Step 3: Implement `foyertech_cms/permissions.py`**

Implement `FoyertechCmsAdminPermission` and `FoyertechCmsPublicApiKeyPermission` per the Interfaces block above.

- [ ] **Step 4: Run test to verify it passes**

Run: `python manage.py test foyertech_cms.tests.test_models_and_permissions -v 2`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add foyertech_cms/permissions.py foyertech_cms/tests/test_models_and_permissions.py
git commit -m "feat(foyertech_cms): add admin and public API key permissions"
```

---

### Task 3: Core Services — Encryption, R2 Storage, Revalidation & SMTP Tester

**Files:**
- Create: `foyertech_cms/services/__init__.py`, `foyertech_cms/services/crypto.py`, `foyertech_cms/services/r2_storage.py`, `foyertech_cms/services/revalidation.py`, `foyertech_cms/services/email_tester.py`
- Test: `foyertech_cms/tests/test_services.py`

**Interfaces:**
- Produces:
  - `services.crypto`: `encrypt_secret(plaintext: str, key_material: str | None = None) -> str`, `decrypt_secret(encrypted: str, key_material: str | None = None) -> str`, `is_encrypted_secret(value: str) -> bool` (format `enc:v1:<iv_b64>:<tag_b64>:<ct_b64>`, AES-256-GCM, scrypt key derivation with salt `b"foyertech-email-config-v1"` matching `foyertech/src/lib/email/crypto.ts` so Payload secrets can be decrypted directly during import!)
  - `services.r2_storage`: `upload_media_file(file_obj, original_filename: str, content_type: str) -> dict` returning `{"filename", "r2_key", "url", "mime_type", "filesize", "width", "height"}`; `delete_media_file(r2_key: str) -> None`
  - `services.revalidation`: `trigger_revalidation(tags: list[str]) -> dict` returning `{"triggered": bool, "tags": list[str], "error": str | None}` (never raises)
  - `services.email_tester`: `verify_and_send_test_email(config: FoyertechEmailConfig, to_email: str) -> dict` returning `{"ok": bool, "error": str | None}`

- [ ] **Step 1: Write the failing service unit tests**

In `foyertech_cms/tests/test_services.py`:
- `test_encrypt_decrypt_roundtrip_and_format`: asserts `enc:v1:` prefix, roundtrip matches, wrong key raises `ValueError`.
- `test_r2_upload_uses_foyertech_env_vars_and_builds_public_url`: mocks `boto3.client`, uploads a tiny in-memory PNG, asserts `put_object` called on `FOYERTECH_R2_BUCKET` with `media/...` key and `width`/`height` populated.
- `test_r2_local_fallback_when_bucket_unset`: unsets `FOYERTECH_R2_BUCKET`, uploads PNG into temp `MEDIA_ROOT`, asserts file written under `foyertech/` and URL starts with `/media/foyertech/`.
- `test_revalidation_posts_tags_and_swallows_timeout`: mocks `requests.post` for both 200 OK (`triggered=True, error=None`) and `requests.Timeout` (`triggered=False, error!=None`, no exception raised).
- `test_email_tester_uses_smtplib_without_django_email_settings`: mocks `smtplib.SMTP` / `smtplib.SMTP_SSL`, decrypts password, verifies `login` + `send_message` called and returns `{"ok": True, "error": None}`.

- [ ] **Step 2: Run test to verify it fails**

Run: `python manage.py test foyertech_cms.tests.test_services -v 2`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Implement the 4 service modules**

  - `crypto.py`: uses `hashlib.scrypt(secret.encode(), salt=b"foyertech-email-config-v1", n=16384, r=8, p=1, dklen=32)` + `cryptography.hazmat.primitives.ciphers.aead.AESGCM`. Reads `FOYERTECH_EMAIL_ENCRYPTION_KEY` (falling back to `settings.SECRET_KEY` if unset).
  - `r2_storage.py`: reads `FOYERTECH_R2_*` env vars, extracts image dimensions via `PIL.Image`, sanitizes filenames + adds short UUID suffix to prevent collisions, uses `boto3.client("s3", endpoint_url=..., region_name="auto", config=Config(s3={"addressing_style": "path"}))` when `FOYERTECH_R2_BUCKET` is set, else writes to `Path(settings.MEDIA_ROOT) / "foyertech"`.
  - `revalidation.py`: reads `FOYERTECH_REVALIDATE_URL` & `FOYERTECH_REVALIDATE_SECRET`; deduplicates `tags`; posts `{"tags": tags}` with header `X-Revalidate-Secret` and `timeout=5`; catches all `requests.RequestException` and logs a warning.
  - `email_tester.py`: decrypts `config.password_encrypted`, opens `smtplib.SMTP_SSL` if `config.secure` else `smtplib.SMTP` (+ `starttls()` when `port == 587`), authenticates, sends a plain test email with `EmailMessage`, returns `{"ok": True, "error": None}` or catches `smtplib.SMTPException`/`OSError` and returns `{"ok": False, "error": str(exc)}`.

- [ ] **Step 4: Run test to verify it passes**

Run: `python manage.py test foyertech_cms.tests.test_services -v 2`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add foyertech_cms/services/ foyertech_cms/tests/test_services.py
git commit -m "feat(foyertech_cms): add crypto, R2 storage, revalidation, and SMTP test services"
```

---

### Task 4: Declarative Schemas, Validator Engine & Media Resolver

**Files:**
- Create: `foyertech_cms/schemas/__init__.py`, `foyertech_cms/schemas/base.py`, `foyertech_cms/schemas/pages.py`, `foyertech_cms/schemas/collections.py`, `foyertech_cms/services/media_resolver.py`
- Test: `foyertech_cms/tests/test_schemas_and_media_resolver.py`

**Interfaces:**
- Produces:
  - `schemas`: `get_page_schema(slug: str) -> dict`, `SERVICE_SCHEMA: dict`, `INDUSTRY_SCHEMA: dict`, `get_all_schemas() -> dict`
  - `schemas.base`: `validate_content(schema: dict, content: dict, *, partial: bool = False) -> dict[str, list[str]]` (returns error dict `{field_path: [messages]}`; empty dict means valid)
  - `services.media_resolver`:
    - `collect_media_ids(schema: dict, content: dict) -> set[int]`
    - `build_resolved_media_map(media_ids: set[int]) -> dict[str, dict]`
    - `expand_content_media(schema: dict, content: dict) -> dict` (deep copy with media fields expanded to `{id, url, alt, filename, mimeType, filesize, width, height}` or `None` if missing)
    - `find_referencing_documents(media_id: int) -> list[dict]` (returns `[{"type": "page"|"service"|"industry", "slug": str, "tags": list[str]}]`)

- [ ] **Step 1: Write the failing schema & media resolver tests**

In `foyertech_cms/tests/test_schemas_and_media_resolver.py`:
- `test_all_11_schemas_registered`: asserts all 9 `PAGE_SLUGS` + `SERVICE_SCHEMA` + `INDUSTRY_SCHEMA` exist and have `tabs`.
- `test_validate_hex_color_and_max_length`: rejects invalid hex (`"blue"`), accepts `"#38BDF8"`, rejects text exceeding `maxLength`.
- `test_validate_partial_patch_ignores_omitted_tabs`: passing only `{"seo": {"title": "Home"}}` with `partial=True` returns `{}` (no errors for omitted tabs).
- `test_validate_rejects_nonexistent_media_id`: passing an unknown integer media ID returns a validation error on that field path.
- `test_validate_service_callout_triplet`: filling only `framework.callout.text` without `ctaLabel`/`ctaHref` fails; leaving all 3 blank or filling all 3 passes.
- `test_expand_content_media_replaces_ids_and_handles_missing_id`: creates `FoyertechMedia`, verifies valid ID expands to `{id, url, alt, filename, mimeType, filesize, width, height}` and deleted/unknown ID resolves cleanly to `None`.
- `test_find_referencing_documents_returns_affected_slugs_and_tags`: creates a `FoyertechPage(slug="about-page")` referencing media ID, asserts `find_referencing_documents` returns `about-page` with tags `["global:about-page", "global:careers-page"]`.

- [ ] **Step 2: Run test to verify it fails**

Run: `python manage.py test foyertech_cms.tests.test_schemas_and_media_resolver -v 2`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Implement `schemas/base.py`, `schemas/pages.py`, `schemas/collections.py`, and `services/media_resolver.py`**

  - Translate the tabs, field names, types (`text`, `textarea`, `number`, `checkbox`, `select`, `hex_color`, `media`, `group`, `array`), `maxLength`, `minRows`/`maxRows`, `required`, and `options` directly from `foyertech/src/globals/*.ts` and `foyertech/src/collections/{Services,Industries}.ts`.
  - Keep every field key in camelCase matching Payload's exact JSON keys so `foyertech/src/lib/cms/*Mapper.ts` requires zero key renaming.

- [ ] **Step 4: Run test to verify it passes**

Run: `python manage.py test foyertech_cms.tests.test_schemas_and_media_resolver -v 2`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add foyertech_cms/schemas/ foyertech_cms/services/media_resolver.py foyertech_cms/tests/test_schemas_and_media_resolver.py
git commit -m "feat(foyertech_cms): add declarative schemas, validator, and media resolver"
```

---

### Task 5: Admin API — Media & EmailConfigs (with Test Email)

**Files:**
- Create: `foyertech_cms/serializers.py`, `foyertech_cms/views.py`, `foyertech_cms/urls.py`
- Modify: `CRM/urls.py:89-108` (mount `<str:tenant_name>/foyertech-cms/` -> `include('foyertech_cms.urls')`)
- Test: `foyertech_cms/tests/test_admin_api.py`

**Interfaces:**
- Consumes: `models.*`, `permissions.FoyertechCmsAdminPermission`, `services.{crypto, r2_storage, revalidation, email_tester, media_resolver}`
- Produces:
  - `GET, POST /<tenant>/foyertech-cms/admin/media/` (paginated, `?search=`, `?mime_type=`, multipart `file` + `alt`, 50MB check)
  - `GET, PATCH, DELETE /<tenant>/foyertech-cms/admin/media/<id>/` (`PATCH` `alt` triggers revalidation for referencing docs; `DELETE` returns `409 Conflict` if referenced unless `?force=true`, which deletes + revalidates referencing docs)
  - `GET, POST /<tenant>/foyertech-cms/admin/email-configs/`
  - `GET, PUT, PATCH, DELETE /<tenant>/foyertech-cms/admin/email-configs/<id>/`
  - `POST /<tenant>/foyertech-cms/admin/email-configs/<id>/test/` (`{"to": "user@example.com"}`)

- [ ] **Step 1: Write the failing Admin API tests for Media & EmailConfigs**

In `foyertech_cms/tests/test_admin_api.py`:
- Authenticate with `AccessToken.for_user(superadmin_user)` (and test unauthenticated -> 401, Partner user -> 403).
- `test_media_upload_list_update_alt_and_delete_guard`:
  - Uploads PNG (`POST`), asserts 201 and `url`/`width`/`height`.
  - Rejects file > 50MB with 400.
  - References media ID in `FoyertechPage(slug="home-page")`, updates `alt` via `PATCH` -> asserts `trigger_revalidation` called with `["global:home-page"]`.
  - Calls `DELETE` without `?force=true` -> asserts `409 Conflict` with referencing slugs.
  - Calls `DELETE ?force=true` -> asserts `204`, `delete_media_file` called, and `trigger_revalidation` called with `["global:home-page"]`.
- `test_email_config_crud_hides_password_and_runs_test_endpoint`:
  - Creates config with `password="s3cr3t"`, asserts response has `has_password=True` and NO `password` or `password_encrypted` keys.
  - Updates without `password` -> preserves existing encrypted password.
  - Calls `POST .../email-configs/<id>/test/` with `{"to": "ops@foyertech.com"}` (mocked `verify_and_send_test_email`) -> asserts 200 `{"ok": True, "error": None}`.

- [ ] **Step 2: Run test to verify it fails**

Run: `python manage.py test foyertech_cms.tests.test_admin_api -v 2`
Expected: FAIL (404 / import errors)

- [ ] **Step 3: Implement Media & EmailConfig serializers, views, and URL mounts**

  - Mount `path("<str:tenant_name>/foyertech-cms/", include("foyertech_cms.urls"))` in `CRM/urls.py`.
  - Use `FlexiblePageNumberPagination` on media list.
  - Encrypt `password` via `services.crypto.encrypt_secret` in `FoyertechEmailConfigSerializer`; omit `password` on blank update so editing host/port doesn't wipe saved credentials.

- [ ] **Step 4: Run test to verify it passes**

Run: `python manage.py test foyertech_cms.tests.test_admin_api -v 2`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add CRM/urls.py foyertech_cms/serializers.py foyertech_cms/views.py foyertech_cms/urls.py foyertech_cms/tests/test_admin_api.py
git commit -m "feat(foyertech_cms): add admin media and email config endpoints"
```

---

### Task 6: Admin API — Schemas, Pages (9 Globals), Services (6) & Industries (6)

**Files:**
- Modify: `foyertech_cms/serializers.py`, `foyertech_cms/views.py`, `foyertech_cms/urls.py`
- Test: `foyertech_cms/tests/test_admin_api.py` (append content admin tests)

**Interfaces:**
- Consumes: `schemas.*`, `services.media_resolver.{collect_media_ids, build_resolved_media_map}`, `services.revalidation.trigger_revalidation`
- Produces:
  - `GET /<tenant>/foyertech-cms/admin/schemas/`
  - `GET /<tenant>/foyertech-cms/admin/pages/` & `GET, PUT, PATCH /<tenant>/foyertech-cms/admin/pages/<slug>/`
  - `GET /<tenant>/foyertech-cms/admin/services/` & `GET, PUT, PATCH /<tenant>/foyertech-cms/admin/services/<slug>/`
  - `GET /<tenant>/foyertech-cms/admin/industries/` & `GET, PUT, PATCH /<tenant>/foyertech-cms/admin/industries/<slug>/`
  - Detail responses include `resolved_media`; write responses include `revalidation: {triggered, tags, error}`.

- [ ] **Step 1: Write the failing Admin Content API tests**

Append `FoyertechAdminContentApiTest` to `foyertech_cms/tests/test_admin_api.py`:
- `test_schemas_endpoint_returns_all_11_definitions`
- `test_page_patch_merges_tabs_and_preserves_untouched_sections`: seeds `home-page` with `{"hero": {"headline": "Old"}, "seo": {"title": "Old SEO"}}`, PATCHes only `{"seo": {"title": "New SEO"}}`, asserts `hero.headline == "Old"` and `seo.title == "New SEO"`.
- `test_about_page_save_revalidates_both_about_and_careers_tags`: PATCHes `about-page`, asserts `trigger_revalidation` called with `["global:about-page", "global:careers-page"]`.
- `test_revalidation_failure_does_not_rollback_save`: mocks `trigger_revalidation` returning `{"triggered": False, "tags": [...], "error": "timeout"}`, asserts 200 OK, DB updated, and `revalidation.error == "timeout"` in response.
- `test_services_and_industries_are_update_only`: `POST` to `/admin/services/` and `DELETE` to `/admin/services/ai-automation/` return `405 Method Not Allowed`; `PATCH` to `/admin/services/ai-automation/` returns 200 and emits `["collection:services", "collection:services:ai-automation"]`.

- [ ] **Step 2: Run test to verify it fails**

Run: `python manage.py test foyertech_cms.tests.test_admin_api.FoyertechAdminContentApiTest -v 2`
Expected: FAIL (404)

- [ ] **Step 3: Implement Schemas, Page, Service, and Industry admin views & serializers**

  - Enforce `http_method_names = ["get"]` on list views and `["get", "put", "patch"]` on detail views (no create/delete).
  - On `PATCH`, shallow-merge `content = {**(instance.content or {}), **submitted_content}` and validate with `partial=True`; on `PUT`, replace `content` and validate with `partial=False`.
  - Set `updated_by = request.user` on save and return `resolved_media` + `revalidation`.

- [ ] **Step 4: Run test to verify it passes**

Run: `python manage.py test foyertech_cms.tests.test_admin_api -v 2`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add foyertech_cms/serializers.py foyertech_cms/views.py foyertech_cms/urls.py foyertech_cms/tests/test_admin_api.py
git commit -m "feat(foyertech_cms): add admin schemas, pages, services, and industries APIs"
```

---

### Task 7: Public Read-Only API (`api/foyertech-cms/public/...`)

**Files:**
- Create: `foyertech_cms/public_urls.py`
- Modify: `foyertech_cms/views.py`, `foyertech_cms/urls.py`, `CRM/urls.py:89-108`
- Test: `foyertech_cms/tests/test_public_api.py`

**Interfaces:**
- Consumes: `permissions.FoyertechCmsPublicApiKeyPermission`, `services.media_resolver.expand_content_media`
- Produces:
  - Mounted at both `/api/foyertech-cms/public/...` and `/<tenant>/foyertech-cms/public/...`:
    - `GET .../pages/<slug>/` -> expanded `content` JSON + `updatedAt` (matches Payload global shape)
    - `GET .../services/` -> list of 6 services ordered by `display_order` with top-level `id`, `title`, `slug`, `displayOrder`, `updatedAt`, plus expanded `content` fields merged at top level (exact Payload `Services` document shape)
    - `GET .../services/<slug>/` -> single expanded service document
    - `GET .../industries/` -> list of 6 industries ordered by `display_order`
    - `GET .../industries/<slug>/` -> single expanded industry document

- [ ] **Step 1: Write the failing Public API tests**

In `foyertech_cms/tests/test_public_api.py`:
- `test_public_page_requires_api_key_and_expands_media`: asserts 403 without key (when `FOYERTECH_CMS_API_KEY` set), 200 with `X-Foyertech-CMS-Key`, and `hero.poster` expanded to `{"id", "url", "alt", "filename", "mimeType", "filesize", "width", "height"}`.
- `test_public_page_resolves_deleted_media_id_to_none`: stores dangling media ID `999999` in `content`, asserts 200 OK with field resolved to `None` (no crash).
- `test_public_services_list_and_detail_match_payload_shape`: creates 2 services with `display_order` 2 and 1, asserts list sorted `[1, 2]` with top-level `title`, `slug`, `displayOrder`, `theme`, `hero` (with expanded `heroImage`).
- `test_public_endpoints_reject_write_methods`: `POST`/`PUT`/`PATCH`/`DELETE` return `405`.

- [ ] **Step 2: Run test to verify it fails**

Run: `python manage.py test foyertech_cms.tests.test_public_api -v 2`
Expected: FAIL (404)

- [ ] **Step 3: Implement public read-only views and mount `public_urls.py`**

  - Add `path("api/foyertech-cms/public/", include("foyertech_cms.public_urls"))` in `CRM/urls.py` and `path("public/", include("foyertech_cms.public_urls"))` in `foyertech_cms/urls.py`.
  - Every public view sets `authentication_classes = []` and `permission_classes = [FoyertechCmsPublicApiKeyPermission]`.

- [ ] **Step 4: Run test to verify it passes**

Run: `python manage.py test foyertech_cms.tests.test_public_api -v 2`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add CRM/urls.py foyertech_cms/public_urls.py foyertech_cms/urls.py foyertech_cms/views.py foyertech_cms/tests/test_public_api.py
git commit -m "feat(foyertech_cms): add API-key-protected public read endpoints"
```

---

### Task 8: Management Commands (`seed_foyertech_cms` & `import_foyertech_payload`)

**Files:**
- Create: `foyertech_cms/management/__init__.py`, `foyertech_cms/management/commands/__init__.py`, `foyertech_cms/management/commands/seed_foyertech_cms.py`, `foyertech_cms/management/commands/import_foyertech_payload.py`
- Test: `foyertech_cms/tests/test_management_commands.py`

**Interfaces:**
- Produces:
  - `python manage.py seed_foyertech_cms [--reset]`: idempotently creates all 9 `FoyertechPage` rows, 6 `FoyertechService` rows (`display_order` 1..6), and 6 `FoyertechIndustry` rows (`display_order` 1..6) with `content={}`; never overwrites non-empty `content` unless `--reset` is passed.
  - `python manage.py import_foyertech_payload --source-json <path> [--payload-encryption-key <key>]`: imports exported JSON containing `media`, `pages`, `services`, `industries`, `email_configs`; preserves R2 `r2_key`/`url`, records `legacy_payload_id`, remaps all media IDs inside imported `content` JSONB to new `FoyertechMedia.id`, and re-encrypts SMTP passwords when `--payload-encryption-key` is supplied.

- [ ] **Step 1: Write the failing management command tests**

In `foyertech_cms/tests/test_management_commands.py`:
- `test_seed_command_is_idempotent_and_preserves_existing_content`: runs `call_command("seed_foyertech_cms")`, asserts 9 pages + 6 services + 6 industries; edits `home-page` content; re-runs `seed_foyertech_cms` -> content preserved; runs with `--reset` -> content reset to `{}`.
- `test_import_command_remaps_media_ids_and_reencrypts_email_passwords`: writes a temp JSON fixture with 1 media (`id: 77`), 1 `home-page` referencing `hero.poster: 77`, 1 service, 1 industry, and 1 `email_config` encrypted with a Payload test key; runs `call_command("import_foyertech_payload", source_json=..., payload_encryption_key="payload-old-key")`; asserts `FoyertechMedia.legacy_payload_id == 77`, `home-page.content["hero"]["poster"] == new_media.id`, and `decrypt_secret(email_cfg.password_encrypted)` equals the original plaintext password.

- [ ] **Step 2: Run test to verify it fails**

Run: `python manage.py test foyertech_cms.tests.test_management_commands -v 2`
Expected: FAIL with `CommandError: Unknown command`

- [ ] **Step 3: Implement `seed_foyertech_cms.py` and `import_foyertech_payload.py`**

  - Wrap import in `transaction.atomic()` so partial failures roll back cleanly.
  - Walk schema media paths to remap integer `legacy_payload_id` (or `{id: <legacy_id>}` objects) -> new `FoyertechMedia.id`.

- [ ] **Step 4: Run the full `foyertech_cms` test suite**

Run: `python manage.py test foyertech_cms -v 2`
Expected: All tests PASS with 0 failures and 0 errors.

- [ ] **Step 5: Commit**

```bash
git add foyertech_cms/management/ foyertech_cms/tests/test_management_commands.py
git commit -m "feat(foyertech_cms): add seed and Payload JSON import commands"
```
