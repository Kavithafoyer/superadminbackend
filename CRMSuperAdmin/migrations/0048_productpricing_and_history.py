from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone


class Migration(migrations.Migration):

    dependencies = [
        ('CRMSuperAdmin', '0047_addonproductcompatibility_local_dates'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='ProductPricing',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('Pricing_Id', models.CharField(max_length=50, unique=True)),
                ('Edition_Name', models.CharField(blank=True, max_length=120, null=True)),
                ('Plan_Name', models.CharField(blank=True, max_length=120, null=True)),
                ('Country', models.CharField(default='India', max_length=100)),
                ('Country_Code', models.CharField(default='IN', max_length=10)),
                ('Currency', models.CharField(default='INR', max_length=20)),
                ('Unit_Price', models.DecimalField(decimal_places=2, default=0, max_digits=14)),
                ('Billing_Cycle', models.CharField(default='Monthly', max_length=30)),
                ('Effective_From', models.DateField(blank=True, null=True)),
                ('Effective_To', models.DateField(blank=True, null=True)),
                ('Tax_Treatment', models.CharField(default='Exclusive of Tax', max_length=50)),
                ('License_Unit', models.CharField(default='Per Tenant', max_length=50)),
                ('Min_Quantity', models.PositiveIntegerField(default=1)),
                ('Status', models.CharField(default='Active', max_length=30)),
                ('Tiers', models.JSONField(blank=True, default=list)),
                ('Applicable_Segments', models.JSONField(blank=True, default=list)),
                ('Allow_Discounts', models.BooleanField(default=True)),
                ('Allow_Customization', models.BooleanField(default=True)),
                ('HSN_Code', models.CharField(blank=True, max_length=100, null=True)),
                ('Tax_Rate', models.CharField(blank=True, max_length=50, null=True)),
                ('Invoicing_Notes', models.TextField(blank=True, null=True)),
                ('Is_Active', models.BooleanField(default=True)),
                ('Is_Deleted', models.BooleanField(default=False)),
                ('Created_Date', models.DateTimeField(blank=True, default=django.utils.timezone.now, null=True)),
                ('Updated_Date', models.DateTimeField(blank=True, default=django.utils.timezone.now, null=True)),
                ('Created_By', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='created_product_pricings', to=settings.AUTH_USER_MODEL)),
                ('Edition', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='edition_pricings', to='CRMSuperAdmin.productedition')),
                ('Plan', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='plan_pricings', to='CRMSuperAdmin.plan')),
                ('Product', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='product_pricings', to='CRMSuperAdmin.productmaster')),
                ('Updated_By', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='updated_product_pricings', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'db_table': 'ProductPricing',
                'ordering': ['-id'],
            },
        ),
        migrations.CreateModel(
            name='ProductPriceHistory',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('History_Id', models.CharField(max_length=50, unique=True)),
                ('Pricing_Id', models.CharField(blank=True, max_length=50, null=True)),
                ('Product_Label', models.CharField(blank=True, max_length=250, null=True)),
                ('Old_Price', models.DecimalField(decimal_places=2, default=0, max_digits=14)),
                ('New_Price', models.DecimalField(decimal_places=2, default=0, max_digits=14)),
                ('Currency', models.CharField(default='INR', max_length=20)),
                ('Reason', models.TextField(blank=True, null=True)),
                ('Changed_By_Name', models.CharField(blank=True, max_length=150, null=True)),
                ('Change_Date', models.DateTimeField(blank=True, default=django.utils.timezone.now, null=True)),
                ('Status', models.CharField(default='Applied', max_length=30)),
                ('Is_Deleted', models.BooleanField(default=False)),
                ('Changed_By', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='product_price_changes', to=settings.AUTH_USER_MODEL)),
                ('Product_Pricing', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='price_history', to='CRMSuperAdmin.productpricing')),
            ],
            options={
                'db_table': 'ProductPriceHistory',
                'ordering': ['-Change_Date', '-id'],
            },
        ),
    ]
