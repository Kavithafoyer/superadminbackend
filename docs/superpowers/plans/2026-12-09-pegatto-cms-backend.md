# Pegatto Website CMS Backend (`superadminbackend/pegatto_cms/`) — Phase 1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the isolated Django app `superadminbackend/pegatto_cms/` (13 `pegatto_cms_*` tables — zero duplicate Leads table, using Superadmin CRM `LeadsCRUD` as the single lead source of truth — plus R2/SMTP/email/Lexical/CRM/IndexNow/revalidation services, Admin & Public APIs) and the idempotent `import_pegatto_payload` command to migrate Pegatto's live `test` PostgreSQL DB and 111 Cloudinary assets into the **local Superadmin DB** and Cloudflare R2 bucket `pegatto-website`.

**Architecture:** Self-contained Django app under `superadminbackend/pegatto_cms/` mirroring `foyertech_cms/` isolation conventions (zero shared `cms_core`, zero modifications to existing apps, `STORAGES`, or global `EMAIL_*`), touching only `CRM/settings.py` (`INSTALLED_APPS`) and `CRM/urls.py` (2 URL mounts). Public `GET` endpoints return exact `pegatto-website` camelCase contracts with `pagination_class = None`; public `POST` endpoints handle comments, leads, newsletter, assessments, and partner registrations with encrypted SMTP notifications and CRM sync.

**Tech Stack:** Django 5.2.11, Django REST Framework 3.16, SimpleJWT, PostgreSQL (`psycopg2`), `boto3` (Cloudflare R2), `cryptography` (`scrypt` + AES-256-GCM), `Pillow`, `requests`.

**Spec:** `docs/superpowers/specs/2026-12-09-pegatto-cms-backend-design.md`

## Global Constraints
- **Local Superadmin DB ONLY during Phase 1:** Do NOT run migrations or `import_pegatto_payload` against the live Superadmin DB (`163.123.181.180` / `pegatto_superadmin`). All development, tests, and initial data import run against the **local Superadmin DB** (`localhost` / `SUPERADMIN_DB`).
- **Strict app isolation:** Only `CRM/settings.py` (`INSTALLED_APPS`) and `CRM/urls.py` (2 mounts) may be modified outside `pegatto_cms/`. Never modify `foyertech_cms/`, `CRMSuperAdmin/`, global `STORAGES`, or global `EMAIL_*`.
- **Migrations git staging:** `.gitignore` ignores `*/migrations/*.py`; always stage `pegatto_cms/migrations/0001_initial.py` explicitly with `git add -f`. Generate it via Django `MigrationAutodetector` (`trim_to_apps={"pegatto_cms"}`) so unrelated apps' unmigrated fields never interfere.
- **Public API security:** `pagination_class = None` on all public `GET` endpoints; `PegattoCmsPublicApiKeyPermission` fails closed when `DEBUG=False`; `commenter_email` is ALWAYS masked as `""` on public comment endpoints; `password_encrypted` is NEVER serialized; drafts and pending/spam comments NEVER appear on public read endpoints.
- **Non-blocking side effects:** Email sends, CRM sync, IndexNow pings, and Next.js revalidation webhooks must NEVER raise uncaught exceptions that abort a CMS save or public submission.
- **Never delete or mutate source Cloudinary assets or live `test` DB rows** during migration.
- **Test runner:** `.\env\Scripts\python.exe manage.py test pegatto_cms --keepdb` (run from `superadminbackend/`).

