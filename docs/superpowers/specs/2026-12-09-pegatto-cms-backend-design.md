# Pegatto Website CMS Backend (`superadminbackend/pegatto_cms/`) — Phase 1 Design Spec

**Date:** 2026-12-09
**Scope:** Phase 1 of the `pegatto-website` → Superadmin migration: isolated Django app `superadminbackend/pegatto_cms/` (models, services, Admin & Public APIs, email notification engine, IndexNow + cache revalidation webhooks) and the idempotent live DB + Cloudinary-to-R2 migration command (`import_pegatto_payload`).
**Out of Scope (Later Phases):**
- **Phase 2:** Dedicated UI in `superadminfe` (`Website CMS → Pegatto Website`, including Payload-style TipTap rich-text editor and Comments Master-Detail moderation UI).
- **Phase 3A & 3B:** Wiring `pegatto-website` Next.js app to `pegatto_cms` public APIs + `/api/revalidate`, verifying live, and removing Payload CMS, Cloudinary, and Nodemailer from `pegatto-website` (without touching any static marketing pages).

---

## 1. Intent & Why

Just like `foyertech_cms/`, Pegatto's website CMS is being consolidated into Superadmin so all company websites are managed from one platform backed by Cloudflare R2 and Superadmin PostgreSQL. Unlike Foyertech (5 fixed-slug JSON models, read-only public API), `pegatto-website` runs a full multi-row publishing and interactive CMS (12 Payload collections + 1 Email Settings global + Cloudinary media/video storage + Nodemailer notifications + public blog comments, leads, newsletter, and process assessments).

Phase 1 builds the complete, self-contained `pegatto_cms` Django backend and safely migrates all live production data from Payload's live `test` PostgreSQL DB (`69.30.247.77:5432/test`) and all 111 Cloudinary assets (~165 MB: 106 images + 5 videos) into Superadmin's database and the new Cloudflare R2 bucket `pegatto-website`.

---

## 2. Goals, Non-Goals & Anti-Goals

### Goals
- Create a strictly isolated Django app `superadminbackend/pegatto_cms/` with **13 `pegatto_cms_*` tables** covering 11 Payload CMS collections (`users`/authors, `media`, `categories`, `tags`, `posts`, `landing-pages`, `product-demos`, `comments`, `newsletter-subscribers`, `assessment-templates`, `assessment-submissions`), `email-settings` singleton, and encrypted `PegattoEmailConfig` SMTP accounts — **without a duplicate `PegattoLead` table** (all website leads sync directly to Superadmin CRM `LeadsCRUD` as the single source of truth across Foyertech and Pegatto, matching `foyertech_cms/`).
- Reuse the same Cloudflare R2 account & API credentials as `foyertech_cms` (`FOYERTECH_R2_*` fallback when `PEGATTO_R2_ACCESS_KEY_ID` / `SECRET_ACCESS_KEY` / `ENDPOINT` are not explicitly overridden) targeting the dedicated **`pegatto-website`** R2 bucket (`PEGATTO_R2_BUCKET=pegatto-website`, `PEGATTO_R2_PUBLIC_URL`).
- Store blog post bodies as clean, sanitized HTML (`PegattoPost.content_html`), converting all 17 existing live Lexical AST posts losslessly during migration (preserving headings, inline text formatting, lists, quotes, tables, links, and rewriting all 6 inline `upload` image references to their new R2 URLs).
- Use manual/optional custom thumbnails for `PegattoProductDemo` (Option B — no server-side video frame extraction; all 5 live demos already have explicit custom thumbnails in `media`).
- Own all SMTP credentials (AES-256-GCM encrypted via `PEGATTO_EMAIL_ENCRYPTION_KEY`, matching `foyertech_cms/services/crypto.py`), `PegattoEmailSettings` channel toggles, all 7 operational admin alert email templates, and the applicant partner confirmation email inside `pegatto_cms` (Option A — so `pegatto-website` needs zero `nodemailer`/SMTP config once cut over).
- Expose authenticated SuperAdmin CRUD + moderation APIs at `<tenant_name>/pegatto-cms/admin/...` and API-key-protected public read + form/comment write APIs at `api/pegatto-cms/public/...`.
- Fire non-blocking Next.js cache revalidation (`https://pegatto.in/api/revalidate`) on content mutations and IndexNow pings on first publish (`draft -> published`) of posts and landing pages.
- Provide an idempotent `manage.py import_pegatto_payload` command (with `--dry-run` and `--source-db-url`) that streams all 111 Cloudinary assets to R2 `pegatto-website` and imports all live `test` DB records without modifying or deleting anything in Cloudinary or the source DB.

### Non-Goals
- Do not share models, services, or tables with `foyertech_cms/` (no `cms_core` abstraction).
- Do not modify any existing app (`CRMSuperAdmin`, `CRMUserAdmin`, `foyertech_cms`, etc.), global Django `STORAGES`, or global Django `EMAIL_*` settings. Only `CRM/settings.py` (`INSTALLED_APPS`) and `CRM/urls.py` (2 URL mounts) may be edited outside `pegatto_cms/`.
- Do not modify `pegatto-website` static marketing pages or `superadminfe` in Phase 1.

