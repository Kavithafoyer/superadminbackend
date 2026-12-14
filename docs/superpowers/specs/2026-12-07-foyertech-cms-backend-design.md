# Foyertech CMS Backend (`foyertech_cms`) — Phase 1 Design

**Date:** 2026-12-07
**Scope:** Phase 1 — Backend only (`superadminbackend/foyertech_cms/`)
**Future Phases (Out of Scope here):**
- Phase 2: `superadminfe` Foyertech CMS admin UI screens
- Phase 3: Switching `foyertech` Next.js website from Payload CMS to `superadminbackend` (behind `CMS_SOURCE` flag), verifying, and removing Payload
- Future Websites: Separate independent Django apps (`pegatto_cms`, `qintra_cms`)

---

## 1. Intent & Why

Foyertech's public website (`foyertech`) currently runs Payload CMS 3 inside its Next.js app with its own Postgres database and admin login. Meanwhile, the team already manages CRM, products, subscriptions, tenants, and partners inside Superadmin (`superadminbackend` + `superadminfe`), and plans to bring `pegatto` and `qintra` website CMS management into Superadmin later.

Moving Foyertech's CMS into a **dedicated, self-contained Django app (`foyertech_cms`) inside `superadminbackend`** consolidates website content management into the same Superadmin platform while keeping every website completely isolated from other backend apps and tables.

---

## 2. Goals, Non-Goals & Anti-Goals

### Goals
- Create a completely self-contained Django app `foyertech_cms` in `superadminbackend` with full feature parity for everything `foyertech`'s Payload CMS manages today:
  - **9 Global Pages**: `home-page`, `about-page`, `careers-page`, `services-page`, `industries-page`, `pegatto-page`, `qintra-page`, `contact-page`, `site-settings`
  - **6 Locked Service Detail Pages**: `ai-automation`, `custom-software-development`, `software-testing`, `saas-product-engineering`, `data-analytics`, `it-consulting`
  - **6 Locked Industry Detail Pages**: `education`, `manufacturing`, `retail`, `real-estate`, `hr-workforce`, `it-technology`
  - **Media Library**: Dedicated Cloudflare R2 storage pointing to Foyertech's existing R2 bucket (`FOYERTECH_R2_*`), with local filesystem fallback (`media/foyertech/`) when R2 env vars are unset
  - **Email Configs**: Dedicated encrypted SMTP profiles + verify/test-email endpoint
  - **Instant Cache Revalidation**: Best-effort HTTP webhook to `foyertech`'s `POST /api/revalidate` on every content save
- Serve public read APIs returning the **exact JSON shape** expected by `foyertech`'s existing `src/lib/cms/*Mapper.ts` mappers (with media IDs resolved to `{ id, url, alt, filename, mimeType, filesize, width, height }`).
- Provide a repeatable seed command (initializes the 9 pages + 6 services + 6 industries) and a one-time Payload Postgres import command so existing live/local Payload data migrates cleanly without losing R2 media URLs.

### Non-Goals (Phase 1)
- No changes to `superadminfe` UI (Phase 2).
- No changes to `foyertech` Next.js frontend or Payload removal (Phase 3).
- No shared `cms_core` abstraction for Pegatto/Qintra.
- No duplicate `Leads` snapshot table (`foyertech`'s `/api/contact` already posts directly to `CRMSuperAdmin`'s `LeadsCRUD/`).
- No granular per-role RBAC yet (all authenticated Superadmin users have access in Phase 1; structured behind a single permission class so RBAC scales cleanly later).

### Anti-Goals
- **Never disturb existing `superadminbackend` apps, models, migrations, `STORAGES["academy_videos"]`, or global email/SMTP settings.** `foyertech_cms` must be additive and isolated (only registering itself in `INSTALLED_APPS` and `CRM/urls.py`).
- **Never expose raw encrypted SMTP secrets or plaintext passwords** in any API response.
- **Never leave any `foyertech_cms` admin endpoint accidentally `AllowAny`** (remember `CRM/settings.py` has no global `DEFAULT_PERMISSION_CLASSES`).

---

## 3. Architectural Approaches Considered

