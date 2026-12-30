from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('CRMSuperAdmin', '0076_campaign_templates'),
    ]

    operations = [
        migrations.AddField(
            model_name='campaign',
            name='Mail_Sent',
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name='partnerrecruitmentcampaign',
            name='Mail_Sent',
            field=models.BooleanField(default=False),
        ),
    ]
