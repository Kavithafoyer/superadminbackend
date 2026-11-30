from django.db import models
from django.utils import timezone
from django.conf import settings


# ==============================================================================
# 0. EXISTING CORE MODELS (MIGRATED FROM CRMSUPERADMIN)
# ==============================================================================

class InstanceRequest(models.Model):
    """
    Model representing tenant instance creation requests submitted by customers or sales reps.
    """
    Organization_Id = models.ForeignKey(
        'CRMUserAdmin.Userorganizationmaster',
        on_delete=models.CASCADE,
        related_name='instance_requests'
    )
    Subscription_Id = models.ForeignKey(
        'CRMSuperAdmin.Subscriptions',
        on_delete=models.CASCADE,
        related_name='instance_requests'
    )
    Product_Id = models.ForeignKey(
        'CRMSuperAdmin.ProductMaster',
        on_delete=models.CASCADE,
        blank=True,
        null=True,
        db_column='Product_Id',
        related_name='tenant_instance_requests'
    )
    Invoice_Id = models.ForeignKey(
        'CRMSuperAdmin.Invoice',
        on_delete=models.CASCADE,
        related_name='instance_requests'
    )
    Invoice_No = models.CharField(max_length=1000, null=True, blank=True)
    RequestId = models.CharField(max_length=20, unique=True)
    SubscriptionId = models.CharField(max_length=30)
    PlanName = models.CharField(max_length=50)
    plan_id = models.ForeignKey(
        'CRMSuperAdmin.Plan',
        on_delete=models.CASCADE,
        related_name='instance_requests'
    )
    RequestDate = models.DateField(default=timezone.now)
    UserId = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='instance_requests_user'
    )
    CustomerName = models.CharField(max_length=50)
    InstanceName = models.CharField(max_length=50)
    URLName = models.CharField(max_length=250)
    Noofusers = models.IntegerField()
    Paidamount = models.IntegerField()
    InstanceCreatedFlag = models.BooleanField(default=False)
    InstCreatedDate = models.DateField(default=timezone.now)
    Is_Deleted = models.BooleanField(default=False)
    Created_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='created_Instancerequest_SAi1'
    )
    Created_Date = models.DateTimeField(default=timezone.now)
    Updated_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='updated_Instancerequest_SA1'
    )
    Updated_Date = models.DateTimeField(default=timezone.now)

    @property
    def Product(self):
        return self.Product_Id

    def __str__(self):
        return f"{self.RequestId} - {self.CustomerName} ({self.InstanceName})"

    class Meta:
        db_table = 'InstanceRequest'
        ordering = ['-id']
        verbose_name = 'Instance Request'
        verbose_name_plural = 'Instance Requests'


class Instance_Creation(models.Model):
    """
    Model representing provisioned multi-tenant instances (databases, subdomains, schema, status).
    """
    PRODUCT_CHOICES = (
        ("education", "Education CRM"),
        ("retail", "Retail CRM"),
        ("it", "IT CRM"),
    )
    STATUS_CHOICES = (
        ("active", "Active"),
        ("inactive", "Inactive"),
        ("suspended", "Suspended"),
    )

    Instance_Request_No = models.CharField(max_length=255, unique=True)
    Customer_Name = models.CharField(max_length=100000)
    Subscription_Id = models.ForeignKey(
        'CRMSuperAdmin.Subscriptions',
        on_delete=models.CASCADE,
        unique=True,
        related_name='instance_creation'
    )
    Product_Id = models.ForeignKey(
        'CRMSuperAdmin.ProductMaster',
        on_delete=models.CASCADE,
        blank=True,
        null=True,
        db_column='Product_Id',
        related_name='tenant_instance_creations'
    )
    Tenent_Id = models.IntegerField(default=0)
    product_type = models.CharField(max_length=100, blank=True, null=True)
    Customer_Id = models.ForeignKey(
        'CRMSuperAdmin.Account',
        on_delete=models.CASCADE,
        related_name='instance_creations'
    )
    Domain_Name = models.CharField(max_length=1000)
    Database_Name = models.CharField(max_length=1000)
    Create_Schema = models.CharField(max_length=100, blank=True, null=True)
    Customer_Email = models.CharField(max_length=100, blank=True, null=True)
    Create_Application = models.CharField(max_length=100, blank=True, null=True)
    Created_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='Instance_Creation_Created_SAi1'
    )
    Created_Date = models.DateTimeField(default=timezone.now)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="active")
    application = models.ForeignKey(
        'tenant_management.TenantApplication',
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name='instance_creations'
    )
    Updated_By = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='Instance_Creation_Updated_SAi1'
    )
    Updated_Date = models.DateTimeField(default=timezone.now)
    Is_Deleted = models.BooleanField(default=False)

    @property
    def Product(self):
        return self.Product_Id

    def __str__(self):
        return f"{self.Instance_Request_No} - {self.Customer_Name} ({self.Domain_Name})"

    class Meta:
        db_table = "Instance_CreationUserAdmin"
        ordering = ['-id']
        verbose_name = 'Tenant Instance'
        verbose_name_plural = 'Tenant Instances'


