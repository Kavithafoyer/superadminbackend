from django.contrib import admin
from tenant_management.models import (
    InstanceRequest,
    Instance_Creation,
    TenantApplication,
    TenantOnboardingPipeline,
    TenantLifecycleProfile,
    TenantResourceQuota,
    TenantSuspensionRecord,
    TenantExportDeletionJob,
    TenantRetentionSettingModel,
    TenantPolicyVersion,
)


@admin.register(InstanceRequest)
class InstanceRequestAdmin(admin.ModelAdmin):
    list_display = (
        'RequestId',
        'CustomerName',
        'InstanceName',
        'PlanName',
        'Product_Id',
        'Noofusers',
        'Paidamount',
        'InstanceCreatedFlag',
        'RequestDate',
        'Is_Deleted',
    )
    list_filter = ('InstanceCreatedFlag', 'Is_Deleted', 'PlanName', 'RequestDate')
    search_fields = ('RequestId', 'CustomerName', 'InstanceName', 'SubscriptionId', 'Invoice_No')
    ordering = ('-id',)


@admin.register(Instance_Creation)
class InstanceCreationAdmin(admin.ModelAdmin):
    list_display = (
        'Instance_Request_No',
        'Customer_Name',
        'Domain_Name',
        'Database_Name',
        'Tenent_Id',
        'Product_Id',
        'product_type',
        'status',
        'Created_Date',
        'Is_Deleted',
    )
    list_filter = ('status', 'product_type', 'Is_Deleted', 'Created_Date')
    search_fields = (
        'Instance_Request_No',
        'Customer_Name',
        'Domain_Name',
        'Database_Name',
        'Tenent_Id',
        'Customer_Email',
    )
    ordering = ('-id',)


@admin.register(TenantApplication)
class TenantApplicationAdmin(admin.ModelAdmin):
    list_display = ('application_no', 'organization_name', 'contact_person', 'product_name', 'plan_name', 'expected_users', 'status', 'created_at')
    list_filter = ('status', 'product_name', 'plan_name')
    search_fields = ('application_no', 'organization_name', 'contact_person', 'email', 'mobile')


@admin.register(TenantOnboardingPipeline)
class TenantOnboardingPipelineAdmin(admin.ModelAdmin):
    list_display = ('tenant_name', 'current_step', 'step_progress', 'provisioning_status', 'assigned_lead', 'target_go_live_date', 'activated_at')
    list_filter = ('current_step', 'provisioning_status')
    search_fields = ('tenant_name', 'assigned_lead')


@admin.register(TenantLifecycleProfile)
class TenantLifecycleProfileAdmin(admin.ModelAdmin):
    list_display = ('tenant_code', 'tenant_name', 'product_name', 'plan_name', 'status', 'lifecycle_stage', 'since_date', 'next_renewal_date')
    list_filter = ('status', 'product_name', 'lifecycle_stage')
    search_fields = ('tenant_code', 'tenant_name', 'primary_contact_name', 'primary_contact_email')


@admin.register(TenantResourceQuota)
class TenantResourceQuotaAdmin(admin.ModelAdmin):
    list_display = ('resource', 'icon_type', 'plan_limit', 'current_usage', 'percent_used', 'status', 'updated_at')
    list_filter = ('status', 'icon_type')


@admin.register(TenantSuspensionRecord)
class TenantSuspensionRecordAdmin(admin.ModelAdmin):
    list_display = ('tenant_name', 'status', 'suspended_on', 'reactivated_on', 'suspension_reason')
    list_filter = ('status',)
    search_fields = ('tenant_name', 'suspension_reason')


@admin.register(TenantExportDeletionJob)
class TenantExportDeletionJobAdmin(admin.ModelAdmin):
    list_display = ('job_id', 'tenant_name', 'action', 'data_scope', 'file_size', 'status', 'initiated_by', 'created_at')
    list_filter = ('action', 'status')
    search_fields = ('job_id', 'tenant_name', 'data_scope', 'initiated_by')


@admin.register(TenantRetentionSettingModel)
class TenantRetentionSettingAdmin(admin.ModelAdmin):
    list_display = ('tenant_name', 'data_retention', 'post_retention_action', 'status', 'updated_at')
    list_filter = ('post_retention_action', 'status')
    search_fields = ('tenant_name',)


@admin.register(TenantPolicyVersion)
class TenantPolicyVersionAdmin(admin.ModelAdmin):
    list_display = ('version', 'updated_by', 'status', 'created_at')
    list_filter = ('status',)
    search_fields = ('version', 'description')
