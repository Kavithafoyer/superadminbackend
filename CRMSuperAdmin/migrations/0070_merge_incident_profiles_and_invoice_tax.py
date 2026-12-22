import CRMSuperAdmin.models
import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models


class CreateModelIfMissing(migrations.CreateModel):
    """Create the table only if it does not already exist in the target database."""

    def database_forwards(self, app_label, schema_editor, from_state, to_state):
        model = to_state.apps.get_model(app_label, self.name)
        existing_tables = set(schema_editor.connection.introspection.table_names())
        if model._meta.db_table not in existing_tables:
            super().database_forwards(app_label, schema_editor, from_state, to_state)


class Migration(migrations.Migration):
    dependencies = [
        ("CRMSuperAdmin", "0067_invoice_tax_masters"),
        ("CRMSuperAdmin", "0069_incident_affected_profiles"),
        ("CRMUserAdmin", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        CreateModelIfMissing(
            name="ProjectExtensionComponent",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("Extension_Id", models.CharField(default=CRMSuperAdmin.models.ProjectExtensionComponent_I, max_length=50, unique=True)),
                ("Project_Code", models.CharField(help_text="e.g. IT_CRM, EDUCATION_CRM, REALESTATE_CRM", max_length=100)),
                ("Component_Key", models.CharField(help_text="e.g. call-management, chat, ai-research, whatsapp", max_length=120)),
                ("Component_Name", models.CharField(max_length=250)),
                ("Category", models.CharField(blank=True, max_length=100, null=True)),
                ("Route_Path", models.CharField(blank=True, help_text="e.g. /call-management/call-lists, /chats", max_length=250, null=True)),
                ("Description", models.TextField(blank=True, null=True)),
                ("Publisher_Name", models.CharField(blank=True, default="Foyer CRM Core", max_length=150, null=True)),
                ("Icon_Url", models.TextField(blank=True, null=True)),
                ("Hero_Banner_Url", models.TextField(blank=True, null=True)),
                ("Tagline", models.CharField(blank=True, max_length=300, null=True)),
                ("Overview_Content", models.TextField(blank=True, null=True)),
                ("Whats_New", models.JSONField(blank=True, default=list)),
                ("Feature_Tags", models.JSONField(blank=True, default=list)),
                ("Screenshots", models.JSONField(blank=True, default=list)),
                ("Version", models.CharField(blank=True, default="v1.0.0", max_length=50, null=True)),
                ("Verified_Badge_Text", models.CharField(blank=True, default="Verified for CRM", max_length=150, null=True)),
                ("Support_Email", models.CharField(blank=True, default="support@foyertech.com", max_length=200, null=True)),
                ("Support_Url", models.CharField(blank=True, max_length=300, null=True)),
                ("Module_Requirements", models.JSONField(blank=True, default=list)),
                ("Data_Safety_Items", models.JSONField(blank=True, default=list)),
                ("Monthly_Price", models.DecimalField(decimal_places=2, default=0, max_digits=12)),
                ("Annual_Price", models.DecimalField(decimal_places=2, default=0, max_digits=12)),
                ("Annual_Free_Months", models.PositiveIntegerField(default=0)),
                ("Currency_Code", models.CharField(default="INR", max_length=10)),
                ("Tax_Percentage", models.DecimalField(decimal_places=2, default=18, max_digits=5)),
                ("Has_Offer", models.BooleanField(default=False)),
                ("Offer_Title", models.CharField(blank=True, max_length=150, null=True)),
                ("Offer_Type", models.CharField(choices=[("NONE", "None"), ("PERCENTAGE", "Percentage"), ("FLAT", "Flat"), ("FREE_MONTHS", "Free Months")], default="NONE", max_length=30)),
                ("Offer_Discount_Percentage", models.DecimalField(decimal_places=2, default=0, max_digits=5)),
                ("Offer_Discount_Amount", models.DecimalField(decimal_places=2, default=0, max_digits=12)),
                ("Offer_Valid_From", models.DateField(blank=True, null=True)),
                ("Offer_Valid_Until", models.DateField(blank=True, null=True)),
                ("Is_Active", models.BooleanField(default=True)),
                ("Is_Deleted", models.BooleanField(default=False)),
                ("Created_Date", models.DateTimeField(default=django.utils.timezone.now)),
                ("Updated_Date", models.DateTimeField(default=django.utils.timezone.now)),
                ("Created_By", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="created_project_extensions", to=settings.AUTH_USER_MODEL)),
                ("Product_Id", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="extension_components", to="CRMSuperAdmin.productmaster")),
                ("Updated_By", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="updated_project_extensions", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "db_table": "ProjectExtensionComponent",
                "ordering": ["-id"],
            },
        ),
        CreateModelIfMissing(
            name="CommunicationTemplate",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("Template_Id", models.CharField(default=CRMSuperAdmin.models.CommunicationTemplate_I, max_length=50, unique=True)),
                ("Template_Name", models.CharField(max_length=200)),
                ("Channel", models.CharField(choices=[("Email", "Email"), ("WhatsApp", "WhatsApp")], default="Email", max_length=20)),
                ("Category", models.CharField(blank=True, max_length=100, null=True)),
                ("Subject", models.CharField(blank=True, max_length=300, null=True)),
                ("Body_Template", models.TextField()),
                ("Html_Enabled", models.BooleanField(blank=True, default=True, null=True)),
                ("Approval_Status", models.CharField(choices=[("Pending", "Pending"), ("Approved", "Approved"), ("Rejected", "Rejected")], default="Approved", max_length=20)),
                ("Provider_Template_Id", models.CharField(blank=True, max_length=150, null=True)),
                ("Status", models.CharField(choices=[("Active", "Active"), ("Inactive", "Inactive")], default="Active", max_length=20)),
                ("Is_Active", models.BooleanField(blank=True, default=True, null=True)),
                ("Is_Deleted", models.BooleanField(blank=True, default=False, null=True)),
                ("Created_Date", models.DateTimeField(blank=True, default=django.utils.timezone.now, null=True)),
                ("Updated_Date", models.DateTimeField(blank=True, default=django.utils.timezone.now, null=True)),
                ("Created_By", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="created_comm_template_set", to=settings.AUTH_USER_MODEL)),
                ("Organization_Id", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="communication_templates", to="CRMUserAdmin.userorganizationmaster")),
                ("Updated_By", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="updated_comm_template_set", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "db_table": "CommunicationTemplate",
                "ordering": ["-id"],
            },
        ),
    ]