# ==============================================================================
# 1. TENANT APPLICATION (Review -> Approve)
# ==============================================================================

class TenantApplication(models.Model):
    """
    Step 1 in Tenant Lifecycle: Initial application submitted for review and approval.
    """
    STATUS_CHOICES = (
        ('Pending', 'Pending'),
        ('Approved', 'Approved'),
        ('Rejected', 'Rejected'),
    )
    PRODUCT_ICON_CHOICES = (
        ('education', 'Education'),
        ('it', 'IT'),
        ('retail', 'Retail'),
        ('real-estate', 'Real Estate'),
        ('people', 'People (HRMS)'),
    )

    application_no = models.CharField(max_length=50, unique=True, db_index=True)
    organization_name = models.CharField(max_length=255)
    contact_person = models.CharField(max_length=255)
    email = models.EmailField(max_length=255)
    mobile = models.CharField(max_length=50)
    product_name = models.CharField(max_length=100, default='Education')
    product_icon = models.CharField(max_length=50, choices=PRODUCT_ICON_CHOICES, default='education')
    product = models.ForeignKey(
        'CRMSuperAdmin.ProductMaster',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='tenant_applications'
    )
    plan_name = models.CharField(max_length=100, default='Standard')
    plan = models.ForeignKey(
        'CRMSuperAdmin.Plan',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='tenant_applications'
    )
    expected_users = models.IntegerField(default=10)
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='Pending')
    review_notes = models.TextField(blank=True, null=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviewed_tenant_applications'
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    instance_request = models.ForeignKey(
        InstanceRequest,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='tenant_applications'
    )

    # Billing, Invoice & Sales integration fields (unified from InstanceRequest)
    subscription = models.ForeignKey(
        'CRMSuperAdmin.Subscriptions',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='tenant_applications'
    )
    organization = models.ForeignKey(
        'CRMUserAdmin.Userorganizationmaster',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='tenant_applications'
    )
    invoice = models.ForeignKey(
        'CRMSuperAdmin.Invoice',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='tenant_applications'
    )
    invoice_no = models.CharField(max_length=255, null=True, blank=True)
    paid_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0.00)
    instance_name = models.CharField(max_length=100, blank=True, null=True)
    url_name = models.CharField(max_length=255, blank=True, null=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_tenant_applications'
    )
    is_instance_created = models.BooleanField(default=False)
    instance_created_at = models.DateTimeField(null=True, blank=True)

    is_deleted = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    # Backward-compatible property getters for code expecting InstanceRequest attributes
    @property
    def RequestId(self):
        return self.application_no

    @property
    def CustomerName(self):
        return self.organization_name

    @property
    def InstanceName(self):
        return self.instance_name or self.organization_name

    @property
    def URLName(self):
        return self.url_name or f"{self.organization_name.lower().replace(' ', '')}.pegatto.com"

    @property
    def PlanName(self):
        return self.plan_name

    @property
    def Noofusers(self):
        return self.expected_users

    @property
    def Paidamount(self):
        return int(self.paid_amount)

    @property
    def InstanceCreatedFlag(self):
        return self.is_instance_created

    def __str__(self):
        return f"{self.application_no} - {self.organization_name} ({self.status})"

    class Meta:
        db_table = 'tenant_application'
        ordering = ['-created_at']
        verbose_name = 'Tenant Application'
        verbose_name_plural = 'Tenant Applications'


