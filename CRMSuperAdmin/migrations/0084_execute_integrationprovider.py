from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [('CRMSuperAdmin', '0083_kb_enterprise_workflow')]
    operations = [
        migrations.AlterModelOptions(
            name='integrationprovider',
            options={'ordering': ['-id'], 'permissions': [
                ('execute_integrationprovider', 'Can execute integrations'),
            ]},
        ),
    ]