## Review Focus
- **Draft vs. Publish validation & public leakage (`PegattoPost` / `PegattoLandingPage`):** Saving a `draft` with missing `category`/`author`/`featured_image`/`content_html` or incomplete landing-page arrays must succeed, while setting `status="published"` without required fields must return `400`; drafts must never appear in `GET api/pegatto-cms/public/posts/` or `landing-pages/`.
- **Comment privacy, honeypot, and moderation cascade:** `POST api/pegatto-cms/public/comments/` with non-empty `website_url` must return `200 {"success": true, "isSpamDropped": true}` without creating a DB row; `GET comments/<slug>/` must mask `authorEmail: ""`, omit `pending`/`spam` comments, and promote orphaned replies to top-level; admin `DELETE comments/<id>/` must cascade-delete child replies.
- **Media delete referential integrity across all consumers:** `DELETE admin/media/<id>/` must return `409` with `referenced_by` when referenced by `PegattoAuthor.avatar`, `PegattoPost.{featured_image,meta_image}`, inline `<img src="...r2_key...">` in `PegattoPost.content_html`, `PegattoLandingPage.{hero_image,inside_image,roles_image,meta_image}`, or `PegattoProductDemo.{video,custom_thumbnail}` — and succeed with `?force=true`.
- **Lexical→HTML conversion, XSS sanitization, and R2 URL rewriting:** All 12 live Lexical node types (`root, paragraph, heading, text[1/2/8/16/64], linebreak, list, listitem, quote, table, tablerow, tablecell, upload`) must convert losslessly, inline `upload` IDs must rewrite to new R2 URLs, and `<script>` / `on*` / `javascript:` payloads must be stripped by `sanitize_html`.
- **Idempotency & zero Cloudinary remnants in `import_pegatto_payload`:** Re-running `import_pegatto_payload` must never duplicate rows or re-upload already-migrated media, and post-import verification must confirm zero `res.cloudinary.com` URLs remain across `PegattoMedia`, `PegattoPost.content_html`, and `PegattoProductDemo.thumbnail_url`.

---

### Task 1: App Scaffold, Constants, Permissions, 13 Models, and `0001_initial.py`

**Files:**
- Create: `pegatto_cms/__init__.py`, `pegatto_cms/apps.py`, `pegatto_cms/constants.py`, `pegatto_cms/permissions.py`, `pegatto_cms/models.py`, `pegatto_cms/admin.py`
- Create: `pegatto_cms/urls.py`, `pegatto_cms/public_urls.py` (minimal empty `urlpatterns = []` stubs for initial wiring)
- Create: `pegatto_cms/migrations/__init__.py`, `pegatto_cms/migrations/0001_initial.py`
- Modify: `CRM/settings.py` (add `'pegatto_cms'` to `INSTALLED_APPS`), `CRM/urls.py` (add `<str:tenant_name>/pegatto-cms/` and `api/pegatto-cms/public/` mounts)
- Create: `pegatto_cms/tests/__init__.py`, `pegatto_cms/tests/test_models_and_permissions.py`

**Interfaces:**
- Produces:
  - Constants: `AUTHOR_ROLE_CHOICES`, `MEDIA_RESOURCE_TYPE_CHOICES`, `PUBLISH_STATUS_CHOICES`, `CTA_VARIANT_CHOICES`, `LANDING_INDUSTRY_CHOICES`, `PRODUCT_DEMO_CHOICES`, `ASSESSMENT_PRODUCT_CHOICES`, `COMMENT_STATUS_CHOICES`, `LEAD_SOURCE_CHOICES`, `CRM_SYNC_STATUS_CHOICES`, `NEWSLETTER_STATUS_CHOICES`, `NEWSLETTER_SOURCE_CHOICES`, `ASSESSMENT_BAND_CHOICES`, `EMAIL_PURPOSE_CHOICES`, `MAX_IMAGE_UPLOAD_BYTES = 2 * 1024 * 1024`, `MAX_VIDEO_UPLOAD_BYTES = 80 * 1024 * 1024`, `format_slug(value: str) -> str`, `normalize_tag_name(value: str) -> str`.
  - Permissions: `PegattoCmsAdminPermission`, `PegattoCmsPublicApiKeyPermission` (`X-Pegatto-CMS-Key` vs `PEGATTO_CMS_API_KEY`, fail-closed when `DEBUG=False`).
  - All 13 Django models (`PegattoCategory`, `PegattoTag`, `PegattoMedia`, `PegattoAuthor`, `PegattoPost`, `PegattoLandingPage`, `PegattoProductDemo`, `PegattoComment`, `PegattoNewsletterSubscriber`, `PegattoAssessmentTemplate`, `PegattoAssessmentSubmission` with flat submitter snapshot + `crm_lead_id`, `PegattoEmailConfig`, `PegattoEmailSettings` with `.get_solo()`).

