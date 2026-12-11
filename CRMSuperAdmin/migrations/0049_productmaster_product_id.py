import CRMSuperAdmin.models
from django.db import migrations, models


def backfill_product_ids(apps, schema_editor):
    ProductMaster = apps.get_model('CRMSuperAdmin', 'ProductMaster')
    for idx, product in enumerate(ProductMaster.objects.all().order_by('id'), start=1):
        if not product.Product_Id:
            product.Product_Id = f"P_ID{str(idx).zfill(9)}"
            product.save(update_fields=['Product_Id'])


class Migration(migrations.Migration):

    dependencies = [
        ('CRMSuperAdmin', '0048_productpricing_and_history'),
    ]

    operations = [
        migrations.AddField(
            model_name='productmaster',
            name='Product_Id',
            field=models.CharField(blank=True, max_length=1000, null=True),
        ),
        migrations.RunPython(backfill_product_ids, reverse_code=migrations.RunPython.noop),
        migrations.AlterField(
            model_name='productmaster',
            name='Product_Id',
            field=models.CharField(default=CRMSuperAdmin.models.Product_Id_I, max_length=1000, unique=True),
        ),
    ]
