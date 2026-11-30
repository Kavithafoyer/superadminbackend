import re
import logging
from django.db import connections
from django.db.models import Q
from django.conf import settings
from psycopg2 import sql

logger = logging.getLogger(__name__)

BASE_DOMAIN = "pegatto.com"

# Standard product code to subdomain slug mapping
PRODUCT_SUBDOMAIN_MAP = {
    'CRM': 'crm',
    'PEGATTOCRM': 'crm',
    'HRM': 'hrm',
    'FELIX': 'hrm',
    'BOLTMM': 'bolt',
    'BOLT': 'bolt',
    'QINTRASA': 'qintrasa',
    'QINTRA': 'qintrasa',
    'RETAIL': 'retail',
    'EDUCATION': 'education',
    'IT': 'it',
    'REALESTATE': 'realestate',
}

# Standard product code to DATABASES connection alias mapping
PRODUCT_DB_ALIAS_MAP = {
    'CRM': 'Product_CRM',
    'PEGATTOCRM': 'Product_CRM',
    'HRM': 'Product_FelixHR',
    'FELIX': 'Product_FelixHR',
    'BOLTMM': 'Product_Bolt',
    'BOLT': 'Product_Bolt',
    'QINTRASA': 'Product_Qintra',
    'QINTRA': 'Product_Qintra',
}


def normalize_product_code(product) -> str:
    """
    Extracts and normalizes product code from:
    - ProductMaster instance
    - Integer ID (looks up ProductMaster)
    - String code/name (e.g. 'CRM', 'HRM', 'boltMM')
    """
    if not product:
        return 'CRM'

    if hasattr(product, 'Product_Code') and product.Product_Code:
        return str(product.Product_Code).strip().upper()

    if isinstance(product, int):
        try:
            from CRMSuperAdmin.models import ProductMaster
            p = ProductMaster.objects.filter(id=product).first()
            if p and p.Product_Code:
                return str(p.Product_Code).strip().upper()
        except Exception as e:
            logger.warning(f"Failed to lookup ProductMaster by ID {product}: {e}")

    code_str = str(product).strip()
    if code_str.isdigit():
        try:
            from CRMSuperAdmin.models import ProductMaster
            p = ProductMaster.objects.filter(id=int(code_str)).first()
            if p and p.Product_Code:
                return str(p.Product_Code).strip().upper()
        except Exception:
            pass

    return code_str.upper()


def resolve_product_subdomain(tenant_slug: str, product=None, base_domain: str = BASE_DOMAIN) -> str:
    """
    Generates standard product-specific subdomain:
    - CRM    -> <tenant_slug>.crm.pegatto.com
    - HRM    -> <tenant_slug>.hrm.pegatto.com
    - boltMM -> <tenant_slug>.bolt.pegatto.com
    """
    if not tenant_slug:
        return ""

    tenant_slug = str(tenant_slug).strip().lower()

    if tenant_slug.endswith(f".{base_domain}"):
        return tenant_slug

    prod_code = normalize_product_code(product)
    subdomain_slug = PRODUCT_SUBDOMAIN_MAP.get(prod_code, prod_code.lower())

    cleaned_slug = re.sub(r'^(https?://)', '', tenant_slug)
    cleaned_slug = re.sub(r'[^a-z0-9\-]', '', cleaned_slug)
    cleaned_slug = cleaned_slug.strip('-')

    if cleaned_slug.endswith(f".{subdomain_slug}"):
        cleaned_slug = cleaned_slug[:-len(f".{subdomain_slug}")]
    elif cleaned_slug.endswith(f"-{subdomain_slug}"):
        cleaned_slug = cleaned_slug[:-len(f"-{subdomain_slug}")]

    return f"{cleaned_slug}.{subdomain_slug}.{base_domain}"