- [ ] **Step 1: Write failing tests in `pegatto_cms/tests/test_models_and_permissions.py`**
  - Test `format_slug` and `normalize_tag_name` (`"School ERP"` → `"#schoolerp"`, slug `"schoolerp"`).
  - Test `PegattoTag.save()` auto-normalizes `name` and `slug`, `PegattoCategory.save()` auto-generates `slug`.
  - Test `PegattoPost` allows saving a draft with `category=None`, `author=None`, `featured_image=None`, blank `content_html`.
  - Test `PegattoEmailConfig` enforces single `is_default=True` atomically when saving a new default.
  - Test `PegattoEmailSettings.get_solo()` creates/returns singleton `pk=1` with default `recipient_emails=["admin@pegatto.in"]`.
  - Test `PegattoCmsAdminPermission` (allows non-partner authenticated user, denies anonymous & partner users) and `PegattoCmsPublicApiKeyPermission` (denies missing/wrong key when `DEBUG=False`, allows exact key via `hmac.compare_digest`).

- [ ] **Step 2: Run test to verify RED**
  - Run: `.\env\Scripts\python.exe manage.py test pegatto_cms.tests.test_models_and_permissions --keepdb`
  - Expected: FAIL (`ModuleNotFoundError: No module named 'pegatto_cms'`).

- [ ] **Step 3: Implement app scaffold, constants, permissions, 13 models, admin registration, `CRM/settings.py` + `CRM/urls.py` mounts, and generate `0001_initial.py`**
  - Implement all 13 models with exact `db_table = "pegatto_cms_<name>"` and field specs from Spec Section 4.
  - Generate `pegatto_cms/migrations/0001_initial.py` using `MigrationAutodetector` (`trim_to_apps={"pegatto_cms"}`).
  - Ensure `superadminbackend/.env` points to the **local Superadmin DB** before running `manage.py migrate pegatto_cms` (or apply cleanly to local DB).

- [ ] **Step 4: Run test to verify GREEN**
  - Run: `.\env\Scripts\python.exe manage.py test pegatto_cms.tests.test_models_and_permissions --keepdb`
  - Expected: PASS (0 failures).

- [ ] **Step 5: Commit Task 1**
  - `git add -f pegatto_cms/migrations/0001_initial.py`
  - `git add pegatto_cms/ CRM/settings.py CRM/urls.py`
  - `git commit -m "feat(pegatto_cms): scaffold app, 13 models, permissions, and initial migration"`

---

### Task 2: Core Services (`crypto`, `r2_storage`, `lexical_converter`, `media_refs`, `revalidation`, `indexnow`)

**Files:**
- Create: `pegatto_cms/services/__init__.py`
- Create: `pegatto_cms/services/crypto.py`
- Create: `pegatto_cms/services/r2_storage.py`
- Create: `pegatto_cms/services/lexical_converter.py`
- Create: `pegatto_cms/services/media_refs.py`
- Create: `pegatto_cms/services/revalidation.py`
- Create: `pegatto_cms/services/indexnow.py`
- Create: `pegatto_cms/tests/test_services.py`

**Interfaces:**
- Produces:
  - `crypto.py`: `encrypt_secret(plaintext, key_material=None) -> str`, `decrypt_secret(encrypted, key_material=None) -> str`, `is_encrypted_secret(value) -> bool` (`scrypt` + AES-256-GCM `enc:v1:...`, salt `b"pegatto-email-config-v1"`, env `PEGATTO_EMAIL_ENCRYPTION_KEY` fallback `settings.SECRET_KEY`).
  - `r2_storage.py`: `upload_media_file(file_obj, filename, content_type) -> dict`, `upload_bytes_to_r2(raw_bytes, filename, content_type, key_hint=None) -> dict`, `delete_media_file(r2_key) -> None`, `validate_media_upload(filename, content_type, size) -> str` (returns `'image' | 'video'`, raises `ValueError` on >2MB image, >80MB video, or disallowed type; reads `PEGATTO_R2_*` with credential fallback to `FOYERTECH_R2_{ACCESS_KEY_ID,SECRET_ACCESS_KEY,ENDPOINT}`).
  - `lexical_converter.py`: `lexical_to_html(lexical_json, media_lookup: dict[int, dict] | None = None) -> str`, `sanitize_html(raw_html: str) -> str`.
  - `media_refs.py`: `find_referencing_documents(media: PegattoMedia) -> list[dict]` (returns `[{"type", "id", "slug", "title", "tags"}]` across authors, posts featured/meta/inline `content_html`, landing pages hero/inside/roles/meta, product demos video/custom_thumbnail).
  - `revalidation.py`: `trigger_revalidation(tags: list[str]) -> dict` (POST to `PEGATTO_REVALIDATE_URL` with `X-Revalidate-Secret: PEGATTO_REVALIDATE_SECRET`, 5s timeout, never raises).
  - `indexnow.py`: `build_post_url(slug) -> str`, `build_landing_page_url(industry, slug) -> str` (`/products/pegatto-people/<slug>` for `pegatto-people`, `/industries/<industry>/<slug>` otherwise), `ping_indexnow(url: str) -> dict` (3s timeout, never raises).

