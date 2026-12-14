from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('CRMSuperAdmin', '0061_remove_referraltracking_unwanted_fields'),
    ]

    operations = [
        migrations.AddField(
            model_name='deal',
            name='Contact_Email',
            field=models.EmailField(blank=True, max_length=254, null=True),
        ),
    ]
