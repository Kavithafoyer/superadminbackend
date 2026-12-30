from django.db import migrations, models

# Allow replay on databases where the tax fields were provisioned before this migration.
SQL = '''
ALTER TABLE "Account" ADD COLUMN IF NOT EXISTS "PAN_No" varchar(10);
ALTER TABLE "Account" ALTER COLUMN "GST_No" TYPE varchar(15);
UPDATE "Account"
SET "PAN_No" = COALESCE(NULLIF("PAN_No", ''), upper(trim("Company_Json" ->> 'PAN_No'))),
    "Company_Json" = "Company_Json" - 'PAN_No'
WHERE jsonb_typeof("Company_Json") = 'object'
  AND "Company_Json" ? 'PAN_No'
  AND (NULLIF("PAN_No", '') IS NULL OR "PAN_No" = upper(trim("Company_Json" ->> 'PAN_No')));
'''


class Migration(migrations.Migration):
    dependencies = [('CRMSuperAdmin', '0081_integrationcredential_waba_id')]
    operations = [
        migrations.RunSQL(SQL, state_operations=[
            migrations.AlterField(model_name="account", name="GST_No", field=models.CharField(max_length=15, null=True)),
            migrations.AddField(model_name="account", name="PAN_No", field=models.CharField(max_length=10, null=True)),
        ]),
    ]
