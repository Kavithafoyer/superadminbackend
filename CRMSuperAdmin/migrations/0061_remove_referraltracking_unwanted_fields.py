from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('CRMSuperAdmin', '0060_alter_accounthistory_updated_time_and_more'),
    ]

    operations = [
        migrations.RemoveField(model_name='referraltracking', name='Assigned_To'),
        migrations.RemoveField(model_name='referraltracking', name='City'),
        migrations.RemoveField(model_name='referraltracking', name='Converted_Date'),
        migrations.RemoveField(model_name='referraltracking', name='Customer_Id'),
        migrations.RemoveField(model_name='referraltracking', name='Deal_Id'),
        migrations.RemoveField(model_name='referraltracking', name='Lead_Id'),
        migrations.RemoveField(model_name='referraltracking', name='Partner_Id'),
        migrations.RemoveField(model_name='referraltracking', name='Payout_Date'),
        migrations.RemoveField(model_name='referraltracking', name='Referral_Code'),
        migrations.RemoveField(model_name='referraltracking', name='Referrer_Account_Id'),
        migrations.RemoveField(model_name='referraltracking', name='Referrer_Email'),
        migrations.RemoveField(model_name='referraltracking', name='Referrer_Phone'),
        migrations.RemoveField(model_name='referraltracking', name='Reward_Status'),
        migrations.RemoveField(model_name='referraltracking', name='Reward_Type'),
    ]
