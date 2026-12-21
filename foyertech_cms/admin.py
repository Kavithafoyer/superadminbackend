from django.contrib import admin

from foyertech_cms.models import (
    FoyertechBlogAuthor,
    FoyertechBlogCategory,
    FoyertechBlogPost,
    FoyertechBlogTag,
    FoyertechEmailConfig,
    FoyertechEmailSettings,
    FoyertechIndustry,
    FoyertechMedia,
    FoyertechPage,
    FoyertechService,
)


@admin.register(FoyertechMedia)
class FoyertechMediaAdmin(admin.ModelAdmin):
    list_display = ("id", "filename", "alt", "mime_type", "filesize", "created_at")
    search_fields = ("filename", "alt", "r2_key")
    readonly_fields = ("created_at", "updated_at")


@admin.register(FoyertechPage)
class FoyertechPageAdmin(admin.ModelAdmin):
    list_display = ("id", "slug", "title", "updated_at")
    search_fields = ("slug", "title")
    readonly_fields = ("created_at", "updated_at")


@admin.register(FoyertechService)
class FoyertechServiceAdmin(admin.ModelAdmin):
    list_display = ("id", "slug", "title", "display_order", "updated_at")
    ordering = ("display_order", "id")
    search_fields = ("slug", "title")
    readonly_fields = ("created_at", "updated_at")


@admin.register(FoyertechIndustry)
class FoyertechIndustryAdmin(admin.ModelAdmin):
    list_display = ("id", "slug", "title", "display_order", "updated_at")
    ordering = ("display_order", "id")
    search_fields = ("slug", "title")
    readonly_fields = ("created_at", "updated_at")


@admin.register(FoyertechEmailConfig)
class FoyertechEmailConfigAdmin(admin.ModelAdmin):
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


@admin.register(FoyertechEmailSettings)
class FoyertechEmailSettingsAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "enabled",
        "notify_contact",
        "send_visitor_confirmation",
        "updated_at",
    )
    readonly_fields = ("created_at", "updated_at")


@admin.register(FoyertechBlogCategory)
class FoyertechBlogCategoryAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "slug", "display_order", "updated_at")
    ordering = ("display_order", "name", "id")
    search_fields = ("name", "slug")
    readonly_fields = ("created_at", "updated_at")


@admin.register(FoyertechBlogTag)
class FoyertechBlogTagAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "slug", "updated_at")
    ordering = ("name", "id")
    search_fields = ("name", "slug")
    readonly_fields = ("created_at", "updated_at")


@admin.register(FoyertechBlogAuthor)
class FoyertechBlogAuthorAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "slug", "email", "role", "updated_at")
    list_filter = ("role",)
    ordering = ("name", "id")
    search_fields = ("name", "slug", "email")
    readonly_fields = ("created_at", "updated_at")


@admin.register(FoyertechBlogPost)
class FoyertechBlogPostAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "title",
        "slug",
        "status",
        "category",
        "author",
        "featured",
        "published_at",
        "updated_at",
    )
    list_filter = ("status", "featured", "category")
    search_fields = ("title", "slug", "primary_keyword")
    readonly_fields = ("word_count", "created_at", "updated_at")