- [ ] **Step 1: Write failing tests in `pegatto_cms/tests/test_services.py`**
  - Pin every Review Focus requirement for services:
    - AES-256-GCM encrypt/decrypt round-trip with 64-char `PEGATTO_EMAIL_ENCRYPTION_KEY` and `SECRET_KEY` fallback.
    - R2 upload using `PEGATTO_R2_BUCKET=pegatto-website` with `FOYERTECH_R2_*` fallback credentials; rejects >2MB image and >80MB video; local fallback when bucket blank.
    - `lexical_to_html` covers all 12 live Lexical node types + text format bitmasks `1, 2, 8, 16, 64` + inline `upload` R2 URL rewrite; `sanitize_html` strips `<script>`, `onclick`, `javascript:` hrefs while keeping tables, headings, links, and R2 `<img>` tags.
    - `find_referencing_documents` catches author avatar, post featured/meta, inline `<img src="...r2_key...">` in `content_html`, landing page images, and product demo video/thumbnail.
    - `revalidation.trigger_revalidation` handles 200, non-2xx, network error, and blank URL without raising.
    - `indexnow.build_landing_page_url("pegatto-people", "hr-ops")` returns `https://pegatto.in/products/pegatto-people/hr-ops` while `pegatto-education` returns `https://pegatto.in/industries/pegatto-education/...`; `ping_indexnow` handles missing key / timeout without raising.

- [ ] **Step 2: Run test to verify RED**
  - Run: `.\env\Scripts\python.exe manage.py test pegatto_cms.tests.test_services --keepdb`
  - Expected: FAIL (`ModuleNotFoundError`).

- [ ] **Step 3: Implement all 6 service modules**

- [ ] **Step 4: Run test to verify GREEN**
  - Run: `.\env\Scripts\python.exe manage.py test pegatto_cms.tests.test_services --keepdb`
  - Expected: PASS (0 failures).

- [ ] **Step 5: Commit Task 2**
  - `git add pegatto_cms/services/ pegatto_cms/tests/test_services.py`
  - `git commit -m "feat(pegatto_cms): add R2, crypto, Lexical-to-HTML, media refs, revalidation, and IndexNow services"`

---

### Task 3: Email Notification Engine & CRM Sync Service (`email_service`, `crm_sync`)

**Files:**
- Create: `pegatto_cms/services/email_service.py`
- Create: `pegatto_cms/services/crm_sync.py`
- Create: `pegatto_cms/tests/test_email_and_crm.py`

**Interfaces:**
- Consumes: `PegattoEmailConfig`, `PegattoEmailSettings`, `crypto.decrypt_secret`.
- Produces:
  - `email_service.py`:
    - `send_notification_email(event_type: str, data: dict) -> dict` (supports all 7 types: `contact`, `product_enquiry`, `assessment`, `assessment_demo`, `newsletter`, `comment`, `partner_registration`; gates on `PegattoEmailSettings.enabled` + channel toggle + `recipient_emails`; builds admin CTA links with `PEGATTO_SUPERADMIN_UI_URL` fallback `PEGATTO_SITE_URL`; never raises).
    - `send_partner_confirmation_email(data: dict) -> dict` (always attempts SMTP send directly to applicant email regardless of `EmailSettings` toggles; exact Pegatto Global Implementation Partner Program template; never raises).
    - `verify_and_send_test_email(config: PegattoEmailConfig, to_email: str) -> dict` (returns `{"ok": True, "error": None}` or `{"ok": False, "error": str}`).
  - `crm_sync.py`:
    - `normalize_product_key(raw_product, interest="", topic="") -> str`
    - `build_crm_lead_payload(kind: str, data: dict) -> dict` (exact `buildFoyertechCrmPayload.ts` contract for `contact`, `product_enquiry`, `assessment`, `assessment_demo`, `partner_registration`)
    - `send_lead_to_crm(payload: dict) -> dict` (POST to `PEGATTO_CRM_API_URL`, 15s timeout, extracts `crm_lead_id` from `id`/`LeadId`/`Partner.Partner_Id`/`Partner.id`/`Partner_Id`, returns `{"success": bool, "crm_lead_id": str | None, "error": str | None, "status_code": int | None}`).

