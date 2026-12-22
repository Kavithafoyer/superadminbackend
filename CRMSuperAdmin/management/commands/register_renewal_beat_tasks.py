from django.core.management.base import BaseCommand

from CRMSuperAdmin.tasks import ensure_subscription_lifecycle_beat_schedule


class Command(BaseCommand):
    help = "Register or update daily Subscription Renewal & Lifecycle Celery Beat periodic tasks."

    def handle(self, *args, **options):
        task_obj = ensure_subscription_lifecycle_beat_schedule()
        self.stdout.write(self.style.SUCCESS(f"Registered renewal/lifecycle Beat schedule (lead task: {task_obj.name})."))