# ==============================================================================
# 2. TENANT ONBOARDING (Provision -> Configure -> Activate)
# ==============================================================================

class TenantOnboardingPipeline(models.Model):
    """
    Step 2 in Tenant Lifecycle: End-to-end automated and guided provisioning pipeline.
    """
    STEP_CHOICES = (
        ('Subdomain Creation', 'Subdomain Creation'),
        ('Database Creation', 'Database Creation'),
        ('Migration & Setup', 'Migration & Setup'),
        ('Go-Live', 'Go-Live'),
        ('Registration', 'Registration'),
        ('Verification', 'Verification'),
        ('Approval', 'Approval'),
        ('Tenant Setup', 'Tenant Setup (Provisioning)'),
        ('Onboarding', 'Onboarding & Training'),
    )
    PROVISIONING_STATUS_CHOICES = (
        ('Pending', 'Pending'),
        ('Provisioning', 'Provisioning'),
        ('Configuring', 'Configuring'),
        ('Ready to Activate', 'Ready to Activate'),
        ('Activated', 'Activated'),
        ('Failed', 'Failed'),
    )

    tenant_name = models.CharField(max_length=255)
    application = models.ForeignKey(
        TenantApplication,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='onboarding_pipelines'
    )
    instance_request = models.ForeignKey(
        InstanceRequest,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='onboarding_pipelines'
    )
    instance_creation = models.ForeignKey(
        Instance_Creation,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='onboarding_pipelines'
    )
    current_step = models.CharField(max_length=50, choices=STEP_CHOICES, default='Subdomain Creation')
    step_progress = models.IntegerField(default=25) # Percentage 0-100
    provisioning_status = models.CharField(max_length=50, choices=PROVISIONING_STATUS_CHOICES, default='Configuring')
    checklist_data = models.JSONField(default=dict, blank=True)

    # Step-by-step tenant provisioning data
    subdomain = models.CharField(max_length=255, blank=True, null=True)
    custom_domain = models.CharField(max_length=255, blank=True, null=True)
    database_name = models.CharField(max_length=255, blank=True, null=True)
    database_engine = models.CharField(max_length=100, default='PostgreSQL')
    admin_email = models.EmailField(max_length=255, blank=True, null=True)
    admin_username = models.CharField(max_length=150, blank=True, null=True)
    product_name = models.CharField(max_length=100, default='Education')
    plan_name = models.CharField(max_length=100, default='Standard')
    migration_status = models.CharField(max_length=50, default='Pending') # Pending, In Progress, Completed

    assigned_lead = models.CharField(max_length=255, blank=True, null=True)
    target_go_live_date = models.DateField(null=True, blank=True)
    activated_at = models.DateTimeField(null=True, blank=True)
    error_message = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.tenant_name} - {self.current_step} ({self.provisioning_status})"

    class Meta:
        db_table = 'tenant_onboarding_pipeline'
        ordering = ['-created_at']
        verbose_name = 'Tenant Onboarding Pipeline'
        verbose_name_plural = 'Tenant Onboarding Pipelines'


# ==============================================================================
# 3. ALL TENANTS (Manage Tenant Profile and Lifecycle)
# ==============================================================================

