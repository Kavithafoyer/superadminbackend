from django.conf import settings
from django.db import models, transaction

from foyertech_cms.constants import (
    EMAIL_PURPOSE_CHOICES,
    INDUSTRY_SLUG_CHOICES,
    PAGE_SLUG_CHOICES,
    SERVICE_SLUG_CHOICES,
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
