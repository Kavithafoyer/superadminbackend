"""Database models for the isolated Pegatto CMS backend (13 tables)."""

from django.conf import settings
from django.db import models, transaction

from pegatto_cms.constants import (
    ASSESSMENT_BAND_CHOICES,
    ASSESSMENT_PRODUCT_CHOICES,
    AUTHOR_ROLE_CHOICES,
    COMMENT_STATUS_CHOICES,
    CRM_SYNC_STATUS_CHOICES,
    EMAIL_PURPOSE_CHOICES,
    LANDING_INDUSTRY_CHOICES,
    MEDIA_RESOURCE_TYPE_CHOICES,
    NEWSLETTER_SOURCE_CHOICES,
    NEWSLETTER_STATUS_CHOICES,
    PAGE_SLUG_CHOICES,
    PRODUCT_DEMO_CHOICES,
    PRODUCT_PAGE_SLUG_CHOICES,
    PUBLISH_STATUS_CHOICES,
    format_slug,
    normalize_tag_name,
)


def _default_recipient_emails():
    return ["admin@pegatto.in"]


class _TimestampMixin(models.Model):
    """Abstract base providing BigAutoField PK and audit timestamps."""

    id = models.BigAutoField(primary_key=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class _AuditUsersMixin(_TimestampMixin):
    """Abstract base adding created_by and updated_by audit FKs."""

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="%(app_label)s_%(class)s_created",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="%(app_label)s_%(class)s_updated",
    )

    class Meta:
        abstract = True


class PegattoCategory(_TimestampMixin):
    """Blog / media category."""

    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    description = models.TextField(blank=True, default="")
    legacy_payload_id = models.IntegerField(unique=True, null=True, blank=True)

    class Meta:
        db_table = "pegatto_cms_category"
        verbose_name = "Pegatto Category"
        verbose_name_plural = "Pegatto Categories"

    def save(self, *args, **kwargs):
        if not self.slug and self.name:
            self.slug = format_slug(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class PegattoTag(_TimestampMixin):
    """Normalized hashtag used across posts and landing pages."""

    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True, blank=True)
    legacy_payload_id = models.IntegerField(unique=True, null=True, blank=True)

    class Meta:
        db_table = "pegatto_cms_tag"
        verbose_name = "Pegatto Tag"
        verbose_name_plural = "Pegatto Tags"

    def save(self, *args, **kwargs):
        self.name = normalize_tag_name(self.name)
        if not self.slug and self.name:
            self.slug = format_slug(self.name.lstrip("#"))
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class PegattoMedia(_AuditUsersMixin):
    """Metadata for images and videos stored in Cloudflare R2 or local dev storage."""

    alt = models.CharField(max_length=255)
    caption = models.CharField(max_length=500, blank=True, default="")
    notes = models.TextField(blank=True, default="")
    category = models.ForeignKey(
        PegattoCategory,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="media_items",
    )
    filename = models.CharField(max_length=255)
    r2_key = models.CharField(max_length=512, unique=True)
    url = models.URLField(max_length=1000)
    mime_type = models.CharField(max_length=120)
    resource_type = models.CharField(
        max_length=16,
        choices=MEDIA_RESOURCE_TYPE_CHOICES,
        default="image",
    )
    filesize = models.BigIntegerField(default=0)
    width = models.IntegerField(null=True, blank=True)
    height = models.IntegerField(null=True, blank=True)
    legacy_cloudinary_url = models.TextField(blank=True, default="")
    legacy_payload_id = models.IntegerField(unique=True, null=True, blank=True)

    class Meta:
        db_table = "pegatto_cms_media"
        verbose_name = "Pegatto Media"
        verbose_name_plural = "Pegatto Media"

    def __str__(self):
        return f"{self.filename} ({self.id})"


