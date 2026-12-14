from rest_framework import serializers
from tenant_management.models import (
    TenantApplication,
    TenantOnboardingPipeline,
    TenantLifecycleProfile,
    TenantResourceQuota,
    TenantSuspensionRecord,
    TenantExportDeletionJob,
    TenantRetentionSettingModel,
    TenantPolicyVersion,
)


class ProductMasterSerializerMixin:
    def to_internal_value(self, data):
        if hasattr(data, 'dict'):
            data = data.dict()
        elif hasattr(data, 'copy'):
            data = data.copy()
        try:
            from CRMSuperAdmin.serializer import resolve_product_id, normalize_tax_fields
            prod_id = resolve_product_id(data)
            if prod_id is not None:
                data['Product_Id'] = prod_id
            data = normalize_tax_fields(data, getattr(self, 'instance', None), serializer_instance=self)
        except Exception:
            pass
        return super().to_internal_value(data)

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        try:
            from CRMSuperAdmin.serializer import enrich_product_representation, enrich_tax_representation
            enrich_product_representation(instance, ret)
            enrich_tax_representation(instance, ret)
        except Exception:
            pass
        return ret


# ==============================================================================
# 1. TENANT APPLICATION (Review -> Approve)
# ==============================================================================

class TenantApplicationSerializer(serializers.ModelSerializer):
    class Meta:
        model = TenantApplication
        fields = '__all__'


class TenantApplicationDetailSerializer(serializers.ModelSerializer):
    reviewed_by_username = serializers.CharField(source='reviewed_by.username', read_only=True)
    product_title = serializers.CharField(source='product.Product_Name', read_only=True)
    plan_title = serializers.CharField(source='plan.Plan_Name', read_only=True)

    class Meta:
        model = TenantApplication
        fields = '__all__'


class TenantApplicationReviewSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=['Approved', 'Rejected'])
    review_notes = serializers.CharField(required=False, allow_blank=True)


# ==============================================================================
# 2. TENANT ONBOARDING (Provision -> Configure -> Activate)
# ==============================================================================

class TenantOnboardingPipelineSerializer(serializers.ModelSerializer):
    class Meta:
        model = TenantOnboardingPipeline
        fields = '__all__'


# ==============================================================================
# 3. ALL TENANTS (Manage Tenant Profile and Lifecycle)
# ==============================================================================

class TenantLifecycleProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = TenantLifecycleProfile
        fields = '__all__'


class TenantLifecycleProfileDetailSerializer(serializers.ModelSerializer):
    domain = serializers.SerializerMethodField()
    database = serializers.SerializerMethodField()
    account_name = serializers.CharField(source='account.Contact_Name', read_only=True)
    product_title = serializers.CharField(source='product.Product_Name', read_only=True)
    total_seats = serializers.SerializerMethodField()
    active_users = serializers.SerializerMethodField()
    storage_gb = serializers.SerializerMethodField()

    @staticmethod
    def _parse_num(val, default=0):
        import re
        m = re.search(r'(\d+)', str(val or '').replace(',', ''))
        return int(m.group(1)) if m else default

    def get_domain(self, obj):
        if getattr(obj, 'subdomain', None):
            return obj.subdomain
        if obj.application and obj.application.url_name:
            return obj.application.url_name
        return f"{obj.tenant_name.lower().replace(' ', '')}.crm.pegatto.com"

    def get_database(self, obj):
        if getattr(obj, 'database_name', None):
            return obj.database_name
        return f"tenant_{obj.tenant_name.lower().replace(' ', '_')}"

    def get_total_seats(self, obj):
        for q in obj.quotas.all():
            if q.resource.lower() == 'users':
                return self._parse_num(q.plan_limit, 0)
        if obj.application_id and obj.application:
            if obj.application.subscription_id and obj.application.subscription and obj.application.subscription.Base_Users:
                return int(obj.application.subscription.Base_Users)
            if obj.application.expected_users:
                return int(obj.application.expected_users)
        return 0

    def get_active_users(self, obj):
        for q in obj.quotas.all():
            if q.resource.lower() == 'users':
                return self._parse_num(q.current_usage, 0)
        return 0

    def get_storage_gb(self, obj):
        for q in obj.quotas.all():
            if q.resource.lower() == 'storage':
                return self._parse_num(q.plan_limit, 0)
        return 0

    class Meta:
        model = TenantLifecycleProfile
        fields = '__all__'


# ==============================================================================
# 4. TENANT HEALTH & USAGE (Monitor and Maintain Tenant)
# ==============================================================================

class TenantResourceQuotaSerializer(serializers.ModelSerializer):
    class Meta:
        model = TenantResourceQuota
        fields = '__all__'


class TenantSuspensionRecordSerializer(serializers.ModelSerializer):
    action_by_username = serializers.CharField(source='action_by.username', read_only=True)

    class Meta:
        model = TenantSuspensionRecord
        fields = '__all__'


# ==============================================================================
# 5. TENANT DATA EXPORT & DELETION (Export or Securely Close Tenant)
# ==============================================================================

class TenantExportDeletionJobSerializer(serializers.ModelSerializer):
    class Meta:
        model = TenantExportDeletionJob
        fields = '__all__'


class TenantRetentionSettingSerializer(serializers.ModelSerializer):
    class Meta:
        model = TenantRetentionSettingModel
        fields = '__all__'


class TenantPolicyVersionSerializer(serializers.ModelSerializer):
    class Meta:
        model = TenantPolicyVersion
        fields = '__all__'