def get_product_db_alias(product) -> str:
    """
    Returns the Django settings.DATABASES alias for the product.
    Defaults to 'default' if the product alias is not configured.
    """
    code = normalize_product_code(product)
    alias = PRODUCT_DB_ALIAS_MAP.get(code, 'default')
    if alias in settings.DATABASES:
        return alias
    return 'default'


def sanitize_database_name(raw_name: str) -> str:
    """
    Sanitizes string to a valid PostgreSQL identifier.
    """
    cleaned = re.sub(r'[^a-zA-Z0-9_]', '_', str(raw_name).strip().lower())
    if cleaned and cleaned[0].isdigit():
        cleaned = f"t_{cleaned}"
    return cleaned[:63]


def create_tenant_database(db_name: str, template_alias: str = 'default') -> bool:
    """
    Idempotently creates a new PostgreSQL database for a tenant.
    """
    safe_db_name = sanitize_database_name(db_name)
    conn = connections[template_alias]

    with conn.cursor() as cursor:
        cursor.execute(
            "SELECT 1 FROM pg_catalog.pg_database WHERE datname = %s",
            [safe_db_name]
        )
        if cursor.fetchone():
            logger.info(f"Database '{safe_db_name}' already exists, skipping creation.")
            return True

    old_autocommit = conn.connection.autocommit
    try:
        conn.connection.autocommit = True
        with conn.connection.cursor() as cursor:
            cursor.execute(f'CREATE DATABASE "{safe_db_name}"')
            logger.info(f"Successfully created database '{safe_db_name}'.")
        return True
    except Exception as e:
        logger.error(f"Failed to create database '{safe_db_name}': {e}")
        return False
    finally:
        conn.connection.autocommit = old_autocommit


def get_request_product_id(request):
    """
    Extracts product scope id from request headers, query params, or body.
    """
    raw_val = None
    if hasattr(request, 'query_params'):
        raw_val = (
            request.query_params.get('product_id') or
            request.query_params.get('Product_Id') or
            request.query_params.get('product') or
            request.query_params.get('product_code')
        )
    if not raw_val and hasattr(request, 'data') and isinstance(request.data, dict):
        raw_val = (
            request.data.get('product_id') or
            request.data.get('Product_Id') or
            request.data.get('product') or
            request.data.get('product_code')
        )
    if not raw_val and hasattr(request, 'headers'):
        headers = request.headers
        raw_val = (
            headers.get('X-Product-Id') or
            headers.get('X-Product-Code') or
            headers.get('x-product-id') or
            headers.get('x-product-code')
        )
    if not raw_val and hasattr(request, 'META'):
        raw_val = request.META.get('HTTP_X_PRODUCT_ID') or request.META.get('HTTP_X_PRODUCT_CODE')

    if not raw_val or str(raw_val).strip().lower() in ('', 'all', 'null', 'undefined', '0'):
        return None

    raw_val = str(raw_val).strip()
    if raw_val.isdigit():
        return int(raw_val)

    try:
        from CRMSuperAdmin.models import ProductMaster
        prod = ProductMaster.objects.filter(
            Q(Product_Code__iexact=raw_val) | Q(Product_Name__iexact=raw_val)
        ).first()
        if prod:
            return prod.id
    except Exception:
        pass

    return None


def filter_by_product(queryset, request, field_override=None):
    """
    Applies product scoping filter on a Django queryset if a specific product is selected in request.
    """
    prod_id = get_request_product_id(request)
    if not prod_id:
        return queryset

    model = getattr(queryset, 'model', None)
    model_name = model.__name__ if model else ''

    if field_override:
        return queryset.filter(**{field_override: prod_id}).distinct()

    if model_name == 'Plan':
        return queryset.filter(Product_id=prod_id)
    elif model_name == 'AddonMaster':
        return queryset.filter(Products__id=prod_id).distinct()
    elif model_name == 'Invoice':
        return queryset.filter(
            Q(Product_Id_id=prod_id) | Q(Products__id=prod_id) | Q(items__Product_Id_id=prod_id)
        ).distinct()
    else:
        if hasattr(model, 'Product_Id'):
            return queryset.filter(Product_Id_id=prod_id)
        elif hasattr(model, 'Product'):
            return queryset.filter(Product_id=prod_id)
        elif hasattr(model, 'Products'):
            return queryset.filter(Products__id=prod_id).distinct()
        return queryset


# ==============================================================================
# LIFECYCLE MANAGEMENT SERVICES
# ==============================================================================

def streamline_instance_provisioning(instance, request_user=None):
    """
    Seamlessly synchronizes all downstream lifecycle stages when an Instance_Creation is provisioned:
    1. Finds matching InstanceRequest and marks InstanceCreatedFlag = True
    2. Links and advances TenantOnboardingPipeline to 'Go-Live' (100% Activated)
    3. Creates or updates TenantLifecycleProfile with status 'Active'
    4. Seeds default TenantResourceQuota records for live telemetry
    """
    from tenant_management.models import (
        InstanceRequest,
        TenantApplication,
        TenantOnboardingPipeline,
        TenantLifecycleProfile,
        TenantResourceQuota,
    )
    from django.utils import timezone

    # 1. Update TenantApplication (Unified primary model)
    app = getattr(instance, 'application', None) or TenantApplication.objects.filter(
        Q(organization_name__iexact=instance.Customer_Name) |
        Q(subscription=instance.Subscription_Id) |
        Q(application_no=instance.Instance_Request_No)
    ).first()
    if app:
        app.is_instance_created = True
        app.instance_created_at = timezone.now()
        app.status = 'Approved'
        app.save(update_fields=['is_instance_created', 'instance_created_at', 'status'])
        if not instance.application:
            instance.application = app
            instance.save(update_fields=['application'])

    # 2. Update legacy InstanceRequest if present
    req = InstanceRequest.objects.filter(
        Q(CustomerName__iexact=instance.Customer_Name) |
        Q(Subscription_Id=instance.Subscription_Id) |
        Q(RequestId=instance.Instance_Request_No)
    ).first()
    if req:
        req.InstanceCreatedFlag = True
        req.InstCreatedDate = timezone.now().date()
        req.save(update_fields=['InstanceCreatedFlag', 'InstCreatedDate'])

    # 3. Advance TenantOnboardingPipeline
    pipeline = TenantOnboardingPipeline.objects.filter(
        Q(tenant_name__iexact=instance.Customer_Name) |
        (Q(application=app) if app else Q()) |
        (Q(instance_request=req) if req else Q())
    ).first()

    if not pipeline:
        pipeline = TenantOnboardingPipeline.objects.create(
            tenant_name=instance.Customer_Name,
            application=app,
            instance_request=req,
            instance_creation=instance,
            current_step='Go-Live',
            step_progress=100,
            provisioning_status='Activated',
            activated_at=timezone.now(),
            checklist_data={
                'domain_configured': True,
                'db_created': True,
                'admin_user_created': True,
                'sample_data_seeded': True,
                'training_completed': True,
            }
        )
    else:
        pipeline.instance_creation = instance
        pipeline.current_step = 'Go-Live'
        pipeline.step_progress = 100
        pipeline.provisioning_status = 'Activated'
        pipeline.activated_at = timezone.now()
        checklist = pipeline.checklist_data or {}
        checklist.update({
            'domain_configured': True,
            'db_created': True,
            'admin_user_created': True,
            'sample_data_seeded': True,
            'training_completed': True,
        })
        pipeline.checklist_data = checklist
        pipeline.save()

    # 3. Create or Update TenantLifecycleProfile
    code = f"TEN-{instance.id:04d}"
    prod_type = (instance.product_type or 'Education').capitalize()
    icon = (
        instance.product_type.lower()
        if instance.product_type and instance.product_type.lower() in ['education', 'it', 'retail', 'real-estate', 'people']
        else 'education'
    )
    profile, _ = TenantLifecycleProfile.objects.update_or_create(
        instance=instance,
        defaults={
            'tenant_code': code,
            'tenant_name': instance.Customer_Name,
            'product_name': prod_type,
            'product_icon': icon,
            'plan_name': 'Standard',
            'status': 'Active',
            'lifecycle_stage': 3,
            'primary_contact_email': instance.Customer_Email or "",
            'since_date': timezone.now().date(),
        }
    )

    # 4. Seed initial TenantResourceQuota records if none exist
    if profile.quotas.count() == 0:
        default_quotas = [
            {'resource': 'Users', 'icon_type': 'users', 'plan_limit': '150', 'current_usage': '1', 'percent_used': 1, 'status': 'Normal'},
            {'resource': 'Students' if icon == 'education' else 'Contacts', 'icon_type': 'students', 'plan_limit': '3,000', 'current_usage': '0', 'percent_used': 0, 'status': 'Normal'},
            {'resource': 'Storage', 'icon_type': 'storage', 'plan_limit': '200 GB', 'current_usage': '0.5 GB', 'percent_used': 1, 'status': 'Normal'},
            {'resource': 'API Calls', 'icon_type': 'api', 'plan_limit': '100,000', 'current_usage': '100', 'percent_used': 1, 'status': 'Normal'},
        ]
        for q in default_quotas:
            TenantResourceQuota.objects.create(tenant=profile, instance=instance, **q)

    return {
        'instance': instance,
        'request': req,
        'pipeline': pipeline,
        'profile': profile,
    }