### Anti-Goals
- **Never delete or mutate source Cloudinary assets or Payload `test` DB rows** during migration (keeps rollback 100% safe).
- **Never expose private fields on public endpoints** (`commenter_email` must always be stripped/masked as `""` on public comment endpoints; `password_encrypted` must never be serialized; `draft` posts/landing pages and `pending`/`spam` comments must never leak on public read endpoints).
- **Never fail a CMS save or form submission** because an email send, CRM sync, IndexNow ping, or Next.js revalidation webhook timed out or errored — log and return structured status metadata instead.

---

## 3. Architectural Approaches Considered

| Decision Area | Chosen Approach | Alternative Rejected | Why Chosen Wins |
|---|---|---|---|
| **App Isolation** | Dedicated `superadminbackend/pegatto_cms/` app with `pegatto_cms_*` tables | Shared `cms_core` app | Matches Foyertech architecture; zero coupling between websites with very different data models. |
| **Blog Body Format** | Clean sanitized HTML (`content_html`) + TipTap editor in Phase 2 | Raw Lexical JSON AST | Losslessly covers all 12 Lexical node types used in live posts, eliminates Lexical lock-in, works directly with `pegatto-website`'s HTML blog rendering and FAQ JSON-LD extractor. |
| **Demo Video Thumbnails** | Manual/optional `custom_thumbnail` FK -> `PegattoMedia` (Option B) | Cloudinary `so_0` / server `ffmpeg` | All 5 live demos already have custom thumbnails; zero server binary dependencies. |
| **Email & Notifications** | Django-owned encrypted `PegattoEmailConfig` + `PegattoEmailSettings` + HTML templates (Option A) | Keep `nodemailer` in Next.js | Matches `foyertech_cms`, centralizes SMTP credentials & alerts in Superadmin, makes `pegatto-website` stateless. |
| **CRM Lead Sync & Single Source of Truth** | Direct HTTP POST to `PEGATTO_CRM_API_URL` (`LeadsCRUD`) with **no duplicate `PegattoLead` table**; `PegattoAssessmentSubmission` stores flat submitter snapshot + `crm_lead_id` | Maintain duplicate `pegatto_cms_lead` table inside Superadmin | Matches `foyertech_cms`; keeps one single Leads module in Superadmin CRM across all company websites while preserving full quiz diagnostic history and strict app isolation. |

---

## 4. Data Model (`pegatto_cms/models.py` — 13 Tables)

All tables use explicit `db_table = "pegatto_cms_<name>"` and `created_at` / `updated_at` timestamps. Where migrated from Payload, models include `legacy_payload_id = models.IntegerField(unique=True, null=True, blank=True)` so `import_pegatto_payload` is 100% idempotent on re-runs.

1. **`PegattoCategory` (`pegatto_cms_category`)**
   - `name` (CharField 120, unique), `slug` (SlugField 140, unique, auto-formatted from `name`), `description` (TextField, blank), `legacy_payload_id`.
2. **`PegattoTag` (`pegatto_cms_tag`)**
   - `name` (CharField 100, unique; normalized on save: strip `#`/whitespace, lowercase, prepend `#`, e.g. `#schoolerp`), `slug` (SlugField 120, unique, auto-formatted from `name` without `#`), `legacy_payload_id`.
3. **`PegattoMedia` (`pegatto_cms_media`)**
   - `alt` (CharField 255), `caption` (CharField 500, blank), `notes` (TextField, blank), `category` (FK `PegattoCategory`, SET_NULL, null/blank).
   - `filename` (CharField 255), `r2_key` (CharField 512, unique), `url` (URLField 1000), `mime_type` (CharField 120), `resource_type` (CharField 16, choices `image|video`, default `image`), `filesize` (BigIntegerField), `width` (IntegerField, null/blank), `height` (IntegerField, null/blank).
   - `legacy_cloudinary_url` (TextField, blank), `legacy_payload_id`, `created_by` / `updated_by` (FK `AUTH_USER_MODEL`, SET_NULL, null/blank).
4. **`PegattoAuthor` (`pegatto_cms_author`)** *(replaces Payload `users` author metadata)*
   - `name` (CharField 150), `email` (EmailField, unique), `role` (CharField 32, choices `super_admin|admin|content_manager|author|reviewer`, default `author`), `job_title` (CharField 150, blank), `avatar` (FK `PegattoMedia`, SET_NULL, null/blank), `bio` (TextField, blank), `linkedin` (CharField 500, blank), `legacy_payload_id`.
