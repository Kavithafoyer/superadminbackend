import CRMSuperAdmin.models
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone


class Migration(migrations.Migration):

    dependencies = [
        ('CRMSuperAdmin', '0070_merge_incident_profiles_and_invoice_tax'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        # Restore the legacy table definition to migration state without recreating it.
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.CreateModel(
                    name='ProjectExtensionComponent',
                    fields=[
                        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                        ('Extension_Id', models.CharField(default=CRMSuperAdmin.models.ProjectExtensionComponent_I, max_length=50, unique=True)),
                        ('Product_Id', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='extension_components', to='CRMSuperAdmin.productmaster')),
                        ('Project_Code', models.CharField(help_text='e.g. IT_CRM, EDUCATION_CRM, REALESTATE_CRM', max_length=100)),
                        ('Component_Key', models.CharField(help_text='e.g. call-management, chat, ai-research, whatsapp', max_length=120)),
                        ('Component_Name', models.CharField(max_length=250)),
                        ('Category', models.CharField(blank=True, max_length=100, null=True)),
                        ('Route_Path', models.CharField(blank=True, help_text='e.g. /call-management/call-lists, /chats', max_length=250, null=True)),
                        ('Description', models.TextField(blank=True, null=True)),
                        ('Publisher_Name', models.CharField(blank=True, default='Foyer CRM Core', max_length=150, null=True)),
                        ('Icon_Url', models.TextField(blank=True, null=True)),
                        ('Hero_Banner_Url', models.TextField(blank=True, null=True)),
                        ('Tagline', models.CharField(blank=True, max_length=300, null=True)),
                        ('Overview_Content', models.TextField(blank=True, null=True)),
                        ('Whats_New', models.JSONField(blank=True, default=list)),
                        ('Feature_Tags', models.JSONField(blank=True, default=list)),
                        ('Screenshots', models.JSONField(blank=True, default=list)),
                        ('Version', models.CharField(blank=True, default='v1.0.0', max_length=50, null=True)),
                        ('Verified_Badge_Text', models.CharField(blank=True, default='Verified for CRM', max_length=150, null=True)),
                        ('Support_Email', models.CharField(blank=True, default='support@foyertech.com', max_length=200, null=True)),
                        ('Support_Url', models.CharField(blank=True, max_length=300, null=True)),
                        ('Module_Requirements', models.JSONField(blank=True, default=list)),
                        ('Data_Safety_Items', models.JSONField(blank=True, default=list)),
                        ('Monthly_Price', models.DecimalField(decimal_places=2, default=0, max_digits=12)),
                        ('Annual_Price', models.DecimalField(decimal_places=2, default=0, max_digits=12)),
                        ('Annual_Free_Months', models.PositiveIntegerField(default=0)),
                        ('Currency_Code', models.CharField(default='INR', max_length=10)),
                        ('Tax_Percentage', models.DecimalField(decimal_places=2, default=18, max_digits=5)),
                        ('Has_Offer', models.BooleanField(default=False)),
                        ('Offer_Title', models.CharField(blank=True, max_length=150, null=True)),
                        ('Offer_Type', models.CharField(choices=[('NONE', 'None'), ('PERCENTAGE', 'Percentage'), ('FLAT', 'Flat'), ('FREE_MONTHS', 'Free Months')], default='NONE', max_length=30)),
                        ('Offer_Discount_Percentage', models.DecimalField(decimal_places=2, default=0, max_digits=5)),
                        ('Offer_Discount_Amount', models.DecimalField(decimal_places=2, default=0, max_digits=12)),
                        ('Offer_Valid_From', models.DateField(blank=True, null=True)),
                        ('Offer_Valid_Until', models.DateField(blank=True, null=True)),
                        ('Is_Active', models.BooleanField(default=True)),
                        ('Is_Deleted', models.BooleanField(default=False)),
                        ('Created_By', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='created_project_extensions', to=settings.AUTH_USER_MODEL)),
                        ('Created_Date', models.DateTimeField(default=django.utils.timezone.now)),
                        ('Updated_By', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='updated_project_extensions', to=settings.AUTH_USER_MODEL)),
                        ('Updated_Date', models.DateTimeField(default=django.utils.timezone.now)),
                    ],
                    options={
                        'db_table': 'ProjectExtensionComponent',
                        'ordering': ['-id'],
                        'constraints': [models.UniqueConstraint(condition=models.Q(('Is_Deleted', False)), fields=('Project_Code', 'Component_Key'), name='unique_active_project_component_key')],
                        'indexes': [],
                    },
                ),
            ],
        ),
        migrations.AddField(
            model_name='projectextensioncomponent',
            name='Is_Free',
            field=models.BooleanField(default=False),
        ),
    ]
