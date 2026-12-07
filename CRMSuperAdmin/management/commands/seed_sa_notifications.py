from django.core.management.base import BaseCommand

from CRMSuperAdmin.signals import ensure_notification_events


class Command(BaseCommand):
    help = 'Seed sa_notifications events and starter workflows/templates across purchase, product, and addon domains.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--scope',
            choices=['all', 'purchase', 'product', 'addon'],
            default='all',
            help='Which domain event catalog to seed (default: all).',
        )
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
        events = ensure_notification_events(
            with_workflows=options['with_workflows'],
            assign_superadmins=options['assign_superadmins'],
            queue_approval=options['queue_approval'],
            scope=options['scope'],
        )
        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {len(events)} notification event(s) [scope={options['scope']}]: "
                + ", ".join(e.event_code for e in events)
            )
        )
