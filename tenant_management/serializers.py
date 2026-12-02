from rest_framework import serializers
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
# CORE INSTANCE SERIALIZERS
# ==============================================================================

class InstanceRequestserializer(ProductMasterSerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = InstanceRequest
        fields = '__all__'


class InstanceRequestserializers(ProductMasterSerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = InstanceRequest
        fields = '__all__'
        depth = 1


class Instance_CreationSerializer(ProductMasterSerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = Instance_Creation
        fields = '__all__'


class Instance_CreationSerializers(ProductMasterSerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = Instance_Creation
        fields = '__all__'
        depth = 1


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

    def get_domain(self, obj):
        if getattr(obj, 'subdomain', None):
            return obj.subdomain
        if obj.instance and hasattr(obj.instance, 'Domain_Name') and obj.instance.Domain_Name:
            return obj.instance.Domain_Name
        if obj.application and obj.application.url_name:
            return obj.application.url_name
        return f"{obj.tenant_name.lower().replace(' ', '')}.crm.pegatto.com"

    def get_database(self, obj):
        if getattr(obj, 'database_name', None):
            return obj.database_name
        if obj.instance and hasattr(obj.instance, 'Database_Name') and obj.instance.Database_Name:
            return obj.instance.Database_Name
        return f"tenant_{obj.tenant_name.lower().replace(' ', '_')}"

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