class PegattoAuthor(_TimestampMixin):
    """Blog author metadata profile."""

    name = models.CharField(max_length=150)
    email = models.EmailField(unique=True)
    role = models.CharField(
        max_length=32,
        choices=AUTHOR_ROLE_CHOICES,
        default="author",
    )
    job_title = models.CharField(max_length=150, blank=True, default="")
    avatar = models.ForeignKey(
        PegattoMedia,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="author_avatars",
    )
    bio = models.TextField(blank=True, default="")
    linkedin = models.CharField(max_length=500, blank=True, default="")
    legacy_payload_id = models.IntegerField(unique=True, null=True, blank=True)

    class Meta:
        db_table = "pegatto_cms_author"
        verbose_name = "Pegatto Author"
        verbose_name_plural = "Pegatto Authors"

    def __str__(self):
        return f"{self.name} ({self.email})"


class PegattoPost(_AuditUsersMixin):
    """Blog post stored as sanitized HTML with draft/publish workflow and SEO metadata."""

    title = models.CharField(max_length=255)
    subtitle = models.CharField(max_length=300, blank=True, default="")
    slug = models.SlugField(max_length=255, unique=True, blank=True)
    featured_image = models.ForeignKey(
        PegattoMedia,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="featured_posts",
    )
    excerpt = models.TextField(blank=True, default="")
    category = models.ForeignKey(
        PegattoCategory,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="posts",
    )
    tags = models.ManyToManyField(PegattoTag, blank=True, related_name="posts")
    author = models.ForeignKey(
        PegattoAuthor,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="posts",
    )
    read_time = models.CharField(max_length=60, blank=True, default="5 min read")
    content_html = models.TextField(blank=True, default="")
    cta = models.JSONField(default=dict, blank=True)
    status = models.CharField(
        max_length=16,
        choices=PUBLISH_STATUS_CHOICES,
        default="draft",
        db_index=True,
    )
    published_at = models.DateTimeField(null=True, blank=True)
    scheduled_at = models.DateTimeField(null=True, blank=True)
    featured = models.BooleanField(default=False)
    must_read = models.BooleanField(default=False)
    trending = models.BooleanField(default=False)
    views = models.PositiveIntegerField(default=0)
    primary_keyword = models.CharField(max_length=60, blank=True, default="")
    secondary_keywords = models.CharField(max_length=120, blank=True, default="")
    canonical_url = models.CharField(max_length=500, blank=True, default="")
    meta_title = models.CharField(max_length=255, blank=True, default="")
    meta_description = models.TextField(blank=True, default="")
    meta_image = models.ForeignKey(
        PegattoMedia,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="meta_posts",
    )
    legacy_payload_id = models.IntegerField(unique=True, null=True, blank=True)

    class Meta:
        db_table = "pegatto_cms_post"
        verbose_name = "Pegatto Post"
        verbose_name_plural = "Pegatto Posts"

    def save(self, *args, **kwargs):
        if not self.slug and self.title:
            self.slug = format_slug(self.title)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.title} ({self.slug})"


