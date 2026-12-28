from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('CRMSuperAdmin', '0075_campaign_leads'),
        ('CRMSuperAdmin', '0072_jobalert_jobexecutionhistory_and_more'),
    ]

    operations = [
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
