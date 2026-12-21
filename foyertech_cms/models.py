from django.conf import settings
from django.db import models, transaction
from django.utils import timezone

from foyertech_cms.constants import (
    BLOG_AUTHOR_ROLE_CHOICES,
    BLOG_POST_STATUS_CHOICES,
    EMAIL_PURPOSE_CHOICES,
    INDUSTRY_SLUG_CHOICES,
    PAGE_SLUG_CHOICES,
    SERVICE_SLUG_CHOICES,
)
from foyertech_cms.services.blog_utils import (
    assign_unique_slug,
    compute_word_count_and_read_time,
)


def _default_recipient_emails():
    return ["info@foyertech.com", "karthik@foyertech.com"]


class _TimestampUpdatedByMixin(models.Model):
    """Abstract base providing primary key, audit timestamps, and updated_by."""

    id = models.BigAutoField(primary_key=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="%(app_label)s_%(class)s_updated",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class _OrderedCollectionDocument(_TimestampUpdatedByMixin):
    """Abstract base for ordered, slug-locked collection documents."""

    title = models.CharField(max_length=64)
    display_order = models.PositiveSmallIntegerField(default=1)
    content = models.JSONField(default=dict, blank=True)

    class Meta:
        abstract = True
        ordering = ["display_order", "id"]


class FoyertechMedia(_TimestampUpdatedByMixin):
    """Metadata for media assets stored in Cloudflare R2 or local dev storage."""

    legacy_payload_id = models.IntegerField(null=True, blank=True, unique=True)
    alt = models.CharField(max_length=255)
    filename = models.CharField(max_length=255)
    r2_key = models.CharField(max_length=512, unique=True)
    url = models.URLField(max_length=1024)
    mime_type = models.CharField(max_length=128)
    filesize = models.BigIntegerField(default=0)
    width = models.IntegerField(null=True, blank=True)
    height = models.IntegerField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="foyertech_cms_foyertechmedia_created",
    )

    class Meta:
        db_table = "foyertech_cms_media"
        verbose_name = "Foyertech Media"
        verbose_name_plural = "Foyertech Media"

    def __str__(self):
        return f"{self.filename} ({self.id})"


class FoyertechPage(_TimestampUpdatedByMixin):
    """Global CMS page document locked to the 9 canonical page slugs."""

    slug = models.CharField(max_length=64, unique=True, choices=PAGE_SLUG_CHOICES)
    title = models.CharField(max_length=128)
    content = models.JSONField(default=dict, blank=True)

    class Meta:
        db_table = "foyertech_cms_page"
        verbose_name = "Foyertech Page"
        verbose_name_plural = "Foyertech Pages"

    def __str__(self):
        return f"{self.title} ({self.slug})"


class FoyertechService(_OrderedCollectionDocument):
    """Service detail document locked to the 6 canonical service slugs."""

    slug = models.CharField(max_length=64, unique=True, choices=SERVICE_SLUG_CHOICES)

    class Meta(_OrderedCollectionDocument.Meta):
        db_table = "foyertech_cms_service"
        verbose_name = "Foyertech Service"
        verbose_name_plural = "Foyertech Services"

    def __str__(self):
        return f"{self.title} ({self.slug})"


class FoyertechIndustry(_OrderedCollectionDocument):
    """Industry detail document locked to the 6 canonical industry slugs."""

    slug = models.CharField(max_length=64, unique=True, choices=INDUSTRY_SLUG_CHOICES)

    class Meta(_OrderedCollectionDocument.Meta):
        db_table = "foyertech_cms_industry"
        verbose_name = "Foyertech Industry"
        verbose_name_plural = "Foyertech Industries"

    def __str__(self):
        return f"{self.title} ({self.slug})"


class FoyertechEmailConfig(_TimestampUpdatedByMixin):
    """SMTP configuration with AES-256-GCM encrypted credentials and single default."""

    name = models.CharField(max_length=128, unique=True)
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
    user = models.CharField(max_length=255)
    password_encrypted = models.TextField(blank=True, default="")
    from_name = models.CharField(max_length=128, blank=True, default="")
    from_email = models.EmailField()
    reply_to = models.EmailField(blank=True, default="")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="foyertech_cms_foyertechemailconfig_created",
    )

    class Meta:
        db_table = "foyertech_cms_email_config"
        verbose_name = "Foyertech Email Config"
        verbose_name_plural = "Foyertech Email Configs"

    def __str__(self):
        return f"{self.name} ({self.purpose})"

    def save(self, *args, **kwargs):
        with transaction.atomic():
            super().save(*args, **kwargs)
            if self.is_default:
                FoyertechEmailConfig.objects.filter(is_default=True).exclude(
                    pk=self.pk
                ).update(is_default=False)