class TenantLifecycleProfile(models.Model):
    """
    Step 3 in Tenant Lifecycle: Rich lifecycle profile, stage tracking, and contact details.
    """
    STATUS_CHOICES = (
        ('Active', 'Active'),
        ('Onboarding', 'Onboarding'),
        ('Trial', 'Trial'),
        ('Suspended', 'Suspended'),
        ('Terminated', 'Terminated'),
    )
    PRODUCT_ICON_CHOICES = (
        ('education', 'Education'),
        ('it', 'IT'),
        ('retail', 'Retail'),
        ('real-estate', 'Real Estate'),
        ('people', 'People'),
    )

    instance = models.OneToOneField(
        Instance_Creation,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='lifecycle_profile'
    )
    application = models.ForeignKey(
        TenantApplication,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='lifecycle_profiles'
    )
    onboarding = models.ForeignKey(
        'TenantOnboardingPipeline',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='lifecycle_profiles'
    )
    subdomain = models.CharField(max_length=255, blank=True, null=True)
    database_name = models.CharField(max_length=255, blank=True, null=True)

    tenant_code = models.CharField(max_length=100, unique=True, db_index=True)
    tenant_name = models.CharField(max_length=255)
    product_name = models.CharField(max_length=100, default='Education')
    product_icon = models.CharField(max_length=50, choices=PRODUCT_ICON_CHOICES, default='education')
    plan_name = models.CharField(max_length=100, default='Standard')
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='Active')
    since_date = models.DateField(default=timezone.now)
    next_renewal_date = models.DateField(null=True, blank=True)
    lifecycle_stage = models.IntegerField(default=1) # 1 to 4 dots
    primary_contact_name = models.CharField(max_length=255, blank=True, null=True)
    primary_contact_email = models.EmailField(max_length=255, blank=True, null=True)
    primary_contact_phone = models.CharField(max_length=50, blank=True, null=True)
    maintenance_mode = models.BooleanField(default=False)
    custom_settings = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.tenant_code} - {self.tenant_name} ({self.status})"

    class Meta:
        db_table = 'tenant_lifecycle_profile'
        ordering = ['-since_date']
        verbose_name = 'Tenant Lifecycle Profile'
        verbose_name_plural = 'Tenant Lifecycle Profiles'


# ==============================================================================
# 4. TENANT HEALTH & USAGE (Monitor and Maintain Tenant)
# ==============================================================================

class TenantResourceQuota(models.Model):
    """
    Step 4 in Tenant Lifecycle: Resource quotas, limits, current usage, and health telemetry.
    """
    STATUS_CHOICES = (
        ('Normal', 'Normal'),
        ('Near Limit', 'Near Limit'),
        ('Exceeded', 'Exceeded'),
    )
    ICON_CHOICES = (
        ('users', 'Users'),
        ('students', 'Students'),
        ('storage', 'Storage'),
        ('api', 'API Calls'),
        ('addons', 'Add-ons'),
        ('modules', 'Custom Modules'),
    )

    tenant = models.ForeignKey(
        TenantLifecycleProfile,
        on_delete=models.CASCADE,
        related_name='quotas',
        null=True,
        blank=True
    )
    instance = models.ForeignKey(
        Instance_Creation,
        on_delete=models.CASCADE,
        related_name='quotas',
        null=True,
        blank=True
    )
    resource = models.CharField(max_length=100) # e.g. 'Users', 'Students', 'Storage'
    icon_type = models.CharField(max_length=50, choices=ICON_CHOICES, default='users')
    plan_limit = models.CharField(max_length=100) # '150', '3,000', '200 GB'
    current_usage = models.CharField(max_length=100) # '142', '2,436', '180 GB'
    percent_used = models.IntegerField(default=0)
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='Normal')
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.resource}: {self.current_usage}/{self.plan_limit} ({self.status})"

    class Meta:
        db_table = 'tenant_resource_quota'
        ordering = ['id']
        verbose_name = 'Tenant Resource Quota'
        verbose_name_plural = 'Tenant Resource Quotas'


class TenantSuspensionRecord(models.Model):
    """
    Step 4 in Tenant Lifecycle: Track tenant suspensions, overdue issues, and reactivation history.
    """
    STATUS_CHOICES = (
        ('Active', 'Active'),
        ('Suspended', 'Suspended'),
    )

    tenant = models.ForeignKey(
        TenantLifecycleProfile,
        on_delete=models.CASCADE,
        related_name='suspensions',
        null=True,
        blank=True
    )
    tenant_name = models.CharField(max_length=255)
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='Suspended')
    suspension_reason = models.TextField(blank=True, null=True)
    suspended_on = models.DateField(null=True, blank=True)
    reactivated_on = models.DateField(null=True, blank=True)
    action_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )
    created_at = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return f"{self.tenant_name} - {self.status} ({self.suspended_on})"

    class Meta:
        db_table = 'tenant_suspension_record'
        ordering = ['-created_at']
        verbose_name = 'Tenant Suspension Record'
        verbose_name_plural = 'Tenant Suspension Records'