5. **`PegattoPost` (`pegatto_cms_post`)**
   - Core: `title` (CharField 255), `subtitle` (CharField 300, blank), `slug` (SlugField 255, unique), `featured_image` (FK `PegattoMedia`, SET_NULL, null/blank), `excerpt` (TextField, blank), `category` (FK `PegattoCategory`, SET_NULL, null/blank), `tags` (ManyToMany `PegattoTag`, blank), `author` (FK `PegattoAuthor`, SET_NULL, null/blank), `read_time` (CharField 60, default `'5 min read'`), `content_html` (TextField, blank).
   - *Draft vs Publish validation:* Nullable/blank DB fields allow saving incomplete `draft` posts freely (only `title` and `slug` required); serializer validation strictly requires `title`, `slug`, `excerpt`, `content_html`, `featured_image`, `category`, and `author` whenever `status == 'published'`, and auto-populates `published_at = timezone.now()` on `draft -> published` if `published_at` is blank. `scheduled_at` is stored as informational metadata.
   - *Admin read hydration:* Admin `GET` responses return integer FK IDs plus read-only `resolved_media` (`{str(id): PegattoMediaRef}`), `category_summary`, `author_summary`, and `tag_summaries`.
   - CTA JSON: `cta` (JSONField default dict: `{badge, title, description, label, href, variant}` where `variant` in `primary|secondary|accent`).
   - Publishing: `status` (CharField 16, choices `draft|published`, default `draft`, db_index), `published_at` (DateTimeField, null/blank), `scheduled_at` (DateTimeField, null/blank), `featured` (BooleanField default False), `must_read` (BooleanField default False), `trending` (BooleanField default False), `views` (PositiveIntegerField default 0).
   - SEO: `primary_keyword` (CharField 60, blank), `secondary_keywords` (CharField 120, blank), `canonical_url` (CharField 500, blank), `meta_title` (CharField 255, blank), `meta_description` (TextField, blank), `meta_image` (FK `PegattoMedia`, SET_NULL, null/blank).
   - Audit: `legacy_payload_id`, `created_by` / `updated_by`.
6. **`PegattoLandingPage` (`pegatto_cms_landing_page`)**
   - Identity: `title` (CharField 60), `slug` (SlugField 200, unique), `industry` (CharField 32, choices `pegatto-education|pegatto-it|pegatto-people|pegatto-retail|pegatto-real-estate`, default `pegatto-education`, db_index), `tags` (ManyToMany `PegattoTag`, blank), `status` (CharField 16, choices `draft|published`, default `draft`, db_index).
   - Tab 1 (Hero): `hero_h1` (CharField 140), `hero_tagline` (CharField 100, default `'Connect. Automate. Grow.'`), `hero_description` (TextField, max 600), `hero_image` (FK `PegattoMedia`, SET_NULL, null/blank), `primary_cta_text` (CharField 50, default `'Book a demo'`), `primary_cta_href` (CharField 255, default `'/contact?intent=demo'`), `secondary_cta_text` (CharField 50, default `'Talk to our team'`), `secondary_cta_href` (CharField 255, default `'/contact?intent=consult'`).
   - Tab 2 (Problem): `problem_h2` (CharField 140), `problem_paragraphs` (JSONField default list — 1–3 items of `{"text": str <= 800}`), `problem_pull_out` (TextField, blank, max 350).
   - Tab 3 (What Is Inside): `inside_h2` (CharField 140), `inside_intro` (TextField, max 600, default `'Everything below writes to that record. Nothing is entered twice.'`), `inside_image` (FK `PegattoMedia`, SET_NULL, null/blank), `modules` (JSONField default list — 4–8 items of `{"name": str <= 80, "description": str <= 500}`).
   - Tab 4 (Roles): `roles_h2` (CharField 120), `roles_image` (FK `PegattoMedia`, SET_NULL, null/blank), `roles` (JSONField default list — 3–6 items of `{"role": str <= 60, "description": str <= 400}`).
   - Tab 5 (FAQ): `faq_h2` (CharField 100, default `'Frequently Asked Questions'`), `faq_items` (JSONField default list — 3–8 items of `{"question": str <= 150, "answer": str <= 800}`).
   - Tab 6 (Final CTA): `cta_h2` (CharField 140), `cta_description` (TextField, max 400), `cta_button_text` (CharField 50, default `'Book a demo'`), `cta_button_href` (CharField 255, default `'/contact?intent=demo'`), `cta_reassurance` (CharField 250, default `'No obligation. We will show you only the areas relevant to your school.'`).
   - Tab 7 (SEO): `primary_keyword` (CharField 100, blank), `secondary_keywords` (CharField 300, blank), `canonical_url` (CharField 500, blank), `meta_title` (CharField 255, blank), `meta_description` (TextField, blank), `meta_image` (FK `PegattoMedia`, SET_NULL, null/blank).
   - Audit: `legacy_payload_id`, `created_by` / `updated_by`.
   - *Draft vs Publish validation:* All tab text/textarea fields (`hero_h1`, `hero_description`, `problem_h2`, `inside_h2`, `roles_h2`, `cta_h2`, `cta_description`, etc.) use `blank=True` at DB level so incomplete `draft` landing pages save freely with only `title`, `slug`, and `industry` required. Serializer validation enforces required copy fields, max lengths, and array row bounds (`problem_paragraphs` 1–3, `modules` 4–8, `roles` 3–6, `faq_items` 3–8) whenever `status == 'published'`. Images (`hero_image`, `inside_image`, `roles_image`, `meta_image`) remain optional on publish. Admin `GET` responses include read-only `resolved_media` and `tag_summaries`.