class FoyertechEmailSettings(_TimestampUpdatedByMixin):
    """Singleton notification routing and channel toggles (pk=1)."""

    enabled = models.BooleanField(default=True)
    recipient_emails = models.JSONField(default=_default_recipient_emails)
    notify_contact = models.BooleanField(default=True)
    send_visitor_confirmation = models.BooleanField(default=True)

    class Meta:
        db_table = "foyertech_cms_email_settings"
        verbose_name = "Foyertech Email Settings"
        verbose_name_plural = "Foyertech Email Settings"

    @classmethod
    def get_solo(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def save(self, *args, **kwargs):
        self.pk = 1
        if self.created_at is None:
            existing_created_at = (
                FoyertechEmailSettings.objects.filter(pk=1)
                .values_list("created_at", flat=True)
                .first()
            )
            if existing_created_at is not None:
                self.created_at = existing_created_at
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Foyertech Email Settings (enabled={self.enabled})"


class FoyertechBlogCategory(_TimestampUpdatedByMixin):
    """Editorial blog category with auto-generated unique slug."""

    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    description = models.TextField(blank=True, default="")
    display_order = models.PositiveSmallIntegerField(default=1)

    class Meta:
        db_table = "foyertech_cms_blog_category"
        verbose_name = "Foyertech Blog Category"
        verbose_name_plural = "Foyertech Blog Categories"
        ordering = ["display_order", "name", "id"]

    def save(self, *args, **kwargs):
        if not (self.slug or "").strip():
            self.slug = assign_unique_slug(
                FoyertechBlogCategory,
                self.name,
                instance=self,
                max_length=140,
                fallback="category",
            )
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class FoyertechBlogTag(_TimestampUpdatedByMixin):
    """Editorial blog tag with auto-generated unique slug."""

    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True, blank=True)

    class Meta:
        db_table = "foyertech_cms_blog_tag"
        verbose_name = "Foyertech Blog Tag"
        verbose_name_plural = "Foyertech Blog Tags"
        ordering = ["name", "id"]

    def save(self, *args, **kwargs):
        if not (self.slug or "").strip():
            self.slug = assign_unique_slug(
                FoyertechBlogTag,
                self.name,
                instance=self,
                max_length=120,
                fallback="tag",
            )
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class FoyertechBlogAuthor(_TimestampUpdatedByMixin):
    """Editorial blog author profile."""

    name = models.CharField(max_length=150)
    slug = models.SlugField(max_length=160, unique=True, blank=True)
    email = models.EmailField(unique=True)
    role = models.CharField(
        max_length=32,
        choices=BLOG_AUTHOR_ROLE_CHOICES,
        default="contributor",
    )
    job_title = models.CharField(max_length=150, blank=True, default="")
    credentials = models.CharField(max_length=300, blank=True, default="")
    avatar = models.ForeignKey(
        FoyertechMedia,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="blog_author_avatars",
    )
    bio = models.TextField(blank=True, default="")
    linkedin = models.CharField(max_length=500, blank=True, default="")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="foyertech_cms_foyertechblogauthor_created",
    )

    class Meta:
        db_table = "foyertech_cms_blog_author"
        verbose_name = "Foyertech Blog Author"
        verbose_name_plural = "Foyertech Blog Authors"
        ordering = ["name", "id"]

    def save(self, *args, **kwargs):
        if not (self.slug or "").strip():
            self.slug = assign_unique_slug(
                FoyertechBlogAuthor,
                self.name,
                instance=self,
                max_length=160,
                fallback="author",
            )
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} ({self.email})"


class FoyertechBlogPost(_TimestampUpdatedByMixin):
    """Editorial blog post with metrics calculation, SEO metadata, and publish workflow."""

    title = models.CharField(max_length=255)
    subtitle = models.CharField(max_length=300, blank=True, default="")
    slug = models.SlugField(max_length=255, unique=True, blank=True)
    featured_image = models.ForeignKey(
        FoyertechMedia,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="blog_post_featured_images",
    )
    excerpt = models.TextField(blank=True, default="")
    content_html = models.TextField(blank=True, default="")
    word_count = models.PositiveIntegerField(default=0)
    read_time = models.CharField(max_length=60, blank=True, default="")
    category = models.ForeignKey(
        FoyertechBlogCategory,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="posts",
    )
    tags = models.ManyToManyField(
        FoyertechBlogTag,
        blank=True,
        related_name="posts",
    )
    author = models.ForeignKey(
        FoyertechBlogAuthor,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="posts",
    )
    related_services = models.JSONField(default=list, blank=True)
    related_products = models.JSONField(default=list, blank=True)
    faq_items = models.JSONField(default=list, blank=True)
    cta = models.JSONField(default=dict, blank=True)
    status = models.CharField(
        max_length=20,
        choices=BLOG_POST_STATUS_CHOICES,
        default="draft",
        db_index=True,
    )
    published_at = models.DateTimeField(null=True, blank=True, db_index=True)
    featured = models.BooleanField(default=False)
    primary_keyword = models.CharField(max_length=120, blank=True, default="")
    secondary_keywords = models.CharField(max_length=300, blank=True, default="")
    canonical_url = models.CharField(max_length=500, blank=True, default="")
    meta_title = models.CharField(max_length=255, blank=True, default="")
    meta_description = models.TextField(blank=True, default="")
    meta_image = models.ForeignKey(
        FoyertechMedia,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="blog_post_meta_images",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="foyertech_cms_foyertechblogpost_created",
    )

    class Meta:
        db_table = "foyertech_cms_blog_post"
        verbose_name = "Foyertech Blog Post"
        verbose_name_plural = "Foyertech Blog Posts"
        ordering = ["-published_at", "-created_at", "-id"]

    def save(self, *args, **kwargs):
        if not (self.slug or "").strip():
            self.slug = assign_unique_slug(
                FoyertechBlogPost,
                self.title,
                instance=self,
                max_length=255,
                fallback="post",
            )
        word_count, computed_read_time = compute_word_count_and_read_time(
            self.content_html
        )
        self.word_count = word_count
        if not (self.read_time or "").strip():
            self.read_time = computed_read_time
        if self.status == "published" and self.published_at is None:
            self.published_at = timezone.now()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.title} ({self.slug})"