# ==============================================================================
# 5. TENANT DATA EXPORT & DELETION (Export or Securely Close Tenant)
# ==============================================================================

class TenantExportDeletionJob(models.Model):
    """
    Step 5 in Tenant Lifecycle: Jobs for data export, soft deletion, and permanent tenant purge.
    """
    ACTION_CHOICES = (
        ('Export', 'Export'),
        ('Deletion', 'Deletion'),
    )
    STATUS_CHOICES = (
        ('Pending', 'Pending'),
        ('Processing', 'Processing'),
        ('Completed', 'Completed'),
        ('Failed', 'Failed'),
    )
    FORMAT_CHOICES = (
        ('ZIP', 'ZIP Archive'),
        ('JSON', 'JSON Data Dump'),
        ('CSV', 'CSV Files'),
    )

    job_id = models.CharField(max_length=50, unique=True, db_index=True, blank=True, null=True)
    tenant_name = models.CharField(max_length=255)
    tenant = models.ForeignKey(
        TenantLifecycleProfile,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='export_deletion_jobs'
    )
    action = models.CharField(max_length=30, choices=ACTION_CHOICES)
    data_scope = models.CharField(max_length=255) # e.g. 'All Data (1.9 GB)', 'All Tenant Data'
    file_format = models.CharField(max_length=20, choices=FORMAT_CHOICES, default='ZIP')
    file_size = models.CharField(max_length=50, blank=True, null=True)
    file_url = models.CharField(max_length=1000, blank=True, null=True)
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='Completed')
    initiated_by = models.CharField(max_length=255, default='Super Admin')
    initiated_by_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )
    reason = models.TextField(blank=True, null=True)
    deletion_type = models.CharField(max_length=50, blank=True, null=True) # 'Soft Delete', 'Permanent Purge'
    scheduled_purge_date = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return f"{self.action} - {self.tenant_name} ({self.status})"

    class Meta:
        db_table = 'tenant_export_deletion_job'
        ordering = ['-created_at']
        verbose_name = 'Tenant Export & Deletion Job'
        verbose_name_plural = 'Tenant Export & Deletion Jobs'


class TenantRetentionSettingModel(models.Model):
    """
    Step 5 in Tenant Lifecycle: Data retention period and post-retention policy per tenant.
    """
    ACTION_CHOICES = (
        ('Permanent Deletion', 'Permanent Deletion'),
        ('Archive & Delete', 'Archive & Delete'),
    )

    tenant_name = models.CharField(max_length=255)
    tenant = models.ForeignKey(
        TenantLifecycleProfile,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='retention_settings'
    )
    data_retention = models.CharField(max_length=50, default='5 Years')
    post_retention_action = models.CharField(max_length=50, choices=ACTION_CHOICES, default='Permanent Deletion')
    status = models.CharField(max_length=20, default='Active')
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.tenant_name} - {self.data_retention} ({self.post_retention_action})"

    class Meta:
        db_table = 'tenant_retention_setting'
        ordering = ['tenant_name']
        verbose_name = 'Tenant Retention Setting'
        verbose_name_plural = 'Tenant Retention Settings'


class TenantPolicyVersion(models.Model):
    """
    Step 5 in Tenant Lifecycle: Retention and compliance policy change audit versioning.
    """
    STATUS_CHOICES = (
        ('Current', 'Current'),
        ('Published', 'Published'),
        ('Archived', 'Archived'),
    )

    version = models.CharField(max_length=20)
    description = models.TextField()
    updated_by = models.CharField(max_length=255)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Current')
    created_at = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return f"{self.version} - {self.status}"

    class Meta:
        db_table = 'tenant_policy_version'
        ordering = ['-created_at']
        verbose_name = 'Tenant Policy Version'
        verbose_name_plural = 'Tenant Policy Versions'