7. **`PegattoProductDemo` (`pegatto_cms_product_demo`)**
   - `title` (CharField 200), `slug` (SlugField 200, unique), `product` (CharField 32, choices `education|it|retail|real-estate|people|qintra`, default `education`, db_index), `video` (FK `PegattoMedia`, SET_NULL, null/blank; required via serializer), `custom_thumbnail` (FK `PegattoMedia`, SET_NULL, null/blank), `thumbnail_url` (CharField 1000, blank — auto-populated from `custom_thumbnail.url` on save when `custom_thumbnail` is set, else cleared), `legacy_payload_id`, `created_by` / `updated_by`.
8. **`PegattoComment` (`pegatto_cms_comment`)**
   - `post` (FK `PegattoPost`, CASCADE, db_index), `parent` (FK `self`, CASCADE, null/blank), `commenter_name` (CharField 100), `commenter_email` (EmailField 254), `content` (TextField), `status` (CharField 16, choices `published|pending|spam`, default `published`, db_index), `is_author` (BooleanField default False), `likes_count` (PositiveIntegerField default 0), `legacy_payload_id`.
9. **`PegattoNewsletterSubscriber` (`pegatto_cms_newsletter_subscriber`)**
   - `email` (EmailField, unique, db_index), `name` (CharField 200, blank), `status` (CharField 16, choices `active|unsubscribed`, default `active`), `source` (CharField 32, choices `blog_cta|contact_form|product_enquiry|footer|other`, default `blog_cta`), `unsubscribed_at` (DateTimeField, null/blank), `legacy_payload_id`.
10. **`PegattoAssessmentTemplate` (`pegatto_cms_assessment_template`)**
    - `product` (CharField 32, unique, choices `education|it|retail|real-estate|people`), `intro_heading` (CharField 100), `intro_lead` (CharField 250), `questions` (JSONField default list — 1–10 items of `{"id": str, "question": str <= 150, "options": [{"text": str <= 120, "score": 0|1|2}] (2–4 items), "gap": str <= 400}`), `legacy_payload_id`, `created_by` / `updated_by`.
11. **`PegattoAssessmentSubmission` (`pegatto_cms_assessment_submission`)**
    - Submitter snapshot (links to single CRM Lead without a duplicate `PegattoLead` table): `submitter_name` (CharField 200), `submitter_email` (EmailField, db_index), `submitter_company` (CharField 255), `submitter_phone` (CharField 50, blank), `country_code` (CharField 16, blank), `page_url` (CharField 500, blank), `requested_demo` (BooleanField default False), `demo_requested_at` (DateTimeField, null/blank).
    - Diagnostic data: `product` (CharField 32, choices `education|it|retail|real-estate|people`), `score` (IntegerField), `max_score` (IntegerField default 10), `band` (CharField 32, choices `WELL CONNECTED|PARTLY CONNECTED|MOSTLY MANUAL`), `answers` (JSONField default list of `{questionId, questionText, selectedOptionText, score}`), `gap_findings` (JSONField default list of `str | {questionText?, question?, diagnosis?}`), `strengths` (JSONField default list of `str | {question?, diagnosis?}`).
    - CRM sync linkage: `crm_sync_status` (CharField 16, choices `pending|synced|failed`, default `pending`), `crm_lead_id` (CharField 120, blank), `crm_error` (TextField, blank), `legacy_payload_id`. Supports admin `search` across `submitter_name`, `submitter_email`, `submitter_company`.
12. **`PegattoEmailConfig` (`pegatto_cms_email_config`)**
    - Mirrors `FoyertechEmailConfig`: `name` (CharField 120, unique), `purpose` (CharField 32, choices `default|notifications|newsletters|partners|other`, default `default`), `is_active` (BooleanField default True), `is_default` (BooleanField default False; atomic single-default enforcement), `host` (CharField 255), `port` (PositiveIntegerField default 587), `secure` (BooleanField default False), `user` (CharField 255, blank), `password_encrypted` (TextField, blank), `from_name` (CharField 150, blank), `from_email` (EmailField), `reply_to` (EmailField, blank), `created_by` / `updated_by`.
13. **`PegattoEmailSettings` (`pegatto_cms_email_settings`)** *(singleton `pk=1`)*
    - `enabled` (BooleanField default True), `recipient_emails` (JSONField default `["admin@pegatto.in"]`, validated non-empty list of valid emails), `notify_contact` (BooleanField default True), `notify_product_enquiry` (BooleanField default True), `notify_assessment_submission` (BooleanField default True), `notify_assessment_demo` (BooleanField default True), `notify_newsletter` (BooleanField default False), `notify_comments` (BooleanField default True), `updated_by`.

---

## 5. Services (`pegatto_cms/services/`)

1. **`r2_storage.py`**:
   - Reads `PEGATTO_R2_BUCKET` (default `""` for local dev fallback under `media/pegatto/`), `PEGATTO_R2_PUBLIC_URL`, `PEGATTO_R2_PREFIX` (default `media`).
   - Credentials fall back cleanly to `FOYERTECH_R2_ACCESS_KEY_ID`, `FOYERTECH_R2_SECRET_ACCESS_KEY`, `FOYERTECH_R2_ENDPOINT` when `PEGATTO_R2_*` overrides are blank (sharing the same R2 API keys across both buckets!).
   - Enforces size limits: `80 MB` for videos (`video/*` or `.mp4/.webm/.mov/.mkv/.avi/.m4v`), `2 MB` for images (`image/*`). Extracts image `width`/`height` via Pillow when available.
   - Provides `upload_media_file`, `upload_bytes_to_r2` (used by migration command), and `delete_media_file`.
2. **`crypto.py`**:
   - Uses `scrypt` key derivation + **AES-256-GCM** (`enc:v1:<iv>:<tag>:<ct>`), matching `foyertech_cms/services/crypto.py` 1:1. Accepts any arbitrary-length `PEGATTO_EMAIL_ENCRYPTION_KEY` (recommended 64-char `secrets.token_urlsafe(48)`), falling back to `settings.SECRET_KEY`.