class PegattoLandingPage(_AuditUsersMixin):
    """7-tab industry / product landing page document."""

    title = models.CharField(max_length=60)
    slug = models.SlugField(max_length=200, unique=True, blank=True)
    industry = models.CharField(
        max_length=32,
        choices=LANDING_INDUSTRY_CHOICES,
        default="pegatto-education",
        db_index=True,
    )
    tags = models.ManyToManyField(PegattoTag, blank=True, related_name="landing_pages")
    status = models.CharField(
        max_length=16,
        choices=PUBLISH_STATUS_CHOICES,
        default="draft",
        db_index=True,
    )

    # Tab 1: Hero
    hero_h1 = models.CharField(max_length=140, blank=True, default="")
    hero_tagline = models.CharField(
        max_length=100,
        blank=True,
        default="Connect. Automate. Grow.",
    )
    hero_description = models.TextField(blank=True, default="")
    hero_image = models.ForeignKey(
        PegattoMedia,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="landing_hero_pages",
    )
    primary_cta_text = models.CharField(max_length=50, blank=True, default="Book a demo")
    primary_cta_href = models.CharField(
        max_length=255,
        blank=True,
        default="/contact?intent=demo",
    )
    secondary_cta_text = models.CharField(
        max_length=50,
        blank=True,
        default="Talk to our team",
    )
    secondary_cta_href = models.CharField(
        max_length=255,
        blank=True,
        default="/contact?intent=consult",
    )

    # Tab 2: Problem
    problem_h2 = models.CharField(max_length=140, blank=True, default="")
    problem_paragraphs = models.JSONField(default=list, blank=True)
    problem_pull_out = models.TextField(blank=True, default="")

    # Tab 3: What Is Inside
    inside_h2 = models.CharField(max_length=140, blank=True, default="")
    inside_intro = models.TextField(
        blank=True,
        default="Everything below writes to that record. Nothing is entered twice.",
    )
    inside_image = models.ForeignKey(
        PegattoMedia,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="landing_inside_pages",
    )
    modules = models.JSONField(default=list, blank=True)

    # Tab 4: Roles
    roles_h2 = models.CharField(max_length=120, blank=True, default="")
    roles_image = models.ForeignKey(
        PegattoMedia,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="landing_roles_pages",
    )
    roles = models.JSONField(default=list, blank=True)

    # Tab 5: FAQ
    faq_h2 = models.CharField(
        max_length=100,
        blank=True,
        default="Frequently Asked Questions",
    )
    faq_items = models.JSONField(default=list, blank=True)

    # Tab 6: Final CTA
    cta_h2 = models.CharField(max_length=140, blank=True, default="")
    cta_description = models.TextField(blank=True, default="")
    cta_button_text = models.CharField(max_length=50, blank=True, default="Book a demo")
    cta_button_href = models.CharField(
        max_length=255,
        blank=True,
        default="/contact?intent=demo",
    )
    cta_reassurance = models.CharField(
        max_length=250,
        blank=True,
        default="No obligation. We will show you only the areas relevant to your school.",
    )

    # Tab 7: SEO
    primary_keyword = models.CharField(max_length=100, blank=True, default="")
    secondary_keywords = models.CharField(max_length=300, blank=True, default="")
    canonical_url = models.CharField(max_length=500, blank=True, default="")
    meta_title = models.CharField(max_length=255, blank=True, default="")
    meta_description = models.TextField(blank=True, default="")
    meta_image = models.ForeignKey(
        PegattoMedia,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="landing_meta_pages",
    )

    legacy_payload_id = models.IntegerField(unique=True, null=True, blank=True)

    class Meta:
        db_table = "pegatto_cms_landing_page"
        verbose_name = "Pegatto Landing Page"
        verbose_name_plural = "Pegatto Landing Pages"

    def save(self, *args, **kwargs):
        if not self.slug and self.title:
            self.slug = format_slug(self.title)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.title} ({self.industry}/{self.slug})"


class PegattoProductDemo(_AuditUsersMixin):
    """Product walkthrough demo video with optional custom R2 thumbnail."""

    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200, unique=True, blank=True)
    product = models.CharField(
        max_length=32,
        choices=PRODUCT_DEMO_CHOICES,
        default="education",
        db_index=True,
    )
    video = models.ForeignKey(
        PegattoMedia,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="demo_videos",
    )
    custom_thumbnail = models.ForeignKey(
        PegattoMedia,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="demo_thumbnails",
    )
    thumbnail_url = models.CharField(max_length=1000, blank=True, default="")
    legacy_payload_id = models.IntegerField(unique=True, null=True, blank=True)

    class Meta:
        db_table = "pegatto_cms_product_demo"
        verbose_name = "Pegatto Product Demo"
        verbose_name_plural = "Pegatto Product Demos"

    def save(self, *args, **kwargs):
        if not self.slug and self.title:
            self.slug = format_slug(self.title)
        self.thumbnail_url = self.custom_thumbnail.url if self.custom_thumbnail else ""
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.title} ({self.product})"


