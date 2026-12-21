from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('CRMSuperAdmin', '0005_alter_accounthistory_updated_time_and_more'),
        ('CRMSuperAdmin', '0047_addonproductcompatibility_local_dates'),
        ('CRMSuperAdmin', '0070_merge_incident_profiles_and_invoice_tax'),
        ('sa_notifications', '0005_slapolicy_role_id'),
    ]

    operations = [
        migrations.AddField(
            model_name='account',
            name='SLA_Policy_Id',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='accounts',
                to='sa_notifications.slapolicy',
            ),
        ),
    ]
