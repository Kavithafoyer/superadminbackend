# Aligns dependency chain with the squashed partner 0001_initial migration
# while keeping 0013 in place for CRMSuperAdmin.0039 and existing django_migrations history.

from django.conf import settings
from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('CRMSuperAdmin', '0038_addoncategory_addondiscountcoupon_addonpricehistory_and_more'),
        ('CRMUserAdmin', '0003_alter_crmuserautoresponse_template_id_and_more'),
        ('partner', '0001_initial'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = []
