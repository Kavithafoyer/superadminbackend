from django.conf import settings
import django.core.validators
from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone
import CRMSuperAdmin.models


class Migration(migrations.Migration):

    dependencies = [
        ('CRMSuperAdmin', '0045_sync_existing_schema_state'),
        ('CRMSuperAdmin', '0054_subscription_lifecycle'),
        ('CRMSuperAdmin', '0056_invoice_payment_link'),
        ('CRMSuperAdmin', '0056_subscription_suspension_and_statuses'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='DemoRequest',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('Demo_Request_ID', models.CharField(blank=True, default=CRMSuperAdmin.models.Demo_Request_ID_I, max_length=30, unique=True)),
                ('Company_Name', models.CharField(max_length=250)),
                ('City', models.CharField(blank=True, max_length=100, null=True)),
                ('Contact_Name', models.CharField(max_length=150)),
                ('Contact_Email', models.EmailField(max_length=254)),
                ('Phone_Number', models.CharField(max_length=20)),
                ('Product', models.CharField(blank=True, max_length=150, null=True)),
                ('Request_Source', models.CharField(max_length=100)),
                ('Demo_Mode', models.CharField(max_length=100)),
                ('Preferred_Demo_Date', models.DateField()),
                ('Preferred_Time_Slot', models.CharField(max_length=50)),
                ('Status', models.CharField(choices=[('New', 'New'), ('Scheduled', 'Scheduled'), ('Completed', 'Completed'), ('Converted', 'Converted'), ('Cancelled / No-show', 'Cancelled / No-show')], default='New', max_length=50)),
                ('Demo_Notes', models.TextField(blank=True, null=True)),
                ('Requested_On', models.DateTimeField(auto_now_add=True)),
                ('Updated_At', models.DateTimeField(auto_now=True)),
                ('Is_Active', models.BooleanField(blank=True, default=True, null=True)),
                ('Is_Deleted', models.BooleanField(blank=True, default=False, null=True)),
                ('Created_Date', models.DateTimeField(blank=True, default=django.utils.timezone.now, null=True)),
                ('Updated_Date', models.DateTimeField(blank=True, default=django.utils.timezone.now, null=True)),
                ('Assigned_Specialist', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='assigned_demo_requests', to=settings.AUTH_USER_MODEL)),
                ('Created_By', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='created_demo_request_set', to=settings.AUTH_USER_MODEL)),
                ('Organization_Id', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, to='CRMUserAdmin.userorganizationmaster')),
                ('Product_Id', models.ForeignKey(blank=True, db_column='Product_Id', null=True, on_delete=django.db.models.deletion.CASCADE, related_name='demo_requests', to='CRMSuperAdmin.productmaster')),
                ('Updated_By', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='updated_demo_request_set', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'db_table': 'Demo_Requests',
                'ordering': ['-id'],
            },
        ),
        migrations.CreateModel(
            name='Campaign',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('Campaign_ID', models.CharField(blank=True, default=CRMSuperAdmin.models.Campaign_ID_I, max_length=30, unique=True)),
                ('Campaign_Name', models.CharField(max_length=250)),
                ('Product', models.CharField(blank=True, max_length=150, null=True)),
                ('Objective', models.CharField(max_length=150)),
                ('Target_Audience', models.CharField(max_length=500)),
                ('Start_Date', models.DateField()),
                ('End_Date', models.DateField()),
                ('Budget', models.DecimalField(blank=True, decimal_places=2, max_digits=12, null=True, validators=[django.core.validators.MinValueValidator(0)])),
                ('Target_Leads', models.PositiveIntegerField(blank=True, default=0, null=True)),
                ('Channels', models.JSONField(default=list)),
                ('Status', models.CharField(choices=[('Draft', 'Draft'), ('Scheduled', 'Scheduled'), ('Running', 'Running'), ('Completed', 'Completed')], default='Draft', max_length=50)),
                ('Campaign_Notes', models.TextField(blank=True, null=True)),
                ('Created_At', models.DateTimeField(auto_now_add=True)),
                ('Updated_At', models.DateTimeField(auto_now=True)),
                ('Is_Active', models.BooleanField(blank=True, default=True, null=True)),
                ('Is_Deleted', models.BooleanField(blank=True, default=False, null=True)),
                ('Created_Date', models.DateTimeField(blank=True, default=django.utils.timezone.now, null=True)),
                ('Updated_Date', models.DateTimeField(blank=True, default=django.utils.timezone.now, null=True)),
                ('Created_By', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='created_campaign_set', to=settings.AUTH_USER_MODEL)),
                ('Organization_Id', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, to='CRMUserAdmin.userorganizationmaster')),
                ('Product_Id', models.ForeignKey(blank=True, db_column='Product_Id', null=True, on_delete=django.db.models.deletion.CASCADE, related_name='campaigns', to='CRMSuperAdmin.productmaster')),
                ('Updated_By', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='updated_campaign_set', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'db_table': 'Campaign_Management',
                'ordering': ['-id'],
            },
        ),
    ]
