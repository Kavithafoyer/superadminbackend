from django.urls import path
from tenant_management.views import (
    # Core Instance APIs
    InstanceRequestCRUD,
    InstanceRequestlist,
    InstanceRequestmylist,
    InstanceRequestpendingList,
    InstanceRequestfilter,
    InstanceRequestsearch,
    InstanceRequestFullList,
    InstanceCreationtCRUD,
    InstanceCreationList,
    InstanceCreationmyList,
    InstanceCreationSearch,
    InstanceCreationFilter,
    Gettenent,
    InstanceAnalyticsAPI,
    InstanceProductTypeGetApi,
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
    TenantLifecycleProfileListCreateAPIView,
    TenantLifecycleProfileDetailAPIView,
    TenantSyncInstancesAPIView,
    # 4. Tenant Health & Usage
    TenantResourceQuotaListCreateAPIView,
    TenantSuspensionRecordListCreateAPIView,
    TenantSuspensionToggleAPIView,
    # 5. Tenant Data Export & Deletion
    TenantExportDeletionJobListCreateAPIView,
    TenantRetentionSettingListCreateAPIView,
    TenantPolicyVersionListCreateAPIView,
    # KPI Dashboard Summary
    TenantManagementDashboardSummaryAPIView,
    ProductSQLBackupAPIView,
)

urlpatterns = [
    # -------------------------------------------------------------------------
    # Core Instance Request Endpoints (Backward Compatible)
    # -------------------------------------------------------------------------
    path('InstanceRequest/', InstanceRequestCRUD.as_view(), name='tenant-instance-request-crud'),
    path('InstanceRequestlist/', InstanceRequestlist.as_view(), name='tenant-instance-request-list'),
    path('InstanceRequestfilter/', InstanceRequestfilter.as_view(), name='tenant-instance-request-filter'),
    path('InstanceRequestsearch/', InstanceRequestsearch.as_view(), name='tenant-instance-request-search'),
    path('InstanceRequestmylist/', InstanceRequestmylist.as_view(), name='tenant-instance-request-mylist'),
    path('InstanceRequestpendingList/', InstanceRequestpendingList.as_view(), name='tenant-instance-request-pending-list'),
    path('InstanceRequestFullList/', InstanceRequestFullList.as_view(), name='tenant-instance-request-full-list'),

    # -------------------------------------------------------------------------
    # Core Instance Creation / Provisioning Endpoints (Backward Compatible)
    # -------------------------------------------------------------------------
    path('InstanceCreationtCRUD/', InstanceCreationtCRUD.as_view(), name='tenant-instance-creation-crud'),
    path('InstanceCreationList/', InstanceCreationList.as_view(), name='tenant-instance-creation-list'),
    path('InstanceCreationmyList/', InstanceCreationmyList.as_view(), name='tenant-instance-creation-mylist'),
    path('InstanceCreationSearch/', InstanceCreationSearch.as_view(), name='tenant-instance-creation-search'),
    path('InstanceCreationFilter/', InstanceCreationFilter.as_view(), name='tenant-instance-creation-filter'),
    path('InstanceAnalyticsAPI/', InstanceAnalyticsAPI.as_view(), name='tenant-instance-analytics'),
    path('InstanceProductTypeGetApi/', InstanceProductTypeGetApi.as_view(), name='tenant-instance-product-type-get'),
    path('gettenent/', Gettenent.as_view(), name='tenant-gettenent'),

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
    path('tenants/<str:pk>/', TenantLifecycleProfileDetailAPIView.as_view(), name='tenant-lifecycle-detail'),
    path('tenants/sync-instances/', TenantSyncInstancesAPIView.as_view(), name='tenant-sync-instances'),

    # -------------------------------------------------------------------------
    # Pillar 4: Tenant Health & Usage (Monitor & Maintain Tenant)
    # -------------------------------------------------------------------------
    path('usage-quotas/', TenantResourceQuotaListCreateAPIView.as_view(), name='tenant-usage-quotas-list-create'),
    path('suspensions/', TenantSuspensionRecordListCreateAPIView.as_view(), name='tenant-suspensions-list-create'),
    path('suspensions/toggle/', TenantSuspensionToggleAPIView.as_view(), name='tenant-suspensions-toggle'),

    # -------------------------------------------------------------------------
    # Pillar 5: Tenant Data Export & Deletion (Export or Securely Close)
    # -------------------------------------------------------------------------
    path('export-deletion-jobs/', TenantExportDeletionJobListCreateAPIView.as_view(), name='tenant-export-deletion-jobs-list-create'),
    path('retention-settings/', TenantRetentionSettingListCreateAPIView.as_view(), name='tenant-retention-settings-list-create'),
    path('policy-versions/', TenantPolicyVersionListCreateAPIView.as_view(), name='tenant-policy-versions-list-create'),

    # -------------------------------------------------------------------------
    # KPI Dashboard Summary
    # -------------------------------------------------------------------------
    path('dashboard-summary/', TenantManagementDashboardSummaryAPIView.as_view(), name='tenant-dashboard-summary'),
    path('product-sql-backups/', ProductSQLBackupAPIView.as_view(), name='tenant-product-sql-backups'),
]
