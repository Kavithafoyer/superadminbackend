import CRMSuperAdmin.models
import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone


class Migration(migrations.Migration):

    dependencies = [
        ('CRMSuperAdmin', '0075_campaign_leads'),
        ('CRMUserAdmin', '0002_initial'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
<<<<<<< HEAD
        migrations.CreateModel(
            name='CommunicationTemplate',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('Template_Id', models.CharField(max_length=50, unique=True)),
                ('Template_Name', models.CharField(max_length=200)),
                ('Channel', models.CharField(default='Email', max_length=20)),
                ('Category', models.CharField(blank=True, default='Promotional', max_length=100, null=True)),
                ('Subject', models.CharField(blank=True, max_length=300, null=True)),
                ('Body_Template', models.TextField()),
                ('Html_Enabled', models.BooleanField(blank=True, default=True, null=True)),
                ('Approval_Status', models.CharField(default='Approved', max_length=20)),
                ('Provider_Template_Id', models.CharField(blank=True, max_length=150, null=True)),
                ('Status', models.CharField(default='Active', max_length=20)),
                ('Is_Active', models.BooleanField(blank=True, default=True, null=True)),
                ('Is_Deleted', models.BooleanField(blank=True, default=False, null=True)),
                ('Created_Date', models.DateTimeField(blank=True, default=django.utils.timezone.now, null=True)),
                ('Updated_Date', models.DateTimeField(blank=True, default=django.utils.timezone.now, null=True)),
                ('Organization_Id', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='communication_templates', to='CRMUserAdmin.userorganizationmaster')),
                ('Created_By', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='created_comm_template_set', to=settings.AUTH_USER_MODEL)),
                ('Updated_By', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='updated_comm_template_set', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'db_table': 'CommunicationTemplate',
                'ordering': ['-id'],
            },
=======
        # Restore the legacy table definition to migration state without recreating it.
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.CreateModel(
                    name='CommunicationTemplate',
                    fields=[
                        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                        ('Template_Id', models.CharField(default=CRMSuperAdmin.models.CommunicationTemplate_I, max_length=50, unique=True)),
                        ('Organization_Id', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='communication_templates', to='CRMUserAdmin.userorganizationmaster')),
                        ('Template_Name', models.CharField(max_length=200)),
                        ('Channel', models.CharField(choices=[('Email', 'Email'), ('WhatsApp', 'WhatsApp'), ('Instagram', 'Instagram'), ('Facebook', 'Facebook'), ('LinkedIn', 'LinkedIn'), ('YouTube', 'YouTube')], default='Email', max_length=20)),
                        ('Category', models.CharField(blank=True, default='Promotional', max_length=100, null=True)),
                        ('Subject', models.CharField(blank=True, max_length=300, null=True)),
                        ('Body_Template', models.TextField()),
                        ('Html_Enabled', models.BooleanField(blank=True, default=True, null=True)),
                        ('Approval_Status', models.CharField(choices=[('Pending', 'Pending'), ('Approved', 'Approved'), ('Rejected', 'Rejected')], default='Approved', max_length=20)),
                        ('Provider_Template_Id', models.CharField(blank=True, max_length=150, null=True)),
                        ('Status', models.CharField(choices=[('Active', 'Active'), ('Inactive', 'Inactive'), ('Draft', 'Draft')], default='Active', max_length=20)),
                        ('Is_Active', models.BooleanField(blank=True, default=True, null=True)),
                        ('Is_Deleted', models.BooleanField(blank=True, default=False, null=True)),
                        ('Created_By', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='created_comm_template_set', to=settings.AUTH_USER_MODEL)),
                        ('Created_Date', models.DateTimeField(blank=True, default=django.utils.timezone.now, null=True)),
                        ('Updated_By', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='updated_comm_template_set', to=settings.AUTH_USER_MODEL)),
                        ('Updated_Date', models.DateTimeField(blank=True, default=django.utils.timezone.now, null=True)),
                    ],
                    options={
                        'db_table': 'CommunicationTemplate',
                        'ordering': ['-id'],
                        'indexes': [],
                        'constraints': [],
                    },
                ),
            ],
>>>>>>> 89c158b8dec54565a9695fc561af38e1887fc49c
        ),
        migrations.AddField(
            model_name='campaign',
            name='Channel_Templates',
            field=models.JSONField(blank=True, default=dict),
        ),
        migrations.AddField(
            model_name='partnerrecruitmentcampaign',
            name='Channel_Templates',
            field=models.JSONField(blank=True, default=dict),
        ),
        migrations.AddField(
            model_name='communicationtemplate',
            name='Module',
            field=models.CharField(
                choices=[
                    ('campaign', 'Campaign Management'),
                    ('partner_recruitment', 'Partner Recruitment'),
                    ('communication', 'Communication'),
                ],
                db_index=True,
                default='communication',
                max_length=40,
            ),
        ),
        migrations.AddField(
            model_name='communicationtemplate',
            name='Dynamic_Variables',
            field=models.JSONField(blank=True, default=list),
        ),
        migrations.AddField(
            model_name='communicationtemplate',
            name='Media_Attachments',
            field=models.JSONField(blank=True, default=list),
        ),
        migrations.AddField(
            model_name='communicationtemplate',
            name='CTA_Label',
            field=models.CharField(blank=True, default='', max_length=120),
        ),
        migrations.AddField(
            model_name='communicationtemplate',
            name='CTA_Url',
            field=models.CharField(blank=True, default='', max_length=500),
        ),
        migrations.AddField(
            model_name='communicationtemplate',
            name='Channel_Metadata',
            field=models.JSONField(blank=True, default=dict),
        ),
        migrations.AlterField(
            model_name='communicationtemplate',
            name='Channel',
            field=models.CharField(
                choices=[
                    ('Email', 'Email'),
                    ('WhatsApp', 'WhatsApp'),
                    ('Instagram', 'Instagram'),
                    ('Facebook', 'Facebook'),
                    ('LinkedIn', 'LinkedIn'),
                    ('YouTube', 'YouTube'),
                ],
                default='Email',
                max_length=20,
            ),
        ),
        migrations.AlterField(
            model_name='communicationtemplate',
            name='Category',
            field=models.CharField(blank=True, default='Promotional', max_length=100, null=True),
        ),
    ]
