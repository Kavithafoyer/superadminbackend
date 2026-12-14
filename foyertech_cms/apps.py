from django.apps import AppConfig


class FoyertechCmsConfig(AppConfig):
    """App configuration for the isolated Foyertech CMS backend."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "foyertech_cms"
    verbose_name = "Foyertech CMS"