| Approach | Summary | Trade-offs | Decision |
|---|---|---|---|
| **A. Multi-site shared `website_cms` app** | One Django app serving Foyertech, Pegatto, and Qintra via a `Website` registry. | Reuses plumbing, but `pegatto` has fundamentally different domain models (blog, threaded comments, assessments, newsletters, Cloudinary), risking a monolith like `CRMSuperAdmin`. | Rejected |
| **B. Shared `cms_core` + per-website apps** | Shared media/SMTP/webhook core + `cms_foyertech`, `cms_pegatto`, `cms_qintra`. | Avoids duplication across sites, but introduces cross-app coupling and premature abstraction before Pegatto/Qintra are migrated. | Rejected |
| **C. Dedicated self-contained app per website (`foyertech_cms`) with 5 tables + validated JSONB** | Standalone `foyertech_cms/` Django app owning its own 5 models, R2 client, SMTP encryption, webhook dispatcher, and URLs. | 100% isolation (zero impact on other backend apps or future websites), 1-query page reads, 1-to-1 match with `foyertech`'s existing mappers, simple migrations. Minor future duplication if Pegatto/Qintra are added later, which is acceptable for strict website isolation. | **Selected** |

---

## 4. Detailed Backend Design (`superadminbackend/foyertech_cms/`)

### 4.1 Isolation Rules
- The only edits outside `foyertech_cms/` in `superadminbackend` are:
  1. Adding `'foyertech_cms'` to `INSTALLED_APPS` in `CRM/settings.py`.
  2. Mounting `foyertech_cms.urls` in `CRM/urls.py`.
  3. Adding any missing Python package (e.g., `cryptography` if not already installed) to `requirements.txt`.
- All env vars are prefixed with `FOYERTECH_` so they never collide with `partneracademy` R2 vars or `CRM/settings.py` email vars.

### 4.2 Data Models (5 Tables, `db_table` prefixed `foyertech_cms_*`)

1. **`FoyertechMedia`** (`foyertech_cms_media`)
   - `id` (BigAutoField PK)
   - `legacy_payload_id` (IntegerField, nullable, unique — used during one-time Payload DB import to remap media IDs inside JSONB)
   - `alt` (CharField, max_length=255, required)
   - `filename` (CharField, max_length=255)
   - `r2_key` (CharField, max_length=512, unique — e.g. `media/hero-poster.webp`)
   - `url` (URLField, max_length=1024 — public R2 URL `${FOYERTECH_R2_PUBLIC_URL}/${r2_key}` or local `/media/foyertech/...`)
   - `mime_type` (CharField, max_length=128)
   - `filesize` (BigIntegerField, default=0)
   - `width` (IntegerField, nullable)
   - `height` (IntegerField, nullable)
   - `created_by` / `updated_by` (FK to `settings.AUTH_USER_MODEL`, nullable, `SET_NULL`)
   - `created_at` / `updated_at` (DateTimeField)
   - Upload limit: **50 MB** (matching `foyertech/src/payload.config.ts`). Image dimensions (`width`/`height`) extracted via Pillow when `mime_type` starts with `image/`.
   - On delete: removes object from R2 (or local fallback dir) and deletes DB row. (Returns `409 Conflict` if referenced by any page/service/industry unless `?force=true` is passed, or clears dangling refs gracefully on read.)

2. **`FoyertechPage`** (`foyertech_cms_page`)
   - `id` (BigAutoField PK)
   - `slug` (CharField, max_length=64, unique, choices = the 9 locked global slugs)
   - `title` (CharField, max_length=128)
   - `content` (JSONField, default=dict — structured tabs/groups/arrays matching Payload global JSON; media fields store integer `FoyertechMedia.id` or `null`)
   - `updated_by` (FK to `settings.AUTH_USER_MODEL`, nullable, `SET_NULL`)
   - `created_at` / `updated_at` (DateTimeField)
   - Locked to the 9 slugs: `home-page`, `about-page`, `careers-page`, `services-page`, `industries-page`, `pegatto-page`, `qintra-page`, `contact-page`, `site-settings`. Admin API supports `GET` (list/detail) and `PUT`/`PATCH` only (no create/delete).