- [ ] **Step 1: Write failing tests in `pegatto_cms/tests/test_email_and_crm.py`**
  - Test all 7 admin notification templates render escaped HTML with correct subject prefixes and channel gating (including `partner_registration` using `notify_contact`, and skipping when `enabled=False` or channel is `False`).
  - Test `send_partner_confirmation_email` still sends when `EmailSettings.enabled=False`.
  - Test `verify_and_send_test_email` works for both STARTTLS (`secure=False`) and `SMTP_SSL` (`secure=True`) without mutating Django `EMAIL_*`.
  - Test `build_crm_lead_payload` + `send_lead_to_crm` for direct lead, assessment lead (`requested_demo`), partner lead (`Partner_Or_Customer_Leads="Partner"`), ID extraction, and non-throwing timeout/error handling.

- [ ] **Step 2: Run test to verify RED**
  - Run: `.\env\Scripts\python.exe manage.py test pegatto_cms.tests.test_email_and_crm --keepdb`
  - Expected: FAIL (`ModuleNotFoundError`).

- [ ] **Step 3: Implement `email_service.py` and `crm_sync.py`**

- [ ] **Step 4: Run test to verify GREEN**
  - Run: `.\env\Scripts\python.exe manage.py test pegatto_cms.tests.test_email_and_crm --keepdb`
  - Expected: PASS (0 failures).

- [ ] **Step 5: Commit Task 3**
  - `git add pegatto_cms/services/email_service.py pegatto_cms/services/crm_sync.py pegatto_cms/tests/test_email_and_crm.py`
  - `git commit -m "feat(pegatto_cms): add operational email templates, SMTP tester, and CRM lead sync service"`

---

### Task 4: Admin Serializers & Admin Content/Media/Settings APIs

**Files:**
- Create: `pegatto_cms/serializers.py`
- Create: `pegatto_cms/views.py`
- Modify: `pegatto_cms/urls.py`
- Create: `pegatto_cms/tests/test_admin_content_api.py`

**Interfaces:**
- Consumes: Models (Task 1), Services (Tasks 2–3), `CRM.pagination.FlexiblePageNumberPagination`, `JWTAuthentication`.
- Produces Admin endpoints under `<tenant_name>/pegatto-cms/admin/`:
  - `media/`, `media/<int:pk>/` (upload, search, filter by `resource_type`/`category`, 409 delete guard with `referenced_by` + `?force=true`, triggers revalidation on alt update or forced delete).
  - `authors/`, `authors/<int:pk>/`
  - `categories/`, `categories/<int:pk>/`
  - `tags/`, `tags/<int:pk>/` (`?search=` filter, normalizes `#lowercase`)
  - `posts/`, `posts/<int:pk>/` (sanitizes `content_html` on write, draft leniency vs publish strictness, triggers revalidation + IndexNow on `draft -> published` transition, returns `revalidation` metadata)
  - `landing-pages/`, `landing-pages/<int:pk>/` (7-tab fields, enforces array row bounds & lengths on publish while allowing draft saves, triggers revalidation + IndexNow on publish)
  - `product-demos/`, `product-demos/<int:pk>/` (auto-syncs `thumbnail_url` from `custom_thumbnail.url`, triggers `pegatto:product-demos` revalidation)
  - `assessment-templates/`, `assessment-templates/<int:pk>/` (validates 1–10 questions, 2–4 options with score 0–2, triggers `pegatto:assessment:<product>` revalidation)
  - `email-configs/`, `email-configs/<int:pk>/`, `email-configs/<int:pk>/test/` (preserves encrypted password when omitted/blank, never serializes `password_encrypted`)
  - `email-settings/` (`GET`/`PATCH` singleton, validates non-empty `recipient_emails`)

