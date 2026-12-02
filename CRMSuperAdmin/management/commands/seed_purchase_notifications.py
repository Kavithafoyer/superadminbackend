from django.core.management.base import BaseCommand

from CRMSuperAdmin.signals import ensure_purchase_notification_events


class Command(BaseCommand):
    help = 'Seed sa_notifications events and starter workflows/templates for Purchase, Activation, and Payment creation.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--with-workflows',
            action='store_true',
            help='Also create starter NotificationWorkflow and NotificationTemplate entries.',
        )
        parser.add_argument(
            '--assign-superadmins',
            action='store_true',
            help='Assign active SuperAdmin/staff users as Step 1 TO recipients on created workflows.',
        )
        parser.add_argument(
            '--queue-approval',
            action='store_true',
            help='Configure the ACTIVATION_QUEUE_CREATED starter workflow as an APPROVAL workflow.',
        )

    def handle(self, *args, **options):
        events = ensure_purchase_notification_events(
            with_workflows=options['with_workflows'],
            assign_superadmins=options['assign_superadmins'],
            queue_approval=options['queue_approval'],
        )
        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {len(events)} purchase/activation/payment notification event(s): "
                + ", ".join(e.event_code for e in events)
            )
        )