def sync_existing_instances_to_profiles():
    """
    Ensures every provisioned Instance_Creation record has an associated TenantLifecycleProfile.
    """
    from tenant_management.models import Instance_Creation, TenantLifecycleProfile
    instances = Instance_Creation.objects.filter(Is_Deleted=False)
    created_count = 0
    for inst in instances:
        code = f"TEN-{inst.id:04d}"
        profile, created = TenantLifecycleProfile.objects.get_or_create(
            instance=inst,
            defaults={
                'tenant_code': code,
                'tenant_name': inst.Customer_Name,
                'product_name': inst.product_type.capitalize() if inst.product_type else "Education",
                'product_icon': inst.product_type.lower() if inst.product_type in ['education', 'it', 'retail'] else 'education',
                'plan_name': 'Standard',
                'status': 'Active' if inst.status == 'active' else ('Suspended' if inst.status == 'suspended' else 'Onboarding'),
                'lifecycle_stage': 3 if inst.status == 'active' else 2,
                'primary_contact_email': inst.Customer_Email or "",
            }
        )
        if created:
            created_count += 1
    return created_count


def seed_tenant_initial_data():
    """
    Seeds initial realistic demonstration data for all 5 stages if the tables are empty.
    """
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
    from django.utils import timezone
    import datetime

    # 1. Sync Existing Instances
    sync_existing_instances_to_profiles()

    # 2. Seed Applications if empty
    if TenantApplication.objects.count() == 0:
        sample_apps = [
            {
                'application_no': 'pt-1',
                'organization_name': 'Bright Future School',
                'product_name': 'Education',
                'product_icon': 'education',
                'plan_name': 'Standard',
                'status': 'Pending',
                'contact_person': 'Mr. Ramesh Kumar',
                'email': 'ramesh@bfschool.edu.in',
                'mobile': '+91 98400 12345',
                'expected_users': 150,
            },
            {
                'application_no': 'pt-2',
                'organization_name': 'NextGen IT Solutions',
                'product_name': 'IT',
                'product_icon': 'it',
                'plan_name': 'Standard',
                'status': 'Pending',
                'contact_person': 'Ms. Anita Sharma',
                'email': 'anita@nextgenit.io',
                'mobile': '+91 98221 44556',
                'expected_users': 200,
            },
            {
                'application_no': 'pt-3',
                'organization_name': 'City Retail Mart',
                'product_name': 'Retail',
                'product_icon': 'retail',
                'plan_name': 'Professional',
                'status': 'Pending',
                'contact_person': 'Mr. Rajesh Gupta',
                'email': 'rajesh@cityretail.in',
                'mobile': '+91 97112 88990',
                'expected_users': 80,
            },
            {
                'application_no': 'pt-4',
                'organization_name': 'Shree Properties',
                'product_name': 'Real Estate',
                'product_icon': 'real-estate',
                'plan_name': 'Standard',
                'status': 'Pending',
                'contact_person': 'Mr. Vikram Reddy',
                'email': 'vikram@shreeproperties.com',
                'mobile': '+91 99440 33221',
                'expected_users': 90,
            },
            {
                'application_no': 'pt-5',
                'organization_name': 'PeopleFirst Services',
                'product_name': 'People (HRMS)',
                'product_icon': 'people',
                'plan_name': 'Standard',
                'status': 'Pending',
                'contact_person': 'Ms. Sunita Patil',
                'email': 'sunita@peoplefirst.org',
                'mobile': '+91 98555 12345',
                'expected_users': 120,
            },
        ]
        for item in sample_apps:
            TenantApplication.objects.create(**item)

    # 3. Seed Onboarding Pipelines if empty
    if TenantOnboardingPipeline.objects.count() == 0:
        TenantOnboardingPipeline.objects.create(
            tenant_name='NextGen IT Solutions',
            subdomain='nextgenit',
            database_name='tenant_nextgenit',
            admin_email='contact@nextgenit.com',
            admin_username='admin_nextgen',
            current_step='Database Creation',
            step_progress=50,
            provisioning_status='Configuring',
            assigned_lead='Sarah Jenkins',
            checklist_data={
                'subdomain_created': True,
                'database_created': False,
                'migrations_completed': False,
                'admin_created': False,
                'sample_data_seeded': False,
                'go_live_activated': False,
            }
        )
        TenantOnboardingPipeline.objects.create(
            tenant_name='Apex Logistics Global',
            subdomain='apexlogistics',
            database_name='tenant_apexlogistics',
            admin_email='admin@apexlogistics.com',
            admin_username='admin_apex',
            current_step='Migration & Setup',
            step_progress=75,
            provisioning_status='Configuring',
            assigned_lead='Michael Chang',
            checklist_data={
                'subdomain_created': True,
                'database_created': True,
                'migrations_completed': False,
                'admin_created': False,
                'sample_data_seeded': False,
                'go_live_activated': False,
            }
        )

    # 4. Seed Quotas if empty
    if TenantResourceQuota.objects.count() == 0:
        sample_quotas = [
            {'resource': 'Users', 'icon_type': 'users', 'plan_limit': '150', 'current_usage': '142', 'percent_used': 95, 'status': 'Near Limit'},
            {'resource': 'Students', 'icon_type': 'students', 'plan_limit': '3,000', 'current_usage': '2,436', 'percent_used': 81, 'status': 'Normal'},
            {'resource': 'Storage', 'icon_type': 'storage', 'plan_limit': '200 GB', 'current_usage': '180 GB', 'percent_used': 90, 'status': 'Near Limit'},
            {'resource': 'API Calls (Monthly)', 'icon_type': 'api', 'plan_limit': '100,000', 'current_usage': '48,500', 'percent_used': 49, 'status': 'Normal'},
            {'resource': 'Add-ons', 'icon_type': 'addons', 'plan_limit': '10', 'current_usage': '6', 'percent_used': 60, 'status': 'Normal'},
            {'resource': 'Custom Modules', 'icon_type': 'modules', 'plan_limit': '20', 'current_usage': '14', 'percent_used': 70, 'status': 'Normal'},
        ]
        for q in sample_quotas:
            TenantResourceQuota.objects.create(**q)

    # 5. Seed Suspensions if empty
    if TenantSuspensionRecord.objects.count() == 0:
        sample_suspensions = [
            {
                'tenant_name': 'NextGen IT Solutions',
                'status': 'Suspended',
                'suspension_reason': 'Non-payment of subscription',
                'suspended_on': timezone.now().date() - datetime.timedelta(days=10),
            },
            {
                'tenant_name': 'PeopleFirst Services',
                'status': 'Suspended',
                'suspension_reason': 'Subscription overdue for more than 30 days',
                'suspended_on': timezone.now().date() - datetime.timedelta(days=20),
            },
        ]
        for s in sample_suspensions:
            TenantSuspensionRecord.objects.create(**s)

    # 6. Seed Export & Deletion Jobs if empty
    if TenantExportDeletionJob.objects.count() == 0:
        sample_jobs = [
            {
                'job_id': 'exp-1',
                'tenant_name': 'Bright Future School',
                'action': 'Export',
                'data_scope': 'All Data (1.9 GB)',
                'initiated_by': 'N. R. Patnaik',
                'status': 'Completed',
                'file_size': '1.9 GB',
            },
            {
                'job_id': 'exp-2',
                'tenant_name': 'NextGen IT Solutions',
                'action': 'Deletion',
                'data_scope': 'All Tenant Data',
                'initiated_by': 'N. R. Patnaik',
                'status': 'Completed',
                'deletion_type': 'Permanent Purge',
            },
            {
                'job_id': 'exp-3',
                'tenant_name': 'City Retail Mart',
                'action': 'Export',
                'data_scope': 'Business Data (650 MB)',
                'initiated_by': 'Admin User',
                'status': 'Completed',
                'file_size': '650 MB',
            },
            {
                'job_id': 'exp-4',
                'tenant_name': 'Shree Properties',
                'action': 'Deletion',
                'data_scope': 'Users & Roles, Documents',
                'initiated_by': 'Admin User',
                'status': 'Completed',
                'deletion_type': 'Soft Delete',
            },
            {
                'job_id': 'exp-5',
                'tenant_name': 'PeopleFirst Services',
                'action': 'Export',
                'data_scope': 'All Data (2.4 GB)',
                'initiated_by': 'N. R. Patnaik',
                'status': 'Failed',
                'file_size': '2.4 GB',
            },
        ]
        for job in sample_jobs:
            TenantExportDeletionJob.objects.create(**job)

    # 7. Seed Retention Settings if empty
    if TenantRetentionSettingModel.objects.count() == 0:
        sample_retention = [
            {'tenant_name': 'Bright Future School', 'data_retention': '5 Years', 'post_retention_action': 'Permanent Deletion'},
            {'tenant_name': 'NextGen IT Solutions', 'data_retention': '7 Years', 'post_retention_action': 'Archive & Delete'},
            {'tenant_name': 'City Retail Mart', 'data_retention': '5 Years', 'post_retention_action': 'Permanent Deletion'},
            {'tenant_name': 'Shree Properties', 'data_retention': '3 Years', 'post_retention_action': 'Permanent Deletion'},
            {'tenant_name': 'PeopleFirst Services', 'data_retention': '5 Years', 'post_retention_action': 'Archive & Delete'},
        ]
        for r in sample_retention:
            TenantRetentionSettingModel.objects.create(**r)

    # 8. Seed Policy Versions if empty
    if TenantPolicyVersion.objects.count() == 0:
        sample_policies = [
            {'version': 'v2.1', 'description': 'Updated retention to 5 years and added GDPR/DPDP', 'updated_by': 'N. R. Patnaik', 'status': 'Current'},
            {'version': 'v2.0', 'description': 'Added audit log retention (7 years)', 'updated_by': 'Admin', 'status': 'Published'},
            {'version': 'v1.0', 'description': 'Initial retention policy setup', 'updated_by': 'Admin', 'status': 'Archived'},
        ]
        for p in sample_policies:
            TenantPolicyVersion.objects.create(**p)