3. **`email_service.py`**:
   - Resolves active default `PegattoEmailConfig` (or falls back gracefully without crashing if none configured) and `PegattoEmailSettings` singleton.
   - Implements `send_notification_email(event_type, data)` gating on `settings.enabled` + channel toggle (`partner_registration` shares `notify_contact`) + `recipient_emails`, rendering all 7 HTML operational alert templates (`contact`, `product_enquiry`, `assessment`, `assessment_demo`, `newsletter`, `comment`, `partner_registration`) with Pegatto branding and Superadmin CTA links built from `PEGATTO_SUPERADMIN_UI_URL` (`/leads` for main Superadmin CRM leads on contact/product_enquiry/partner alerts, `/website-cms/pegatto/assessments`, `/website-cms/pegatto/newsletter`, `/website-cms/pegatto/comments`; falling back to `PEGATTO_SITE_URL` if unset).
   - Implements `send_partner_confirmation_email(data)` (always attempts send to applicant's email regardless of `EmailSettings` notification toggles).
   - Implements `verify_and_send_test_email(config, to_email)` for the Superadmin SMTP test button.
   - Uses per-call `smtplib.SMTP` / `smtplib.SMTP_SSL` with 10s timeout — never touches Django's global `EMAIL_*` settings.
4. **`lexical_converter.py`**:
   - Converts Payload Lexical JSON AST (`root`, `paragraph`, `heading`, `text` with bitmasks `1/2/8/16/64`, `linebreak`, `list`/`listitem`, `quote`, `link`, `table`/`tablerow`/`tablecell`, `upload`) into clean, sanitized HTML.
   - Resolves `upload` nodes via `media_id -> PegattoMedia` lookup so every inline blog image points to its migrated R2 URL (and preserves `alt` + responsive styling class).
   - Provides `sanitize_html(raw_html)` using Python stdlib `html.parser` allowlist (stripping `<script>`, `<iframe>`, `on*` event attributes, and `javascript:` URLs while preserving all TipTap / blog tags: `p, br, h1..h6, strong, b, em, i, u, s, code, pre, blockquote, ul, ol, li, a, img, table, thead, tbody, tr, th, td, hr, div, span` and safe attributes `href, target, rel, src, alt, class, colspan, rowspan`).
5. **`media_refs.py`**:
   - `find_referencing_documents(media)` checks `PegattoAuthor.avatar`, `PegattoPost.{featured_image, meta_image}`, inline `<img src="...r2_key...">` inside `PegattoPost.content_html`, `PegattoLandingPage.{hero_image, inside_image, roles_image, meta_image}`, and `PegattoProductDemo.{video, custom_thumbnail}` — returns referencing objects + their cache tags to block accidental deletes (unless `?force=true`).
6. **`revalidation.py`**:
   - POSTs `{"tags": [...]}` with `X-Revalidate-Secret: PEGATTO_REVALIDATE_SECRET` to `PEGATTO_REVALIDATE_URL` (`https://pegatto.in/api/revalidate`, 5s timeout, non-raising).
   - Canonical cache tags: `pegatto:posts`, `pegatto:post:<slug>`, `pegatto:landing-pages:<industry>`, `pegatto:landing-page:<industry>:<slug>`, `pegatto:product-demos`, `pegatto:comments:<postSlug>`, `pegatto:assessment:<product>`, `pegatto:categories`, `pegatto:tags`.
7. **`indexnow.py`**:
   - Non-blocking `GET https://api.indexnow.org/indexnow?url=...&key=...` (3s timeout) when `PEGATTO_INDEXNOW_API_KEY` is set and a `PegattoPost` or `PegattoLandingPage` transitions from non-published to `published`. URL rule: `/blog/<slug>`, `/products/pegatto-people/<slug>`, or `/industries/<industry>/<slug>`.
8. **`crm_sync.py`**:
   - Ports `buildFoyertechCrmPayload` + `sendLeadToSuperAdmin` (POST to `PEGATTO_CRM_API_URL`, default `https://backend.crmfarm.in/crmfarmsa/superadmin/LeadsCRUD/`, 15s timeout), extracts `crm_lead_id`, and returns `{success, crm_lead_id, error, status_code}`.

---

## 6. API Surface

### 6.1 Admin API (`<tenant_name>/pegatto-cms/admin/...` — JWT + `PegattoCmsAdminPermission`)
- **Media:** `GET/POST media/`, `GET/PATCH/DELETE media/<id>/` (409 conflict with `referenced_by` unless `?force=true`; paginated, searchable by `search`, filterable by `resource_type` and `category`).
- **Authors:** `GET/POST authors/`, `GET/PATCH/DELETE authors/<id>/`.
- **Categories:** `GET/POST categories/`, `GET/PATCH/DELETE categories/<id>/`.
- **Tags:** `GET/POST tags/`, `GET/PATCH/DELETE tags/<id>/` (supports `?search=` for inline combobox + quick create).
- **Posts:** `GET/POST posts/`, `GET/PATCH/DELETE posts/<id>/` (filterable by `status`, `category`, `search`, `featured`; triggers revalidation + IndexNow on publish; returns `revalidation` metadata).
- **Landing Pages:** `GET/POST landing-pages/`, `GET/PATCH/DELETE landing-pages/<id>/` (filterable by `industry`, `status`, `search`; triggers revalidation + IndexNow on publish).
- **Product Demos:** `GET/POST product-demos/`, `GET/PATCH/DELETE product-demos/<id>/` (auto-syncs `thumbnail_url` from `custom_thumbnail`; triggers revalidation).
- **Comments Moderation:**
  - `GET comments/overview/` (posts with `total_comments`, `pending_comments`, `published_comments`, `spam_comments`, `latest_comment_at`, sorted by `pending_comments DESC, total_comments DESC`).
  - `GET comments/thread/<post_id>/` (full nested tree including real `commenter_email` & all statuses).
  - `POST comments/reply/` (`{post_id, parent_id, content}` — creates published `is_author=True` reply using logged-in admin's name/email, triggers `pegatto:comments:<slug>` revalidation).
  - `PATCH comments/<id>/status/` (`{status: published|pending|spam}`, triggers revalidation).
  - `DELETE comments/<id>/` (cascade deletes replies, triggers revalidation).
- **Newsletter Subscribers:** `GET/POST newsletter-subscribers/`, `GET/PATCH/DELETE newsletter-subscribers/<id>/` (filterable by `status`, `source`, `search`).
- **Assessment Templates:** `GET/POST assessment-templates/`, `GET/PATCH/DELETE assessment-templates/<id>/` (triggers `pegatto:assessment:<product>` revalidation).
- **Assessment Submissions:** `GET assessment-submissions/`, `GET/DELETE assessment-submissions/<id>/` (filterable by `product`, `band`, `requested_demo`, `crm_sync_status`, `search`). *(All website leads themselves live in Superadmin's single CRM Leads module — no duplicate `admin/leads/` endpoint.)*
- **Email & SMTP:**
  - `GET/POST email-configs/`, `GET/PATCH/DELETE email-configs/<id>/`, `POST email-configs/<id>/test/`.
  - `GET/PATCH email-settings/` (singleton notification toggles + recipient emails).

### 6.2 Public API (`api/pegatto-cms/public/...` — `X-Pegatto-CMS-Key` matching `PEGATTO_CMS_API_KEY`, fail-closed when `DEBUG=False`)

All public `GET` list endpoints explicitly set `pagination_class = None` (matching `foyertech_cms`) so `pegatto-website` receives full arrays without a 10-item DRF page cap.

- **Read Endpoints (`GET`):**
  - `GET posts/` — returns all `status='published'` posts sorted `-published_at, -id` in the exact flat **`BlogPost`** camelCase contract consumed by `pegatto-website` (`id: str`, `slug`, `title`, `subtitle`, `excerpt`, `content` [HTML], `category: str`, `tags: str[]`, `author: str`, `authorAvatar`, `authorRole`, `authorBio`, `authorLinkedin`, `date`, `dateIso`, `readTime`, `imageSrc`, `imageAlt`, `featured`, `mustRead`, `trending`, `views`, `cta`, `seo`, plus `updatedAt` ISO string for `sitemap.ts`).
  - `GET posts/<slug>/` — single published `BlogPost` object (or 404).
  - `GET landing-pages/` — optional `?industry=<slug>` filter; returns all published landing pages in the exact **`EducationLandingPageData`** camelCase contract (`slug`, `industry`, `canonicalUrl`, `primaryKeyword`, `secondaryKeywords`, `titleTag`, `metaDescription`, `tags: str[]`, `hero`, `problem`, `whatIsInside`, `builtForEveryUser`, `faq`, `finalCta`, plus `updatedAt` ISO string for `sitemap.ts`).
  - `GET landing-pages/<industry>/<slug>/` — single published `EducationLandingPageData` object with `relatedPosts: BlogPost[]` (top 3 using exact tag `+3` / education `+1` scoring rule, identical `BlogPost` shape as `GET posts/`).
  - `GET product-demos/` — optional `?product=<key>` filter; returns `ProductDemoItem[]` (`{id: str, title, slug, product, videoUrl, thumbnailUrl}`) ordered `-created_at`.
  - `GET categories/` — returns `[{id, name, slug, description}]` ordered `name ASC`.
  - `GET tags/` — returns `[{id, name, slug}]` ordered `name ASC`.
  - `GET assessment-templates/<product>/` — returns exact `{id, introHeading, introLead, questions}` contract (or 404).
  - `GET comments/<post_slug>/` — published comments assembled into nested tree (`BlogCommentItem[]` with nested `replies: BlogCommentReply[]`), `authorEmail: ""` always masked, orphaned replies promoted to top-level.
- **Write Endpoints (`POST`):**
  - `POST comments/` — if honeypot `website_url` is non-empty, silently drops without writing to DB and returns **`200 {"success": true, "isSpamDropped": true}`** (matching `BlogComments.tsx`). Otherwise validates (HTML strip, name 2..100, email valid, content 3..3000), sets `is_author=True` if email matches post author or ends with `@pegatto.in`, triggers `comment` notification email + `pegatto:comments:<slug>` revalidation, and returns **`201 {"success": true, "comment": <BlogCommentItem|BlogCommentReply>}`** with `authorEmail: ""`.
  - `POST comments/<id>/like/` (`{action: "like"|"unlike"}`, atomic `F('likes_count')` update floored at `0`, returns `{success: true, likesCount}`).
  - `POST contact/` (dispatches directly to Superadmin CRM `LeadsCRUD`, upserts `PegattoNewsletterSubscriber` if `subscribeToNewsletter` is true, fires `contact`/`product_enquiry` notification email; returns `200 {success: true, leadId, lead: {LeadId}, message}` on CRM sync, or `400` on CRM 4xx validation / `502` on CRM outage — zero duplicate `PegattoLead` table).
  - `POST newsletter/` (validates email, upserts/reactivates `PegattoNewsletterSubscriber`, fires `newsletter` email for new/reactivated, returns exact `/api/newsletter` response shape).
  - `POST assessment/` (computes `band` if omitted, dispatches lead + assessment summary to Superadmin CRM `LeadsCRUD`, creates `PegattoAssessmentSubmission` storing submitter snapshot + diagnostics + `crm_lead_id`/`crm_sync_status`/`crm_error`, fires `assessment` email, returns `{success, leadId, submissionId, crmLeadId}` / warning).
  - `POST assessment/book-demo/` (marks matching `PegattoAssessmentSubmission` by `submissionId` or latest `email`+`product` with `requested_demo=True`, `demo_requested_at=now`, sends CRM demo follow-up, fires `assessment_demo` hot alert email, returns `{success: true, message}`).
  - `POST partners/register/` (requires `agreeToContact === true`, dispatches directly to Superadmin CRM `LeadsCRUD` with `Partner_Or_Customer_Leads="Partner"`, fires applicant `send_partner_confirmation_email` + internal `partner_registration` email, returns `{success: true, leadId}`).

---

## 7. Live Data & Cloudinary→R2 Migration Command (`import_pegatto_payload`)

Management command: `python manage.py import_pegatto_payload [--source-db-url <uri>] [--dry-run] [--skip-media-upload]`

1. Connects read-only to Payload's live `test` PostgreSQL DB (`--source-db-url` CLI flag, falling back to `PEGATTO_SOURCE_DB_URL` env var). Imports canonical live tables (`posts`, `landing_pages`, etc.); historical Payload version tables (`_posts_v`, `_landing_pages_v`) are intentionally not migrated.
2. **Categories & Tags:** Upserts all 5 categories and 54 tags keyed by `legacy_payload_id` / `slug`.
3. **Media (Cloudinary → R2 `pegatto-website`):**
   - For each of the 111 `media` rows (`106` images + `5` videos, ~165 MB):
     - If already migrated (`PegattoMedia` exists with `legacy_payload_id`), skips re-download/re-upload (100% idempotent!).
     - Downloads binary stream from `cloudinary_url` (or `url`), verifies non-empty bytes, uploads to R2 bucket `pegatto-website` under `media/<stable-key>` with proper `ContentType`, saves `PegattoMedia` with new R2 `url`, `r2_key`, `filesize`, `width`, `height`, `resource_type`, and `legacy_cloudinary_url`.
     - **Never deletes** anything from Cloudinary.
4. **Authors (`users`):** Upserts all 2 Payload users into `PegattoAuthor` linked to migrated avatar `PegattoMedia`.
5. **Posts (17 rows):** Reconstructs `tags` from `posts_rels`, converts Lexical JSON `content` → clean HTML via `lexical_converter.py` (rewriting all 6 inline `upload` media references to their new R2 URLs!), upserts `PegattoPost`.
6. **Landing Pages (19 rows):** Reconstructs ordered child arrays from `landing_pages_problem_paragraphs`, `landing_pages_modules`, `landing_pages_roles`, `landing_pages_faq_items`, and `landing_pages_rels` (`tags`), links migrated `hero_image` / `inside_image` / `roles_image` / `meta_image`, upserts `PegattoLandingPage`.
7. **Product Demos (5 rows):** Links migrated `video` and `custom_thumbnail` (`PegattoMedia`), sets `thumbnail_url` to the migrated `custom_thumbnail.url` on R2 (zero Cloudinary URLs!).
8. **Assessment Templates (5 rows):** Reconstructs ordered `questions` and nested `options` from `assessment_templates_questions` + `assessment_templates_questions_options`.
9. **Interactive Records:** Imports `newsletter_subscribers` (1), `assessment_submissions` (3 — joining Payload's `leads` table by `lead_ref_id` to copy `submitter_name`, `submitter_email`, `submitter_company`, `submitter_phone`, `country_code`, `page_url`, `requested_demo`, `demo_requested_at`, `crm_lead_id` onto `PegattoAssessmentSubmission`), and `comments` (0) preserving FKs and timestamps. *(Payload's `leads` table is NOT duplicated into `pegatto_cms` since Superadmin CRM `LeadsCRUD` is the single source of truth.)*
10. **Email Settings & Default SMTP:** Imports `email_settings` + `email_settings_recipient_emails`, and optionally seeds a default `PegattoEmailConfig` from `PEGATTO_INITIAL_SMTP_*` env vars if configured and none exists yet.
11. **Post-Import Verification Summary:** Prints exact row counts imported/skipped AND asserts **0 remaining `res.cloudinary.com` URLs** across `PegattoMedia`, `PegattoPost.content_html`, and `PegattoProductDemo.thumbnail_url`.

---

## 8. Environment Variables (`superadminbackend/.env`)

| Variable | Purpose | Default / Fallback |
|---|---|---|
| `PEGATTO_R2_BUCKET` | Target R2 bucket name (`pegatto-website`) | `""` (local fallback in dev) |
| `PEGATTO_R2_PUBLIC_URL` | Public R2 base URL for `pegatto-website` | Required when bucket set |
| `PEGATTO_R2_PREFIX` | Key prefix inside bucket | `media` |
| `PEGATTO_R2_ACCESS_KEY_ID` | Optional R2 key override | Falls back to `FOYERTECH_R2_ACCESS_KEY_ID` |
| `PEGATTO_R2_SECRET_ACCESS_KEY` | Optional R2 secret override | Falls back to `FOYERTECH_R2_SECRET_ACCESS_KEY` |
| `PEGATTO_R2_ENDPOINT` | Optional R2 endpoint override | Falls back to `FOYERTECH_R2_ENDPOINT` |
| `PEGATTO_EMAIL_ENCRYPTION_KEY` | Random 64-char secret key (`scrypt` + AES-256-GCM) for `PegattoEmailConfig` | Falls back to `SECRET_KEY` |
| `PEGATTO_CMS_API_KEY` | Public API key (`X-Pegatto-CMS-Key`) | Required when `DEBUG=False` |
| `PEGATTO_REVALIDATE_URL` | Next.js webhook (`https://pegatto.in/api/revalidate`) | `""` (skips if blank) |
| `PEGATTO_REVALIDATE_SECRET` | Webhook shared secret (`X-Revalidate-Secret`) | `""` |
| `PEGATTO_INDEXNOW_API_KEY` | Optional IndexNow key on first publish | `""` (skips if blank) |
| `PEGATTO_CRM_API_URL` | Superadmin CRM LeadsCRUD URL | `https://backend.crmfarm.in/crmfarmsa/superadmin/LeadsCRUD/` |
| `PEGATTO_SITE_URL` | Public Pegatto base URL for email CTA/IndexNow links | `https://pegatto.in` |
| `PEGATTO_SUPERADMIN_UI_URL` | Superadmin frontend base URL for admin email alert links (`/website-cms/pegatto/...`) | Falls back to `PEGATTO_SITE_URL` |
| `PEGATTO_SOURCE_DB_URL` | Optional fallback Postgres URI for `import_pegatto_payload` when `--source-db-url` omitted | `""` |
| `PEGATTO_INITIAL_SMTP_{HOST,PORT,SECURE,USER,PASS,FROM_NAME,FROM_EMAIL,REPLY_TO}` | Optional initial SMTP seed env vars read once by `import_pegatto_payload` if no `PegattoEmailConfig` exists | Skipped if `HOST` blank |

---

## 9. What's Left to the Builder
- Exact Django serializer class hierarchy, pagination defaults (`FlexiblePageNumberPagination` matching `foyertech_cms`), and DRF viewset/APIView decomposition.
- Generating `pegatto_cms/migrations/0001_initial.py` cleanly via Django `MigrationAutodetector` (`trim_to_apps={"pegatto_cms"}`) and `git add -f` (since `.gitignore` ignores `*/migrations/*.py`), identical to `foyertech_cms`.
- Exact unit test suite layout (`test_models_and_services.py`, `test_admin_api.py`, `test_public_api.py`, `test_import_command.py`) running via `manage.py test pegatto_cms --keepdb`.