- [ ] **Step 1: Write failing tests in `pegatto_cms/tests/test_admin_content_api.py`**
  - Test auth enforcement (401 unauthenticated, 403 partner user, 200 SuperAdmin user).
  - Test Media upload, search, alt update, 409 conflict delete guard (including inline `content_html` reference!), and `?force=true` deletion.
  - Test Post draft save (missing category/author/content allowed) vs publish validation (400 if missing required fields), HTML sanitization (`<script>` stripped), revalidation tags (`pegatto:posts`, `pegatto:post:<slug>`), and IndexNow ping ONLY on first publish transition.
  - Test LandingPage 7-tab CRUD, array row validation on publish, and revalidation + IndexNow (`/products/pegatto-people/<slug>`).
  - Test ProductDemo `thumbnail_url` sync from `custom_thumbnail` and clearing when removed.
  - Test AssessmentTemplate validation, EmailConfig CRUD/password preservation/test endpoint, and EmailSettings singleton `GET`/`PATCH`.

- [ ] **Step 2: Run test to verify RED**
  - Run: `.\env\Scripts\python.exe manage.py test pegatto_cms.tests.test_admin_content_api --keepdb`
  - Expected: FAIL (404 / missing views).

- [ ] **Step 3: Implement `serializers.py`, `views.py`, and wire `urls.py`**

- [ ] **Step 4: Run test to verify GREEN**
  - Run: `.\env\Scripts\python.exe manage.py test pegatto_cms.tests.test_admin_content_api --keepdb`
  - Expected: PASS (0 failures).

- [ ] **Step 5: Commit Task 4**
  - `git add pegatto_cms/serializers.py pegatto_cms/views.py pegatto_cms/urls.py pegatto_cms/tests/test_admin_content_api.py`
  - `git commit -m "feat(pegatto_cms): add admin CRUD APIs for content, media, demos, assessments, and email settings"`

---

### Task 5: Admin Moderation & Engagement Management APIs (Comments, Newsletter, Assessment Submissions)

**Files:**
- Modify: `pegatto_cms/serializers.py`
- Modify: `pegatto_cms/views.py`
- Modify: `pegatto_cms/urls.py`
- Create: `pegatto_cms/tests/test_admin_interactive_api.py`

**Interfaces:**
- Produces Admin endpoints under `<tenant_name>/pegatto-cms/admin/`:
  - `comments/overview/` (posts with `total_comments`, `pending_comments`, `published_comments`, `spam_comments`, `latest_comment_at`, sorted by `pending_comments DESC, total_comments DESC`)
  - `comments/thread/<int:post_id>/` (nested tree with real `commenter_email` & all statuses, `created_at ASC`)
  - `comments/reply/` (`POST {post_id, parent_id, content}` -> strips HTML, min len 2, creates published reply with `is_author=True` using logged-in admin name/email, triggers `pegatto:comments:<slug>` revalidation)
  - `comments/<int:pk>/status/` (`PATCH {status: published|pending|spam}`, triggers revalidation)
  - `comments/<int:pk>/` (`DELETE` cascade-deletes replies, triggers revalidation)
  - `newsletter-subscribers/`, `newsletter-subscribers/<int:pk>/` (list with `status`, `source`, `search`; create/patch/delete)
  - `assessment-submissions/`, `assessment-submissions/<int:pk>/` (list with `product`, `band`, `requested_demo`, `crm_sync_status`, `search` across `submitter_name`/`submitter_email`/`submitter_company`; retrieve/delete)

- [ ] **Step 1: Write failing tests in `pegatto_cms/tests/test_admin_interactive_api.py`**
  - Test Comments overview ordering (`pending_comments DESC`), full thread with real `commenter_email`, admin reply (`is_author=True` + revalidation), status change (`published` → `spam`), and cascade delete removing direct child replies.
  - Test Newsletter Subscriber CRUD/filtering and Assessment Submission list/filter (`product`, `band`, `requested_demo`, `search`)/detail/delete.