class PegattoComment(_TimestampMixin):
    """Nested blog post comment and author reply."""

    post = models.ForeignKey(
        PegattoPost,
        on_delete=models.CASCADE,
        related_name="comments",
        db_index=True,
    )
    parent = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="replies",
    )
    commenter_name = models.CharField(max_length=100)
    commenter_email = models.EmailField(max_length=254)
    content = models.TextField()
    status = models.CharField(
        max_length=16,
        choices=COMMENT_STATUS_CHOICES,
        default="published",
        db_index=True,
    )
    is_author = models.BooleanField(default=False)
    likes_count = models.PositiveIntegerField(default=0)
    legacy_payload_id = models.IntegerField(unique=True, null=True, blank=True)

    class Meta:
        db_table = "pegatto_cms_comment"
        verbose_name = "Pegatto Comment"
        verbose_name_plural = "Pegatto Comments"

    def __str__(self):
        return f"Comment by {self.commenter_name} on {self.post_id}"


class PegattoNewsletterSubscriber(_TimestampMixin):
    """Newsletter subscriber record."""

    email = models.EmailField(unique=True, db_index=True)
    name = models.CharField(max_length=200, blank=True, default="")
    status = models.CharField(
        max_length=16,
        choices=NEWSLETTER_STATUS_CHOICES,
        default="active",
    )
    source = models.CharField(
        max_length=32,
        choices=NEWSLETTER_SOURCE_CHOICES,
        default="blog_cta",
    )
    unsubscribed_at = models.DateTimeField(null=True, blank=True)
    legacy_payload_id = models.IntegerField(unique=True, null=True, blank=True)

    class Meta:
        db_table = "pegatto_cms_newsletter_subscriber"
        verbose_name = "Pegatto Newsletter Subscriber"
        verbose_name_plural = "Pegatto Newsletter Subscribers"

    def __str__(self):
        return f"{self.email} ({self.status})"


class PegattoAssessmentTemplate(_AuditUsersMixin):
    """Product-specific process readiness assessment questionnaire template."""

    product = models.CharField(
        max_length=32,
        unique=True,
        choices=ASSESSMENT_PRODUCT_CHOICES,
    )
    intro_heading = models.CharField(max_length=100)
    intro_lead = models.CharField(max_length=250)
    questions = models.JSONField(default=list, blank=True)
    legacy_payload_id = models.IntegerField(unique=True, null=True, blank=True)

    class Meta:
        db_table = "pegatto_cms_assessment_template"
        verbose_name = "Pegatto Assessment Template"
        verbose_name_plural = "Pegatto Assessment Templates"

    def __str__(self):
        return f"Assessment Template ({self.product})"


class PegattoAssessmentSubmission(_TimestampMixin):
    """Completed assessment diagnostic snapshot linked to Superadmin CRM Lead."""

    submitter_name = models.CharField(max_length=200)
    submitter_email = models.EmailField(db_index=True)
    submitter_company = models.CharField(max_length=255)
    submitter_phone = models.CharField(max_length=50, blank=True, default="")
    country_code = models.CharField(max_length=16, blank=True, default="")
    page_url = models.CharField(max_length=500, blank=True, default="")
    requested_demo = models.BooleanField(default=False)
    demo_requested_at = models.DateTimeField(null=True, blank=True)
    product = models.CharField(max_length=32, choices=ASSESSMENT_PRODUCT_CHOICES)
    score = models.IntegerField()
    max_score = models.IntegerField(default=10)
    band = models.CharField(max_length=32, choices=ASSESSMENT_BAND_CHOICES)
    answers = models.JSONField(default=list, blank=True)
    gap_findings = models.JSONField(default=list, blank=True)
    strengths = models.JSONField(default=list, blank=True)
    crm_sync_status = models.CharField(
        max_length=16,
        choices=CRM_SYNC_STATUS_CHOICES,
        default="pending",
    )
    crm_lead_id = models.CharField(max_length=120, blank=True, default="")
    crm_error = models.TextField(blank=True, default="")
    legacy_payload_id = models.IntegerField(unique=True, null=True, blank=True)

    class Meta:
        db_table = "pegatto_cms_assessment_submission"
        verbose_name = "Pegatto Assessment Submission"
        verbose_name_plural = "Pegatto Assessment Submissions"

    def __str__(self):
        return f"{self.submitter_email} ({self.product}: {self.score}/{self.max_score})"


