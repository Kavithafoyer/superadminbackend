from django.apps import AppConfig


class CrmsuperadminConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'CRMSuperAdmin'

    def ready(self):
        import CRMSuperAdmin.signals  # noqa: F401
