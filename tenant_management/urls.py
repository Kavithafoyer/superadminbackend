from django.urls import path
from tenant_management.views import (
    InstanceAnalyticsAPI,
    # 1. Tenant Applications
    TenantApplicationListCreateAPIView,
    TenantApplicationDetailAPIView,
    TenantApplicationReviewAPIView,
    # 2. Tenant Onboarding
    TenantOnboardingListCreateAPIView,
    TenantOnboardingDetailAPIView,
    TenantOnboardingAdvanceAPIView,
    TenantOnboardingMigrationStreamAPIView,
    # 3. All Tenants
    CustomerTenantLifecycleProfileListAPIView,
    TenantLifecycleProfileListCreateAPIView,
    TenantLifecycleProfileDetailAPIView,
    TenantSyncInstancesAPIView,
    # 4. Tenant Health & Usage
    TenantResourceQuotaListCreateAPIView,
    TenantResourceQuotaDetailAPIView,
    TenantSuspensionRecordListCreateAPIView,
    TenantSuspensionToggleAPIView,
    # 5. Tenant Data Export & Deletion
    TenantExportDeletionJobListCreateAPIView,
    TenantExportDeletionJobDetailAPIView,
    TenantExportDeletionJobDownloadAPIView,
    TenantExportDeletionJobStreamAPIView,
    TenantRetentionSettingListCreateAPIView,
    TenantPolicyVersionListCreateAPIView,
    # KPI Dashboard Summary
    TenantManagementDashboardSummaryAPIView,
    ProductSQLBackupAPIView,
    # Tenant Subscription Sync & Logs
    TenantSubscriptionSyncAPIView,
    TenantSubscriptionLogListAPIView,
)

urlpatterns = [
    path('InstanceAnalyticsAPI/', InstanceAnalyticsAPI.as_view(), name='tenant-instance-analytics'),

    # -------------------------------------------------------------------------
    # Pillar 1: Tenant Application (Review -> Approve)
    # -------------------------------------------------------------------------
    path('applications/', TenantApplicationListCreateAPIView.as_view(), name='tenant-application-list-create'),
    path('applications/<str:pk>/', TenantApplicationDetailAPIView.as_view(), name='tenant-application-detail'),
    path('applications/<str:pk>/review/', TenantApplicationReviewAPIView.as_view(), name='tenant-application-review'),

    # -------------------------------------------------------------------------
    # Pillar 2: Tenant Onboarding (Provision -> Configure -> Activate)
    # -------------------------------------------------------------------------
    path('onboarding/', TenantOnboardingListCreateAPIView.as_view(), name='tenant-onboarding-list-create'),
    path('onboarding/<int:pk>/', TenantOnboardingDetailAPIView.as_view(), name='tenant-onboarding-detail'),
    path('onboarding/<int:pk>/advance/', TenantOnboardingAdvanceAPIView.as_view(), name='tenant-onboarding-advance'),
    path('onboarding/<int:pk>/migration-stream/', TenantOnboardingMigrationStreamAPIView.as_view(), name='tenant-onboarding-migration-stream'),

    # -------------------------------------------------------------------------
    # Pillar 3: All Tenants (Manage Tenant Profile & Lifecycle)
    # -------------------------------------------------------------------------
    path('tenants/', TenantLifecycleProfileListCreateAPIView.as_view(), name='tenant-lifecycle-list-create'),
    path('customers/<int:customer_id>/tenants/', CustomerTenantLifecycleProfileListAPIView.as_view(), name='customer-tenant-lifecycle-list'),
    path('tenants/sync-instances/', TenantSyncInstancesAPIView.as_view(), name='tenant-sync-instances'),
    path('tenants/<str:pk>/', TenantLifecycleProfileDetailAPIView.as_view(), name='tenant-lifecycle-detail'),

    # -------------------------------------------------------------------------
    # Pillar 4: Tenant Health & Usage (Monitor & Maintain Tenant)
    # -------------------------------------------------------------------------
    path('usage-quotas/', TenantResourceQuotaListCreateAPIView.as_view(), name='tenant-usage-quotas-list-create'),
    path('usage-quotas/<int:pk>/', TenantResourceQuotaDetailAPIView.as_view(), name='tenant-usage-quotas-detail'),
    path('suspensions/', TenantSuspensionRecordListCreateAPIView.as_view(), name='tenant-suspensions-list-create'),
    path('suspensions/toggle/', TenantSuspensionToggleAPIView.as_view(), name='tenant-suspensions-toggle'),

    # -------------------------------------------------------------------------
    # Pillar 5: Tenant Data Export & Deletion (Export or Securely Close)
    # -------------------------------------------------------------------------
    path('export-deletion-jobs/', TenantExportDeletionJobListCreateAPIView.as_view(), name='tenant-export-deletion-jobs-list-create'),
    path('export-deletion-jobs/<int:pk>/', TenantExportDeletionJobDetailAPIView.as_view(), name='tenant-export-deletion-jobs-detail'),
    path('export-deletion-jobs/<int:pk>/download/', TenantExportDeletionJobDownloadAPIView.as_view(), name='tenant-export-deletion-jobs-download'),
    path('export-deletion-jobs/<int:pk>/stream/', TenantExportDeletionJobStreamAPIView.as_view(), name='tenant-export-deletion-jobs-stream'),
    path('retention-settings/', TenantRetentionSettingListCreateAPIView.as_view(), name='tenant-retention-settings-list-create'),
    path('policy-versions/', TenantPolicyVersionListCreateAPIView.as_view(), name='tenant-policy-versions-list-create'),

    # -------------------------------------------------------------------------
    # KPI Dashboard Summary
    # -------------------------------------------------------------------------
    path('dashboard-summary/', TenantManagementDashboardSummaryAPIView.as_view(), name='tenant-dashboard-summary'),
    path('product-sql-backups/', ProductSQLBackupAPIView.as_view(), name='tenant-product-sql-backups'),
    path('tenant-subscriptions/sync/', TenantSubscriptionSyncAPIView.as_view(), name='tenant-subscription-sync'),
    path('tenant-subscriptions/logs/', TenantSubscriptionLogListAPIView.as_view(), name='tenant-subscription-logs'),
]