- [ ] **Step 2: Run test to verify RED**
  - Run: `.\env\Scripts\python.exe manage.py test pegatto_cms.tests.test_admin_interactive_api --keepdb`
  - Expected: FAIL (404).

- [ ] **Step 3: Implement interactive admin serializers, views, and URL routes**

- [ ] **Step 4: Run test to verify GREEN**
  - Run: `.\env\Scripts\python.exe manage.py test pegatto_cms.tests.test_admin_interactive_api --keepdb`
  - Expected: PASS (0 failures).

- [ ] **Step 5: Commit Task 5**
  - `git add pegatto_cms/serializers.py pegatto_cms/views.py pegatto_cms/urls.py pegatto_cms/tests/test_admin_interactive_api.py`
  - `git commit -m "feat(pegatto_cms): add admin comments moderation, newsletter, and assessment submission APIs"`

---

### Task 6: Public Read & Public Write APIs (`api/pegatto-cms/public/...`)

**Files:**
- Create: `pegatto_cms/public_serializers.py`
- Create: `pegatto_cms/public_views.py`
- Modify: `pegatto_cms/public_urls.py`
- Create: `pegatto_cms/tests/test_public_api.py`

**Interfaces:**
- Produces all 9 Public `GET` endpoints (`pagination_class = None`) and all 7 Public `POST` endpoints under `api/pegatto-cms/public/` (protected by `PegattoCmsPublicApiKeyPermission`), matching Spec Section 6.2 verbatim:
  - `GET posts/`, `GET posts/<slug:slug>/` (flat `BlogPost` camelCase + `updatedAt`)
  - `GET landing-pages/`, `GET landing-pages/<str:industry>/<slug:slug>/` (`EducationLandingPageData` camelCase + `updatedAt` + `relatedPosts` top 3 on detail)
  - `GET product-demos/` (optional `?product=`, returns `ProductDemoItem[]`)
  - `GET categories/`, `GET tags/`
  - `GET assessment-templates/<str:product>/`
  - `GET comments/<slug:post_slug>/` (nested tree, `authorEmail: ""`, orphaned replies promoted)
  - `POST comments/` (honeypot `website_url` -> `200 {"success": true, "isSpamDropped": true}`, valid -> `201 {"success": true, "comment": ...}`)
  - `POST comments/<int:pk>/like/` (`action: "like"|"unlike"`, atomic `F()` floored at 0)
  - `POST contact/`, `POST newsletter/`, `POST assessment/`, `POST assessment/book-demo/`, `POST partners/register/`

- [ ] **Step 1: Write failing tests in `pegatto_cms/tests/test_public_api.py`**
  - Test API key enforcement (`403` without/wrong key when `DEBUG=False`, `200` with matching `X-Pegatto-CMS-Key`).
  - Test `GET posts/` returns unpaginated array of >10 published posts in exact `BlogPost` camelCase shape (and excludes `draft` posts).
  - Test `GET landing-pages/<industry>/<slug>/` returns exact `EducationLandingPageData` + `relatedPosts` scored `+3` per tag / `+1` education category (max 3), and excludes drafts.
  - Test `GET product-demos/`, `categories/`, `tags/`, `assessment-templates/<product>/`.
  - Test `GET comments/<slug>/` masks `authorEmail: ""`, omits `pending`/`spam`, and promotes orphaned replies.
  - Test `POST comments/` honeypot returns `200 {"success": true, "isSpamDropped": true}` with 0 DB rows; valid comment creates row, auto-sets `is_author` for `@pegatto.in` or post author email, masks `authorEmail: ""`, fires notification email + revalidation.
  - Test `POST comments/<id>/like/` increments and decrements without going below `0`.
  - Test `POST contact/` (direct CRM `LeadsCRUD` dispatch + optional newsletter opt-in + email; 400 on CRM 4xx / 502 on CRM down), `POST newsletter/` (new / duplicate active / reactivate unsubscribed), `POST assessment/` (band calculation + CRM dispatch + `PegattoAssessmentSubmission` with submitter snapshot + email), `POST assessment/book-demo/` (updates `PegattoAssessmentSubmission.requested_demo` + CRM + hot alert email), and `POST partners/register/` (strict `agreeToContact === true` + direct CRM partner dispatch + applicant confirmation email + internal alert).

