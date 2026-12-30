from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [('CRMSuperAdmin', '0080_campaign_template_draft')]

    operations = [
        migrations.RunSQL(
            sql='ALTER TABLE "IntegrationCredential" ADD COLUMN IF NOT EXISTS "Waba_Id" varchar(250) NULL;',
            reverse_sql='ALTER TABLE "IntegrationCredential" DROP COLUMN IF EXISTS "Waba_Id";',
        ),
    ]