3. **`FoyertechService`** (`foyertech_cms_service`)
   - `id` (BigAutoField PK)
   - `slug` (CharField, max_length=64, unique, choices = the 6 locked service slugs)
   - `title` (CharField, max_length=64)
   - `display_order` (PositiveSmallIntegerField, default=1)
   - `content` (JSONField, default=dict — `theme`, `hero`, `capabilities`, `process`, `framework`, `faq`, `ctaBanner`, `seo`)
   - `updated_by` (FK to `settings.AUTH_USER_MODEL`, nullable, `SET_NULL`)
   - `created_at` / `updated_at` (DateTimeField)
   - Ordered by `display_order`. Admin API supports `GET` (list/detail) and `PUT`/`PATCH` only (update-only, no create/delete).

4. **`FoyertechIndustry`** (`foyertech_cms_industry`)
   - `id` (BigAutoField PK)
   - `slug` (CharField, max_length=64, unique, choices = the 6 locked industry slugs)
   - `title` (CharField, max_length=64)
   - `display_order` (PositiveSmallIntegerField, default=1)
   - `content` (JSONField, default=dict — `theme`, `hero`, `solutions`, `platform`, `methodology`, `faq`, `ctaBanner`, `seo`)
   - `updated_by` (FK to `settings.AUTH_USER_MODEL`, nullable, `SET_NULL`)
   - `created_at` / `updated_at` (DateTimeField)
   - Ordered by `display_order`. Admin API supports `GET` (list/detail) and `PUT`/`PATCH` only (update-only, no create/delete).

5. **`FoyertechEmailConfig`** (`foyertech_cms_email_config`)
   - `id` (BigAutoField PK)
   - `name` (CharField, max_length=128, unique)
   - `purpose` (CharField, max_length=32, choices: `default`, `notifications`, `newsletters`, `careers`, `other`, default=`default`)
   - `is_active` (BooleanField, default=True)
   - `is_default` (BooleanField, default=False)
   - `host` (CharField, max_length=255)
   - `port` (PositiveIntegerField, default=587)
   - `secure` (BooleanField, default=False — TLS/SSL toggle)
   - `user` (CharField, max_length=255)
   - `password_encrypted` (TextField, blank=True — AES-256-GCM encrypted using `FOYERTECH_EMAIL_ENCRYPTION_KEY`, never returned by API)
   - `from_name` (CharField, max_length=128, blank=True)
   - `from_email` (EmailField)
   - `reply_to` (EmailField, blank=True)
   - `created_by` / `updated_by` (FK to `settings.AUTH_USER_MODEL`, nullable, `SET_NULL`)
   - `created_at` / `updated_at` (DateTimeField)
   - Behavior parity with Payload `EmailConfigs`:
     - API accepts write-only `password`; returns `has_password: bool` and never returns `password` or `password_encrypted`.
     - Saving with `is_default=True` atomically unsets `is_default` on all sibling `FoyertechEmailConfig` rows inside a transaction.
     - Dedicated `POST .../email-configs/<id>/test/` endpoint verifies SMTP connection and sends a test email to a supplied `to` address (using Python `smtplib` directly — never touching Django's global `EMAIL_*` settings).

### 4.3 Schema Validation & Media Resolution
- **Validation (`foyertech_cms/schemas/`):**
  - Each of the 9 pages + `service` + `industry` has a declarative schema definition (matching the tabs, field types, max lengths, hex color validation, and media field paths in `foyertech/src/globals/*.ts` and `foyertech/src/collections/{Services,Industries}.ts`).
  - Also exposes a read-only `GET .../admin/schemas/` endpoint returning the field definitions (tabs, labels, maxLength, field types, media slots) so Phase 2 (`superadminfe`) can render forms directly from the same source of truth!
  - **Merge & validation semantics *(Design Call)*:**
    - `PUT` replaces `content` wholesale and validates all sections of the submitted document.
    - `PATCH` merges submitted top-level section/tab keys into existing `content` (preserving untouched tabs) and validates only the submitted sections — allowing safe tab-by-tab editing even on freshly seeded `{}` rows.
    - Both `PUT` and `PATCH` verify hex colors, max lengths, required fields within validated sections, and that every referenced `FoyertechMedia` ID exists.
- **Media Resolution on Read (`foyertech_cms/services/media_resolver.py`):**
  - **Admin reads** return raw `content` (with integer media IDs) plus a `resolved_media` map (`{ "<id>": { id, url, alt, filename, mimeType, width, height } }`) so `superadminfe` can both display previews and submit integer IDs cleanly.
  - **Public reads** return the **exact expanded JSON shape** expected by `foyertech`'s `*Mapper.ts` (every media field path expanded inline to `{ id, url, alt, filename, mimeType, filesize, width, height }` or `null`, with `Services` and `Industries` also including top-level `id`, `title`, `slug`, `displayOrder`, `updatedAt`).

### 4.4 Storage Service (`foyertech_cms/services/r2_storage.py`)
- Dedicated `boto3` S3 client configured exclusively from:
  - `FOYERTECH_R2_ACCESS_KEY_ID`
  - `FOYERTECH_R2_SECRET_ACCESS_KEY`
  - `FOYERTECH_R2_ENDPOINT`
  - `FOYERTECH_R2_BUCKET`
  - `FOYERTECH_R2_PUBLIC_URL`
  - `FOYERTECH_R2_PREFIX` (default: `media`)
- If `FOYERTECH_R2_BUCKET` is configured: uploads to R2 with `region_name='auto'`, `addressing_style='path'`, and constructs public URL `${FOYERTECH_R2_PUBLIC_URL}/${prefix}/${unique_filename}` (matching `foyertech/src/lib/payload/env.ts`).
- If R2 env vars are unset (local dev): saves under `MEDIA_ROOT / "foyertech"` and serves via `/media/foyertech/...`.

### 4.5 Cache Revalidation Webhook (`foyertech_cms/services/revalidation.py`)
- Configured via:
  - `FOYERTECH_REVALIDATE_URL` (e.g. `https://foyertech.com/api/revalidate`)
  - `FOYERTECH_REVALIDATE_SECRET`
- On every successful save of `FoyertechPage`, `FoyertechService`, `FoyertechIndustry`, or `FoyertechMedia` (when `alt` changes):
  - Computes the exact Next.js cache tags matching `foyertech` today:
    - Page save: `["global:<slug>"]` (plus `["global:careers-page"]` when `about-page` is saved, matching `AboutPage.ts`)
    - Service save: `["collection:services", "collection:services:<slug>"]`
    - Industry save: `["collection:industries", "collection:industries:<slug>"]`
    - Media `alt` update or `?force=true` delete *(Design Call)*: scans the 21 `FoyertechPage`/`FoyertechService`/`FoyertechIndustry` JSONB records (reusing the same reference scanner used for the `409 Conflict` delete guard) and emits the exact `global:<slug>` / `collection:services:<slug>` / `collection:industries:<slug>` tags for all referencing documents.
  - Sends `POST` with `X-Revalidate-Secret: <secret>` and JSON `{ "tags": [...] }` with a short timeout (5s).
  - **Best-effort / non-blocking on failure:** Logs a warning and includes `"revalidation": { "triggered": bool, "error": str | null }` in the admin API response, without rolling back the saved DB transaction.

### 4.6 URL Routing & Authentication
Mounted in `CRM/urls.py` under `<str:tenant_name>/foyertech-cms/` (for seamless `superadminfe` RTK Query integration) and also `/api/foyertech-cms/public/` (stable non-tenant URL for `foyertech` Next.js server components):

- **Admin Endpoints** — `authentication_classes = [JWTAuthentication]`, `permission_classes = [FoyertechCmsAdminPermission]`:
  - **`FoyertechCmsAdminPermission` & `tenant_name` *(Design Call)*:** Allows any authenticated non-partner Superadmin user (`request.user.is_authenticated` and `not getattr(request.user, "Partner_Id", None)`), isolated in one permission class so role-based checks can be plugged in later without touching views. The `<str:tenant_name>` path segment is accepted for `superadminfe` `baseApi` compatibility and not hardcoded to a single tenant slug (matching `tenant_management` and `partner`).
  - `GET /<tenant>/foyertech-cms/admin/schemas/` — field schema metadata for all pages/services/industries
  - `GET /<tenant>/foyertech-cms/admin/pages/` — list the 9 pages (slug, title, updated_at, updated_by)
  - `GET, PUT, PATCH /<tenant>/foyertech-cms/admin/pages/<slug>/`
  - `GET /<tenant>/foyertech-cms/admin/services/` — list the 6 services ordered by `display_order`
  - `GET, PUT, PATCH /<tenant>/foyertech-cms/admin/services/<slug>/`
  - `GET /<tenant>/foyertech-cms/admin/industries/` — list the 6 industries ordered by `display_order`
  - `GET, PUT, PATCH /<tenant>/foyertech-cms/admin/industries/<slug>/`
  - `GET, POST /<tenant>/foyertech-cms/admin/media/` — paginated list (search by `alt`/`filename`, filter by `mime_type` prefix) + multipart file upload
  - `GET, PATCH, DELETE /<tenant>/foyertech-cms/admin/media/<id>/`
  - `GET, POST /<tenant>/foyertech-cms/admin/email-configs/`
  - `GET, PUT, PATCH, DELETE /<tenant>/foyertech-cms/admin/email-configs/<id>/`
  - `POST /<tenant>/foyertech-cms/admin/email-configs/<id>/test/` — verify SMTP & send test email

- **Public Read-Only Endpoints** — `authentication_classes = []`, `permission_classes = [FoyertechCmsPublicApiKeyPermission]`:
  - Checks `X-Foyertech-CMS-Key` header against `FOYERTECH_CMS_API_KEY` using constant-time comparison (`hmac.compare_digest`). (If `FOYERTECH_CMS_API_KEY` is unset and `DEBUG=True`, allows local dev access with a warning; if unset in production `DEBUG=False`, denies access `503`/`403` to fail closed.)
  - `GET /api/foyertech-cms/public/pages/<slug>/`
  - `GET /api/foyertech-cms/public/services/` — all 6 services ordered by `display_order`
  - `GET /api/foyertech-cms/public/services/<slug>/`
  - `GET /api/foyertech-cms/public/industries/` — all 6 industries ordered by `display_order`
  - `GET /api/foyertech-cms/public/industries/<slug>/`

### 4.7 Management Commands (Seeding & Payload Migration)
1. **`python manage.py seed_foyertech_cms`** — Idempotent command that ensures all 9 `FoyertechPage` rows, 6 `FoyertechService` rows, and 6 `FoyertechIndustry` rows exist with skeleton `content={}` *(Design Call: keeps `superadminbackend` decoupled from `foyertech/public/` static assets; `foyertech`'s `*Mapper.ts` already provides static fallbacks for empty fields, and `import_foyertech_payload` populates existing live content)*. Does not overwrite already-populated rows unless `--reset` is passed.
2. **`python manage.py import_foyertech_payload --source-json <path>`** (plus a small export script in `foyertech` or direct `--payload-db-url` reader) — Imports existing Payload `media` (preserving existing R2 keys/URLs and `legacy_payload_id`), 9 globals, 6 services, 6 industries (remapping Payload media IDs -> `FoyertechMedia.id`), and `email_configs` (re-encrypting SMTP passwords with `FOYERTECH_EMAIL_ENCRYPTION_KEY` when Payload's decryption key is supplied).

---

## 5. What's Left to the Builder
- Exact internal layout of `foyertech_cms/` modules (`models.py`, `serializers.py`, `views.py`, `permissions.py`, `urls.py`, `schemas/`, `services/`, `management/commands/`, `tests/`).
- Standard DRF response envelope consistency (follow `sa_notifications` / `tenant_management` DRF `Response` style with standard HTTP status codes, pagination via `FlexiblePageNumberPagination` for media list).
- Detailed field-by-field translation of each of the 9 globals + `Services` + `Industries` from `foyertech/src/globals/*.ts` and `foyertech/src/collections/{Services,Industries}.ts` into `foyertech_cms/schemas/`.
- Unit & API tests covering models, AES-256-GCM encryption/decryption, R2 storage mocking, schema validation, media ID expansion, revalidation webhook dispatch, permission enforcement (JWT + API key fail-closed), and seed/import idempotency.