class PegattoEmailConfig(_AuditUsersMixin):
    """SMTP configuration with AES-256-GCM encrypted credentials and single default."""

    name = models.CharField(max_length=120, unique=True)
    purpose = models.CharField(
        max_length=32,
        choices=EMAIL_PURPOSE_CHOICES,
        default="default",
    )
    is_active = models.BooleanField(default=True)
    is_default = models.BooleanField(default=False)
    host = models.CharField(max_length=255)
    port = models.PositiveIntegerField(default=587)
    secure = models.BooleanField(default=False)
    user = models.CharField(max_length=255, blank=True, default="")
    password_encrypted = models.TextField(blank=True, default="")
    from_name = models.CharField(max_length=150, blank=True, default="")
    from_email = models.EmailField()
    reply_to = models.EmailField(blank=True, default="")

    class Meta:
        db_table = "pegatto_cms_email_config"
        verbose_name = "Pegatto Email Config"
        verbose_name_plural = "Pegatto Email Configs"

    def __str__(self):
        return f"{self.name} ({self.purpose})"

    def save(self, *args, **kwargs):
        with transaction.atomic():
            super().save(*args, **kwargs)
            if self.is_default:
                PegattoEmailConfig.objects.filter(is_default=True).exclude(
                    pk=self.pk
                ).update(is_default=False)


class PegattoEmailSettings(_TimestampMixin):
    """Singleton notification routing and channel toggles (pk=1)."""

    enabled = models.BooleanField(default=True)
    recipient_emails = models.JSONField(default=_default_recipient_emails)
    notify_contact = models.BooleanField(default=True)
    notify_product_enquiry = models.BooleanField(default=True)
    notify_assessment_submission = models.BooleanField(default=True)
    notify_assessment_demo = models.BooleanField(default=True)
    notify_newsletter = models.BooleanField(default=False)
    notify_comments = models.BooleanField(default=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="pegatto_cms_pegattoemailsettings_updated",
    )

    class Meta:
        db_table = "pegatto_cms_email_settings"
        verbose_name = "Pegatto Email Settings"
        verbose_name_plural = "Pegatto Email Settings"

    @classmethod
    def get_solo(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Pegatto Email Settings (enabled={self.enabled})"


class PegattoPage(_AuditUsersMixin):
    """Global CMS marketing/settings page document locked to canonical slugs."""

    slug = models.CharField(max_length=64, unique=True, choices=PAGE_SLUG_CHOICES)
    title = models.CharField(max_length=128)
    content = models.JSONField(default=dict, blank=True)

    class Meta:
        db_table = "pegatto_cms_page"
        verbose_name = "Pegatto Page"
        verbose_name_plural = "Pegatto Pages"
        ordering = ["id"]

    def __str__(self):
        return f"{self.title} ({self.slug})"


class PegattoProductPage(_AuditUsersMixin):
    """Full marketing overview document locked to the 5 Pegatto product slugs."""

    slug = models.CharField(
        max_length=64, unique=True, choices=PRODUCT_PAGE_SLUG_CHOICES
    )
    title = models.CharField(max_length=128)
    display_order = models.PositiveSmallIntegerField(default=1)
    content = models.JSONField(default=dict, blank=True)

    class Meta:
        db_table = "pegatto_cms_product_page"
        verbose_name = "Pegatto Product Page"
        verbose_name_plural = "Pegatto Product Pages"
        ordering = ["display_order", "id"]

    def __str__(self):
        return f"{self.title} ({self.slug})"
