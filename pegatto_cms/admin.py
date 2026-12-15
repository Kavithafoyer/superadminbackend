from django.contrib import admin

from pegatto_cms.models import (
    PegattoAssessmentSubmission,
    PegattoAssessmentTemplate,
    PegattoAuthor,
    PegattoCategory,
    PegattoComment,
    PegattoEmailConfig,
    PegattoEmailSettings,
    PegattoLandingPage,
    PegattoMedia,
    PegattoNewsletterSubscriber,
    PegattoPage,
    PegattoPost,
    PegattoProductDemo,
    PegattoProductPage,
    PegattoTag,
)


@admin.register(PegattoCategory)
class PegattoCategoryAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "slug", "updated_at")
    search_fields = ("name", "slug")
    readonly_fields = ("created_at", "updated_at")


@admin.register(PegattoTag)
class PegattoTagAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "slug", "updated_at")
    search_fields = ("name", "slug")
    readonly_fields = ("created_at", "updated_at")


@admin.register(PegattoPage)
class PegattoPageAdmin(admin.ModelAdmin):
    list_display = ("id", "slug", "title", "updated_at")
    search_fields = ("slug", "title")
    readonly_fields = ("created_at", "updated_at")


@admin.register(PegattoProductPage)
class PegattoProductPageAdmin(admin.ModelAdmin):
    list_display = ("id", "slug", "title", "display_order", "updated_at")
    ordering = ("display_order", "id")
    search_fields = ("slug", "title")
    readonly_fields = ("created_at", "updated_at")


@admin.register(PegattoMedia)
class PegattoMediaAdmin(admin.ModelAdmin):
    list_display = ("id", "filename", "resource_type", "alt", "mime_type", "filesize", "created_at")
    list_filter = ("resource_type", "category")
    search_fields = ("filename", "alt", "r2_key")
    readonly_fields = ("created_at", "updated_at")


@admin.register(PegattoAuthor)
class PegattoAuthorAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "email", "role", "job_title", "updated_at")
    list_filter = ("role",)
    search_fields = ("name", "email", "job_title")
    readonly_fields = ("created_at", "updated_at")


@admin.register(PegattoPost)
class PegattoPostAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "slug", "status", "category", "author", "published_at")
    list_filter = ("status", "featured", "must_read", "trending", "category")
    search_fields = ("title", "slug", "excerpt")
    readonly_fields = ("created_at", "updated_at")


@admin.register(PegattoLandingPage)
class PegattoLandingPageAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "slug", "industry", "status", "updated_at")
    list_filter = ("industry", "status")
    search_fields = ("title", "slug", "hero_h1")
    readonly_fields = ("created_at", "updated_at")


@admin.register(PegattoProductDemo)
class PegattoProductDemoAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "slug", "product", "updated_at")
    list_filter = ("product",)
    search_fields = ("title", "slug")
    readonly_fields = ("created_at", "updated_at")


@admin.register(PegattoComment)
class PegattoCommentAdmin(admin.ModelAdmin):
    list_display = ("id", "post", "commenter_name", "commenter_email", "status", "is_author", "created_at")
    list_filter = ("status", "is_author")
    search_fields = ("commenter_name", "commenter_email", "content")
    readonly_fields = ("created_at", "updated_at")


@admin.register(PegattoNewsletterSubscriber)
class PegattoNewsletterSubscriberAdmin(admin.ModelAdmin):
    list_display = ("id", "email", "name", "status", "source", "created_at")
    list_filter = ("status", "source")
    search_fields = ("email", "name")
    readonly_fields = ("created_at", "updated_at")


@admin.register(PegattoAssessmentTemplate)
class PegattoAssessmentTemplateAdmin(admin.ModelAdmin):
    list_display = ("id", "product", "intro_heading", "updated_at")
    search_fields = ("product", "intro_heading")
    readonly_fields = ("created_at", "updated_at")


@admin.register(PegattoAssessmentSubmission)
class PegattoAssessmentSubmissionAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "submitter_name",
        "submitter_email",
        "submitter_company",
        "product",
        "score",
        "band",
        "requested_demo",
        "crm_sync_status",
        "created_at",
    )
    list_filter = ("product", "band", "requested_demo", "crm_sync_status")
    search_fields = ("submitter_name", "submitter_email", "submitter_company")
    readonly_fields = ("created_at", "updated_at")


@admin.register(PegattoEmailConfig)
class PegattoEmailConfigAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "name",
        "purpose",
        "host",
        "port",
        "is_active",
        "is_default",
        "updated_at",
    )
    list_filter = ("purpose", "is_active", "is_default")
    search_fields = ("name", "host", "from_email")
    exclude = ("password_encrypted",)
    readonly_fields = ("created_at", "updated_at")


@admin.register(PegattoEmailSettings)
class PegattoEmailSettingsAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "enabled",
        "notify_contact",
        "notify_product_enquiry",
        "notify_assessment_submission",
        "notify_assessment_demo",
        "notify_newsletter",
        "notify_comments",
        "updated_at",
    )
    readonly_fields = ("created_at", "updated_at")
