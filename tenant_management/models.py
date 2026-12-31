from django.db import models
from django.utils import timezone
from django.conf import settings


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

    # Billing, Invoice & Sales integration fields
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
    account = models.ForeignKey(
        'CRMSuperAdmin.Account',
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
    account = models.ForeignKey(
        'CRMSuperAdmin.Account',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='tenant_onboarding_pipelines'
    )
    product = models.ForeignKey(
        'CRMSuperAdmin.ProductMaster',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='tenant_onboarding_pipelines'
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
    account = models.ForeignKey(
        'CRMSuperAdmin.Account',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='tenant_lifecycle_profiles'
    )
    product = models.ForeignKey(
        'CRMSuperAdmin.ProductMaster',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='tenant_lifecycle_profiles'
    )
    subdomain = models.CharField(max_length=255, blank=True, null=True)
    database_name = models.CharField(max_length=255, blank=True, null=True)

    tenant_code = models.CharField(max_length=100, unique=True, db_index=True)
    tenant_name = models.CharField(max_length=255)
    product_name = models.CharField(max_length=100, default='Education')
    product_icon = models.CharField(max_length=50, choices=PRODUCT_ICON_CHOICES, default='education')
    plan_name = models.CharField(max_length=100, default='Standard')
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='Active')
    since_date = models.DateField(default=timezone.localdate)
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


class TenantSubscriptionLog(models.Model):
    """
    Audit log of every user-side TenantSubscription creation/sync pushed from SuperAdmin.
    """
    ACTION_CHOICES = (
        ('create', 'Create'),
        ('update', 'Update'),
        ('retry', 'Retry'),
    )
    STATUS_CHOICES = (
        ('SUCCESS', 'Success'),
        ('FAILED', 'Failed'),
        ('SKIPPED', 'Skipped'),
    )

    tenant_profile = models.ForeignKey(
        TenantLifecycleProfile,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='subscription_logs',
    )
    subscription = models.ForeignKey(
        'CRMSuperAdmin.Subscriptions',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='tenant_subscription_logs',
    )
    account = models.ForeignKey(
        'CRMSuperAdmin.Account',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='tenant_subscription_logs',
    )
    product = models.ForeignKey(
        'CRMSuperAdmin.ProductMaster',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='tenant_subscription_logs',
    )
    tenant_domain = models.CharField(max_length=255, blank=True, default='', db_index=True)
    subscription_code = models.CharField(max_length=50, blank=True, default='', db_index=True)
    target_url = models.CharField(max_length=500, blank=True, default='')
    remote_id = models.IntegerField(null=True, blank=True)
    remote_tenant_subscription_id = models.CharField(max_length=50, blank=True, default='')
    action = models.CharField(max_length=20, choices=ACTION_CHOICES, default='create')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='SKIPPED', db_index=True)
    http_status = models.IntegerField(null=True, blank=True)
    request_payload = models.JSONField(default=dict, blank=True)
    response_body = models.JSONField(default=dict, blank=True)
    error_message = models.TextField(blank=True, default='')
    triggered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='triggered_tenant_subscription_logs',
    )
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    def __str__(self):
        return f"{self.tenant_domain or 'unknown'} | {self.subscription_code or '-'} | {self.status}"

    class Meta:
        db_table = 'tenant_subscription_log'
        ordering = ['-created_at', '-id']
        verbose_name = 'Tenant Subscription Log'
        verbose_name_plural = 'Tenant Subscription Logs'
