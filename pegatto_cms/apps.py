from django.apps import AppConfig


class PegattoCmsConfig(AppConfig):
    """App configuration for the isolated Pegatto CMS backend."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "pegatto_cms"
    verbose_name = "Pegatto CMS"
