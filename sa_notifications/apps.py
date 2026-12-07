from django.apps import AppConfig


class SaNotificationsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'sa_notifications'
    verbose_name = 'SuperAdmin Notifications & Approvals'

    def ready(self):
        import sa_notifications.signals  # noqa: F401