- [ ] **Step 2: Run test to verify RED**
  - Run: `.\env\Scripts\python.exe manage.py test pegatto_cms.tests.test_public_api --keepdb`
  - Expected: FAIL (404).

- [ ] **Step 3: Implement `public_serializers.py`, `public_views.py`, and wire `public_urls.py`**

- [ ] **Step 4: Run test to verify GREEN**
  - Run: `.\env\Scripts\python.exe manage.py test pegatto_cms.tests.test_public_api --keepdb`
  - Expected: PASS (0 failures).

- [ ] **Step 5: Commit Task 6**
  - `git add pegatto_cms/public_serializers.py pegatto_cms/public_views.py pegatto_cms/public_urls.py pegatto_cms/tests/test_public_api.py`
  - `git commit -m "feat(pegatto_cms): add public read and interactive form/comment write APIs"`

---

### Task 7: Idempotent Migration Command (`import_pegatto_payload`) + Full Verification

**Files:**
- Create: `pegatto_cms/management/__init__.py`
- Create: `pegatto_cms/management/commands/__init__.py`
- Create: `pegatto_cms/management/commands/import_pegatto_payload.py`
- Create: `pegatto_cms/tests/test_import_command.py`

**Interfaces:**
- Consumes: All 13 models (Task 1), `r2_storage.upload_bytes_to_r2`, `lexical_converter.lexical_to_html`, `crypto.encrypt_secret`.
- Produces:
  - Management command `python manage.py import_pegatto_payload [--source-db-url <uri>] [--dry-run] [--skip-media-upload]` reading exact verified columns from Payload `test` DB, migrating all 111 Cloudinary assets → R2 bucket `pegatto-website` (never mutating Cloudinary or source DB), rewriting all inline blog upload nodes & product demo thumbnails to R2 URLs, copying linked submitter snapshot fields from Payload `leads` onto `PegattoAssessmentSubmission` (without creating a duplicate `PegattoLead` table), and asserting zero `res.cloudinary.com` URLs remain.

- [ ] **Step 1: Write failing tests in `pegatto_cms/tests/test_import_command.py`**
  - Mock `psycopg2.connect`, Cloudinary HTTP download, and `upload_bytes_to_r2` with realistic rows covering all 11 migrated tables + `email_settings` + Payload `leads` joined into `assessment_submissions` + Lexical inline `upload` node + `landing_pages_*` child tables + `assessment_templates_questions*`.
  - Verify first run imports every record, rewrites inline blog `<img src>` and `product_demos.thumbnail_url` to R2 URLs, and asserts 0 `res.cloudinary.com` URLs remain.
  - Verify second run is 100% idempotent (0 duplicate rows, 0 redundant R2 uploads).
  - Verify `--dry-run` performs zero DB writes and zero R2 uploads.

- [ ] **Step 2: Run test to verify RED**
  - Run: `.\env\Scripts\python.exe manage.py test pegatto_cms.tests.test_import_command --keepdb`
  - Expected: FAIL (`CommandError: Unknown command: 'import_pegatto_payload'`).

- [ ] **Step 3: Implement `import_pegatto_payload.py`**

- [ ] **Step 4: Run full `pegatto_cms` + `foyertech_cms` test suites to verify GREEN and zero regressions**
  - Run: `.\env\Scripts\python.exe manage.py test pegatto_cms foyertech_cms --keepdb`
  - Expected: PASS (0 failures across BOTH apps!).

- [ ] **Step 5: Commit Task 7**
  - `git add pegatto_cms/management/ pegatto_cms/tests/test_import_command.py`
  - `git commit -m "feat(pegatto_cms): add idempotent Cloudinary-to-R2 and Payload DB import command"`

*(After Task 7 passes whole-branch review, we will configure `PEGATTO_*` env vars in local `superadminbackend/.env`, verify `superadminbackend` is pointing to the **local Superadmin DB**, run `migrate pegatto_cms`, and execute `import_pegatto_payload` to migrate all 111 Cloudinary assets into `pegatto-website` R2 and all live `test` DB data into your local Superadmin DB!)*
