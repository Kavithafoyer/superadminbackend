# Aligns dependency chain with the squashed 0001-0006 and 0045-0053 CRMSuperAdmin
# migrations while keeping 0038 in place for 0039, partner.0013, tenant_management.0001,
# and existing django_migrations history.

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('CRMSuperAdmin', '0053_purchase_payment_and_invoice'),
    ]

    operations = []
