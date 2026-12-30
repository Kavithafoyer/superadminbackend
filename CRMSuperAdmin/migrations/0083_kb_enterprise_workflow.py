from django.db import migrations, models


def backfill_kb_statuses(apps, schema_editor):
    Version = apps.get_model('CRMSuperAdmin', 'KnowledgeBaseVersion')
    for v in Version.objects.all():
        st = (v.Status or 'Draft').strip()
        if st == 'Published':
            v.Approval_Status = 'Approved'
            v.Publication_Status = 'Published'
        elif st in ('Retired', 'Superseded'):
            v.Approval_Status = 'Approved'
            v.Publication_Status = 'Superseded'
        elif st == 'Archived':
            v.Approval_Status = 'Approved'
            v.Publication_Status = 'Archived'
        elif st in ('Pending Approval', 'Approved', 'Rejected', 'Changes Requested'):
            v.Approval_Status = st
            v.Publication_Status = 'Unpublished'
        else:
            v.Approval_Status = 'Draft'
            v.Publication_Status = 'Unpublished'
        v.save(update_fields=['Approval_Status', 'Publication_Status'])


class Migration(migrations.Migration):

    dependencies = [
        ('CRMSuperAdmin', '0082_account_tax_numbers'),
    ]

    operations = [
        migrations.AddField(
            model_name='knowledgebasecontenttype',
            name='Approval_Required',
            field=models.BooleanField(default=True),
        ),
        migrations.AddField(
            model_name='knowledgebaseversion',
            name='Approval_Status',
            field=models.CharField(blank=True, default='Draft', max_length=30, null=True),
        ),
        migrations.AddField(
            model_name='knowledgebaseversion',
            name='Publication_Status',
            field=models.CharField(blank=True, default='Unpublished', max_length=30, null=True),
        ),
        migrations.RunPython(backfill_kb_statuses, migrations.RunPython.noop),
    ]
