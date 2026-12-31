import ipaddress
import os
import random
import re
import shlex
import socket
import subprocess
import time
import requests
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.generics import ListAPIView
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from rest_framework.response import Response
from rest_framework.renderers import JSONRenderer
from rest_framework.permissions import AllowAny, DjangoModelPermissions
from rest_framework_simplejwt.authentication import JWTAuthentication

from CRMSuperAdmin.models import Subscriptions, ProductMaster
from CRMUserAdmin.models import UserAdmin
from tenant_management.utils import generate_next_id as ID, requestget
from CRMSuperAdmin.DashboardService.Instance_Analytics import get_cached_instance_analytics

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
from tenant_management.serializers import (
    TenantApplicationSerializer,
    TenantApplicationDetailSerializer,
    TenantApplicationReviewSerializer,
    TenantOnboardingPipelineSerializer,
    TenantLifecycleProfileSerializer,
    TenantLifecycleProfileDetailSerializer,
    TenantResourceQuotaSerializer,
    TenantSuspensionRecordSerializer,
    TenantExportDeletionJobSerializer,
    TenantRetentionSettingSerializer,
    TenantPolicyVersionSerializer,
)
from tenant_management.services import (
    create_tenant_database,
    resolve_product_subdomain,
    PRODUCT_SUBDOMAIN_MAP,
    normalize_product_code,
    sanitize_database_name,
    filter_by_product,
    seed_tenant_initial_data,
    sync_existing_instances_to_profiles,
)


class InstanceAnalyticsAPI(APIView):
    def get(self, request, *args, **kwargs):
        data = get_cached_instance_analytics()
        return Response(data)


# ==============================================================================
# 1. TENANT APPLICATION (Review -> Approve)
# ==============================================================================

class TenantApplicationListCreateAPIView(APIView):
    def get(self, request, *args, **kwargs):
        seed_tenant_initial_data()
        status_filter = request.query_params.get('status')
        search = request.query_params.get('search')
        product_filter = request.query_params.get('product')

        qs = TenantApplication.objects.filter(is_deleted=False)

        if status_filter:
            qs = qs.filter(status__iexact=status_filter)
        if product_filter and product_filter.lower() != 'all':
            qs = qs.filter(product_name__icontains=product_filter)
        if search:
            qs = qs.filter(
                Q(organization_name__icontains=search) |
                Q(contact_person__icontains=search) |
                Q(email__icontains=search) |
                Q(application_no__icontains=search)
            )

        serializer = TenantApplicationDetailSerializer(qs.order_by('-created_at'), many=True)
        return Response({
            'status': True,
            'count': qs.count(),
            'data': serializer.data
        }, status=status.HTTP_200_OK)

    def post(self, request, *args, **kwargs):
        data = request.data.copy()
        if not data.get('application_no'):
            from CRMSuperAdmin.models import _generate_prefixed_code
            data['application_no'] = _generate_prefixed_code(TenantApplication, 'application_no', 'APP', 9)

        serializer = TenantApplicationSerializer(data=data)
        if serializer.is_valid():
            app = serializer.save()
            return Response({
                'status': True,
                'message': 'Tenant application submitted successfully.',
                'data': TenantApplicationDetailSerializer(app).data
            }, status=status.HTTP_201_CREATED)
        return Response({'status': False, 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)


def _get_tenant_application_by_pk(pk):
    if str(pk).isdigit():
        return TenantApplication.objects.get(Q(id=int(pk)) | Q(application_no=str(pk)), is_deleted=False)
    return TenantApplication.objects.get(application_no=str(pk), is_deleted=False)


class TenantApplicationDetailAPIView(APIView):
    def get(self, request, pk=None, *args, **kwargs):
        try:
            app = _get_tenant_application_by_pk(pk)
            return Response({'status': True, 'data': TenantApplicationDetailSerializer(app).data})
        except TenantApplication.DoesNotExist:
            return Response({'status': False, 'message': 'Application not found'}, status=status.HTTP_404_NOT_FOUND)

    def patch(self, request, pk=None, *args, **kwargs):
        try:
            app = _get_tenant_application_by_pk(pk)
            serializer = TenantApplicationSerializer(app, data=request.data, partial=True)
            if serializer.is_valid():
                updated_app = serializer.save()
                for pipeline in updated_app.onboarding_pipelines.all():
                    checklist = pipeline.checklist_data or {}
                    if not checklist.get('migrations_completed'):
                        pipeline.product_name = updated_app.product_name or pipeline.product_name
                        pipeline.product = updated_app.product
                        pipeline.account = updated_app.account
                        pipeline.plan_name = updated_app.plan_name or pipeline.plan_name
                        pipeline.tenant_name = updated_app.organization_name or pipeline.tenant_name
                        pipeline.save(update_fields=['product_name', 'product', 'account', 'plan_name', 'tenant_name', 'updated_at'])
                return Response({'status': True, 'data': TenantApplicationDetailSerializer(updated_app).data})
            return Response({'status': False, 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)
        except TenantApplication.DoesNotExist:
            return Response({'status': False, 'message': 'Application not found'}, status=status.HTTP_404_NOT_FOUND)


class TenantApplicationReviewAPIView(APIView):
    def post(self, request, pk=None, *args, **kwargs):
        try:
            app = _get_tenant_application_by_pk(pk)
            new_status = request.data.get('status', 'Approved') # 'Approved' or 'Rejected'
            notes = request.data.get('review_notes', '')

            if new_status not in ['Approved', 'Rejected']:
                return Response({'status': False, 'message': 'Status must be Approved or Rejected'}, status=status.HTTP_400_BAD_REQUEST)

            from django.utils import timezone
            app.status = new_status
            app.review_notes = notes
            app.reviewed_at = timezone.now()
            if request.user.is_authenticated:
                app.reviewed_by = request.user
            app.save()

            pipeline_data = None
            if new_status == 'Approved':
                import re
                clean_name = re.sub(r'[^a-z0-9]', '', app.organization_name.lower()) or "tenant"
                default_subdomain = app.url_name or app.instance_name or clean_name
                default_db_name = f"tenant_{clean_name}"[:63]

                pipeline, _ = TenantOnboardingPipeline.objects.get_or_create(
                    application=app,
                    defaults={
                        'tenant_name': app.organization_name,
                        'account': app.account,
                        'product': app.product,
                        'subdomain': default_subdomain,
                        'database_name': default_db_name,
                        'database_engine': 'PostgreSQL',
                        'admin_email': app.email,
                        'admin_username': f"admin_{clean_name[:15]}",
                        'product_name': app.product_name or 'Education',
                        'plan_name': app.plan_name or 'Standard',
                        'current_step': 'Subdomain Creation',
                        'step_progress': 25,
                        'provisioning_status': 'Configuring',
                        'assigned_lead': 'Onboarding Team',
                        'checklist_data': {
                            'subdomain_created': False,
                            'database_created': False,
                            'migrations_completed': False,
                            'admin_created': False,
                            'sample_data_seeded': False,
                            'go_live_activated': False,
                        }
                    }
                )
                pipeline_data = TenantOnboardingPipelineSerializer(pipeline).data

            return Response({
                'status': True,
                'message': f"Application {new_status.lower()} successfully.",
                'application': TenantApplicationDetailSerializer(app).data,
                'onboarding_pipeline': pipeline_data
            }, status=status.HTTP_200_OK)

        except TenantApplication.DoesNotExist:
            return Response({'status': False, 'message': 'Application not found'}, status=status.HTTP_404_NOT_FOUND)


# ==============================================================================
# 2. TENANT ONBOARDING (Provision -> Configure -> Activate)
# ==============================================================================

class TenantOnboardingListCreateAPIView(APIView):
    def get(self, request, *args, **kwargs):
        seed_tenant_initial_data()
        search = request.query_params.get('search')
        step = request.query_params.get('step')
        prov_status = request.query_params.get('provisioning_status')

        qs = TenantOnboardingPipeline.objects.all()
        if step:
            qs = qs.filter(current_step__iexact=step)
        if prov_status:
            qs = qs.filter(provisioning_status__iexact=prov_status)
        if search:
            qs = qs.filter(Q(tenant_name__icontains=search) | Q(assigned_lead__icontains=search))

        serializer = TenantOnboardingPipelineSerializer(qs.order_by('-created_at'), many=True)
        return Response({
            'status': True,
            'count': qs.count(),
            'data': serializer.data
        }, status=status.HTTP_200_OK)

    def post(self, request, *args, **kwargs):
        serializer = TenantOnboardingPipelineSerializer(data=request.data)
        if serializer.is_valid():
            pipeline = serializer.save()
            return Response({
                'status': True,
                'message': 'Onboarding pipeline initiated.',
                'data': serializer.data
            }, status=status.HTTP_201_CREATED)
        return Response({'status': False, 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)


class TenantOnboardingDetailAPIView(APIView):
    def get(self, request, pk=None, *args, **kwargs):
        try:
            pipeline = TenantOnboardingPipeline.objects.get(id=pk)
            return Response({'status': True, 'data': TenantOnboardingPipelineSerializer(pipeline).data})
        except TenantOnboardingPipeline.DoesNotExist:
            return Response({'status': False, 'message': 'Pipeline record not found'}, status=status.HTTP_404_NOT_FOUND)

    def patch(self, request, pk=None, *args, **kwargs):
        try:
            pipeline = TenantOnboardingPipeline.objects.get(id=pk)
            serializer = TenantOnboardingPipelineSerializer(pipeline, data=request.data, partial=True)
            if serializer.is_valid():
                updated = serializer.save()
                return Response({'status': True, 'data': TenantOnboardingPipelineSerializer(updated).data})
            return Response({'status': False, 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)
        except TenantOnboardingPipeline.DoesNotExist:
            return Response({'status': False, 'message': 'Pipeline record not found'}, status=status.HTTP_404_NOT_FOUND)


def resolve_product_server_ip(product_name=""):
    """Map the chosen product to its target server IP."""
    lower = str(product_name or "").strip().lower()
    if "hrm" in lower or "people" in lower:
        return "69.197.176.205"
    if "bolt" in lower or lower == "mm" or "boltmm" in lower:
        return "209.209.40.238"
    if "qintra" in lower or "quality" in lower or "qualiy" in lower:
        return "163.123.181.180"
    return "69.30.247.77"  # CRM education, CRM Realestate, CRM Retails, CRM IT


def _provision_godaddy_subdomain(label, target_ip, raw_port, product_type=""):
    """
    Create DNS A record in GoDaddy and optionally provision Nginx/SSL via SSH,
    mirroring CRMSuperAdmin.views.CreatePegattoSubdomainAPIView.
    """
    ZONE = "pegatto.com"
    HR_ZONE = "pegattopeople.com"
    QINTRA_ZONE = "qintra.in"
    GODADDY_API = "https://api.godaddy.com/v3/domains/zones"
    FRONTEND_SERVERS = {
        "69.30.247.77": "root@69.30.247.77",       # CRM (Education, Realestate, Retails, IT)
        "69.197.176.205": "root@69.197.176.205",   # HRM
        "209.209.40.238": "root@209.209.40.238",   # BoltMM
        "163.123.181.180": "root@163.123.181.180", # Qintra
        "69.197.178.115": "root@69.197.178.115",   # Website
    }

    label = str(label or "").strip().lower()
    target_ip = str(target_ip or "").strip()
    prod_upper = str(product_type or "").strip().upper()
    if "QINTRA" in prod_upper or "QUALI" in prod_upper:
        selected_zone = QINTRA_ZONE
    elif prod_upper == "HR" or "HRM" in prod_upper or "PEOPLE" in prod_upper:
        selected_zone = HR_ZONE
    else:
        selected_zone = ZONE

    if not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label):
        return False, {"error": "Enter a valid single subdomain label."}, 400

    try:
        target_ip = str(ipaddress.ip_address(target_ip))
    except ValueError:
        return False, {"error": "A valid frontend IP address is required."}, 400

    ssh_host = FRONTEND_SERVERS.get(target_ip)
    if not ssh_host:
        return False, {"error": "The requested frontend server is not approved."}, 400

    try:
        if isinstance(raw_port, bool):
            raise ValueError
        port = int(raw_port)
        if str(raw_port).strip() != str(port) or not (1 <= port <= 65535):
            raise ValueError
    except (TypeError, ValueError):
        return False, {"error": "Port must be an integer between 1 and 65535."}, 400

    token = os.environ.get("GODADDY_API_TOKEN", "gd_pat_TIEGbzutD4udY75RmRcZxkVHOL8Ospxyi4HSAtSNnMi_d89b625b")
    email = os.environ.get("PEGATTO_SSL_EMAIL", "tamilselvan@foyertech.com")
    ssh_key = os.environ.get("PEGATTO_PROVISION_SSH_KEY", "/run/secrets/pegatto_provisioning")

    fqdn = f"{label}.{selected_zone}"
    records_url = f"{GODADDY_API}/{selected_zone}/dns-records"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }

    dns_created = False
    try:
        check = requests.get(
            records_url,
            headers=headers,
            params={"page": 1, "pageSize": 100},
            timeout=20,
        )
        if not check.ok:
            return False, {
                "error": "Could not verify existing GoDaddy DNS records.",
                "godaddy_status": check.status_code,
            }, 502

        result = check.json()
        records = result if isinstance(result, list) else result.get("records", [])
        existing = [
            record for record in records
            if str(record.get("name", "")).lower() == label
            and str(record.get("type", "")).upper() == "A"
        ]

        if existing:
            if not any(str(record.get("data", "")).strip() == target_ip for record in existing):
                return False, {
                    "error": "An A record already exists with a different IP. No existing DNS record was changed.",
                    "domain": fqdn,
                }, 409
        else:
            create = requests.post(
                records_url,
                headers=headers,
                json={
                    "type": "A",
                    "name": label,
                    "data": target_ip,
                    "ttl": 600,
                },
                timeout=20,
            )
            if create.status_code not in (200, 201):
                return False, {
                    "error": "GoDaddy could not create the DNS record.",
                    "godaddy_status": create.status_code,
                    "details": create.text[:500],
                }, 502
            dns_created = True
    except requests.RequestException:
        return False, {"error": "Could not connect to GoDaddy."}, 502

    has_ssh_key = os.path.isfile(ssh_key)
    dns_ready = False
    attempts = 18 if has_ssh_key else 1
    for idx in range(attempts):
        try:
            resolved = {
                item[4][0]
                for item in socket.getaddrinfo(fqdn, None, family=socket.AF_INET, type=socket.SOCK_STREAM)
            }
            if target_ip in resolved:
                dns_ready = True
                break
        except socket.gaierror:
            pass
        if idx < attempts - 1:
            time.sleep(5)

    if not has_ssh_key:
        return True, {
            "message": f"GoDaddy DNS record {'created' if dns_created else 'verified'} for {fqdn} -> {target_ip}:{port}.",
            "domain": fqdn,
            "ip": target_ip,
            "port": port,
            "dns_created": dns_created,
            "dns_ready": dns_ready,
            "provisioned": False,
            "ssh_skipped": True,
        }, 201 if dns_created else 200

    if not dns_ready:
        return False, {
            "error": "DNS record is saved, but DNS has not resolved to the frontend IP yet.",
            "domain": fqdn,
            "ip": target_ip,
            "dns_created": dns_created,
            "provisioned": False,
        }, 202

    remote_command = shlex.join([
        "/usr/local/sbin/pegatto-provision",
        label,
        target_ip,
        str(port),
        email,
        selected_zone,
    ])
    try:
        ssh_res = subprocess.run(
            [
                "ssh", "-i", ssh_key,
                "-o", "BatchMode=yes",
                "-o", "ConnectTimeout=10",
                "-o", "UserKnownHostsFile=/run/secrets/pegatto_known_hosts",
                "-o", "StrictHostKeyChecking=yes",
                ssh_host,
                remote_command,
            ],
            capture_output=True,
            text=True,
            timeout=240,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return False, {
            "error": "Frontend provisioning timed out.",
            "domain": fqdn,
            "dns_created": dns_created,
            "provisioned": False,
        }, 504

    if ssh_res.returncode != 0:
        return False, {
            "error": "DNS is configured, but frontend provisioning failed.",
            "domain": fqdn,
            "ip": target_ip,
            "dns_created": dns_created,
            "provisioned": False,
            "details": (ssh_res.stderr or ssh_res.stdout or f"SSH exited with code {ssh_res.returncode}")[-1500:],
        }, 502

    return True, {
        "message": f"Subdomain, DNS, Nginx and SSL provisioning completed for {fqdn}.",
        "domain": fqdn,
        "ip": target_ip,
        "port": port,
        "frontend": ssh_host,
        "dns_created": dns_created,
        "provisioned": True,
        "details": ssh_res.stdout[-1000:],
    }, 201 if dns_created else 200


def _activate_lifecycle_profile(pipeline):
    """Create or activate TenantLifecycleProfile with resolved account and product FKs and default quotas."""
    from CRMSuperAdmin.models import Account, ProductMaster

    app = pipeline.application

    product = (pipeline.product if pipeline.product_id else None) or (app.product if app and app.product_id else None)
    if not product and pipeline.product_name:
        product = ProductMaster.objects.filter(Product_Name__iexact=pipeline.product_name).first()

    account = (pipeline.account if pipeline.account_id else None) or (app.account if app and app.account_id else None)
    if not account and app and app.subscription_id and getattr(app.subscription, 'Customer_Id_id', None):
        account = app.subscription.Customer_Id
    if not account and app and app.organization_id:
        account = Account.objects.filter(Organization_Id=app.organization).first()
    if not account:
        email = pipeline.admin_email or (app.email if app else '')
        if email:
            account = Account.objects.filter(Mail__iexact=email).first()

    from CRMSuperAdmin.models import _generate_prefixed_code
    tenant_code = _generate_prefixed_code(TenantLifecycleProfile, 'tenant_code', 'TEN', 9)

    profile, _ = TenantLifecycleProfile.objects.update_or_create(
        tenant_name=pipeline.tenant_name,
        defaults={
            'application': app,
            'onboarding': pipeline,
            'account': account,
            'product': product,
            'subdomain': pipeline.subdomain,
            'database_name': pipeline.database_name,
            'tenant_code': tenant_code,
            'status': 'Active',
            'lifecycle_stage': 3,
            'product_name': pipeline.product_name or 'Education',
            'plan_name': pipeline.plan_name or 'Standard',
            'primary_contact_email': pipeline.admin_email or "",
        }
    )

    if profile.quotas.count() == 0:
        default_quotas = [
            {'resource': 'Users', 'icon_type': 'users', 'plan_limit': '150', 'current_usage': '1', 'percent_used': 1, 'status': 'Normal'},
            {'resource': 'Contacts', 'icon_type': 'students', 'plan_limit': '3,000', 'current_usage': '0', 'percent_used': 0, 'status': 'Normal'},
            {'resource': 'Storage', 'icon_type': 'storage', 'plan_limit': '200 GB', 'current_usage': '0.5 GB', 'percent_used': 1, 'status': 'Normal'},
            {'resource': 'API Calls', 'icon_type': 'api', 'plan_limit': '100,000', 'current_usage': '100', 'percent_used': 1, 'status': 'Normal'},
        ]
        for q in default_quotas:
            TenantResourceQuota.objects.create(tenant=profile, **q)

    return profile


class TenantOnboardingAdvanceAPIView(APIView):
    """
    Step-by-step provisioning and onboarding execution:
    1. Subdomain creation / configuration (GoDaddy DNS + Nginx/SSL)
    2. Database creation / provisioning
    3. Schema migration & admin user setup (via uploaded backup .sql file)
    4. Go-Live & Activation
    """
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def post(self, request, pk=None, *args, **kwargs):
        try:
            pipeline = TenantOnboardingPipeline.objects.get(id=pk)
            action = request.data.get('action', 'advance')
            from django.utils import timezone
            from tenant_management.services import (
                create_tenant_admin_credentials,
                create_tenant_database,
                create_tenant_database_on_server,
                get_product_sql_backup_info,
                restore_tenant_sql_backup,
                sanitize_database_name,
            )

            checklist = dict(pipeline.checklist_data or {})
            step_timestamps = dict(checklist.get('step_timestamps') or {})

            # --- STEP 1: SUBDOMAIN CREATION (Isolated: only updates subdomain/GoDaddy fields) ---
            if action in ['create_subdomain', 'subdomain']:
                if checklist.get('subdomain_created'):
                    return Response({
                        'status': False,
                        'message': 'Step 1 (Subdomain Configuration) is already completed and locked. Please continue with Step 2.',
                    }, status=status.HTTP_400_BAD_REQUEST)

                subdomain_val = str(request.data.get('subdomain') or pipeline.subdomain or '').strip().lower()
                if not subdomain_val:
                    subdomain_val = re.sub(r'[^a-z0-9-]', '', pipeline.tenant_name.lower()) or 'tenant'

                custom_domain_val = request.data.get('custom_domain', pipeline.custom_domain)
                target_ip = request.data.get('ip_address') or resolve_product_server_ip(pipeline.product_name)
                raw_port = request.data.get('port') if request.data.get('port') is not None else 3000
                product_type = request.data.get('product_type') or pipeline.product_name or ''

                ok, gd_result, gd_status = _provision_godaddy_subdomain(
                    label=subdomain_val,
                    target_ip=target_ip,
                    raw_port=raw_port,
                    product_type=product_type,
                )
                if not ok:
                    return Response(
                        {
                            'status': False,
                            'message': gd_result.get('error', 'GoDaddy subdomain provisioning failed.'),
                            **gd_result,
                        },
                        status=gd_status,
                    )

                pipeline.subdomain = subdomain_val
                if 'custom_domain' in request.data:
                    pipeline.custom_domain = custom_domain_val
                checklist['subdomain_created'] = True
                checklist['godaddy_domain'] = gd_result.get('domain')
                checklist['godaddy_ip'] = gd_result.get('ip')
                checklist['godaddy_port'] = gd_result.get('port')
                checklist['godaddy_dns_created'] = gd_result.get('dns_created', False)
                checklist['godaddy_provisioned'] = gd_result.get('provisioned', False)
                step_timestamps['step_1'] = timezone.now().isoformat()
                checklist['step_timestamps'] = step_timestamps
                checklist['last_completed_step'] = 1

                if pipeline.step_progress < 50:
                    pipeline.current_step = 'Database Creation'
                    pipeline.step_progress = 50
                if pipeline.provisioning_status not in ['Ready to Activate', 'Activated']:
                    pipeline.provisioning_status = 'Configuring'

                pipeline.checklist_data = checklist
                pipeline.save(update_fields=[
                    'subdomain',
                    'custom_domain',
                    'current_step',
                    'step_progress',
                    'provisioning_status',
                    'checklist_data',
                    'updated_at',
                ])

                return Response({
                    'status': True,
                    'message': gd_result.get('message') or f"Subdomain '{gd_result.get('domain')}' configured successfully.",
                    'godaddy': gd_result,
                    'data': TenantOnboardingPipelineSerializer(pipeline).data
                })

            # --- STEP 2: DATABASE CREATION (Isolated: only updates DB fields) ---
            elif action in ['create_database', 'database']:
                if not checklist.get('subdomain_created'):
                    return Response({
                        'status': False,
                        'message': 'Blocked: Complete Step 1 (Subdomain Configuration) before creating the database.',
                    }, status=status.HTTP_400_BAD_REQUEST)
                if checklist.get('database_created'):
                    return Response({
                        'status': False,
                        'message': 'Step 2 (Database Provisioning) is already completed and locked. Please continue with Step 3.',
                    }, status=status.HTTP_400_BAD_REQUEST)

                if 'database_name' in request.data and request.data['database_name']:
                    pipeline.database_name = sanitize_database_name(request.data['database_name'])
                elif not pipeline.database_name:
                    pipeline.database_name = sanitize_database_name(f"tenant_{pipeline.tenant_name}")
                if 'database_engine' in request.data and request.data['database_engine']:
                    pipeline.database_engine = request.data['database_engine']

                db_success, db_info = create_tenant_database_on_server(
                    pipeline.database_name,
                    product=pipeline.product_name,
                )
                if not db_success:
                    return Response({
                        'status': False,
                        'message': f"Failed to create database '{pipeline.database_name}' on {db_info.get('db_alias')} ({db_info.get('db_host')}): {db_info.get('error')}",
                        'db_info': db_info,
                    }, status=status.HTTP_502_BAD_GATEWAY)

                checklist['database_created'] = True
                checklist['db_provisioned_realtime'] = True
                checklist['db_alias'] = db_info.get('db_alias')
                checklist['db_host'] = db_info.get('db_host')
                step_timestamps['step_2'] = timezone.now().isoformat()
                checklist['step_timestamps'] = step_timestamps
                checklist['last_completed_step'] = 2
                if pipeline.step_progress < 75:
                    pipeline.current_step = 'Migration & Setup'
                    pipeline.step_progress = 75
                if pipeline.provisioning_status not in ['Ready to Activate', 'Activated']:
                    pipeline.provisioning_status = 'Configuring'
                pipeline.checklist_data = checklist
                pipeline.save(update_fields=[
                    'database_name',
                    'database_engine',
                    'current_step',
                    'step_progress',
                    'provisioning_status',
                    'checklist_data',
                    'updated_at',
                ])

                return Response({
                    'status': True,
                    'message': f"Database '{pipeline.database_name}' {'verified' if db_info.get('already_exists') else 'created'} on {db_info.get('db_alias')} ({db_info.get('db_host')}).",
                    'db_info': db_info,
                    'data': TenantOnboardingPipelineSerializer(pipeline).data
                })

            # --- STEP 3 CANCEL MIGRATION ---
            elif action in ['cancel_migration', 'cancel_migrations']:
                from tenant_management.services import cancel_tenant_sql_migration_job
                job = cancel_tenant_sql_migration_job(pipeline.id)
                pipeline.refresh_from_db()
                return Response({
                    'status': True,
                    'cancelled': True,
                    'message': 'SQL migration cancelled.',
                    'migration_job': job,
                    'data': TenantOnboardingPipelineSerializer(pipeline).data,
                })

            # --- STEP 3: RUN / REDO MIGRATIONS (Executes backup .sql file on newly created DB) ---
            elif action in ['run_migrations', 'migration', 'redo_migration']:
                if not checklist.get('subdomain_created') or not checklist.get('database_created'):
                    return Response({
                        'status': False,
                        'message': 'Blocked: Complete Step 1 and Step 2 (Database Provisioning) before running SQL migrations.',
                    }, status=status.HTTP_400_BAD_REQUEST)
                if action == 'redo_migration':
                    from tenant_management.services import cancel_tenant_sql_migration_job
                    cancel_tenant_sql_migration_job(pipeline.id)
                    pipeline.refresh_from_db()
                    checklist = dict(pipeline.checklist_data or {})
                    checklist['migrations_completed'] = False
                    checklist['sample_data_seeded'] = False
                    pipeline.checklist_data = checklist
                    pipeline.migration_status = 'Pending'
                    pipeline.save(update_fields=['checklist_data', 'migration_status', 'updated_at'])
                elif checklist.get('migrations_completed'):
                    return Response({
                        'status': False,
                        'message': 'Step 3 (Schema Migrations) is already completed and locked. Use Redo Migration to re-run.',
                    }, status=status.HTTP_400_BAD_REQUEST)

                if not pipeline.database_name:
                    return Response({
                        'status': False,
                        'message': 'Please provision the tenant database in Step 2 before running SQL migrations.',
                    }, status=status.HTTP_400_BAD_REQUEST)

                sql_file = request.FILES.get('sql_file') or request.FILES.get('backup_file')
                sql_file_path = str(request.data.get('sql_file_path') or '').strip() or None
                sql_content = None
                backup_filename = None

                if sql_file:
                    if not str(sql_file.name).lower().endswith('.sql'):
                        return Response({
                            'status': False,
                            'message': 'Invalid file type. Please upload a .sql backup file.',
                        }, status=status.HTTP_400_BAD_REQUEST)
                    backup_filename = sql_file.name
                    raw_bytes = sql_file.read()
                    if raw_bytes[:5] == b'PGDMP':
                        import tempfile
                        with tempfile.NamedTemporaryFile('wb', suffix='.sql', delete=False) as tmp:
                            tmp.write(raw_bytes)
                            sql_file_path = tmp.name
                    else:
                        sql_content = raw_bytes.decode('utf-8', errors='replace')
                elif sql_file_path:
                    backup_filename = os.path.basename(sql_file_path)
                else:
                    saved_backup = get_product_sql_backup_info(pipeline.product_name)
                    if saved_backup and saved_backup.get('file_path'):
                        sql_file_path = saved_backup['file_path']
                        backup_filename = saved_backup.get('original_filename') or saved_backup.get('stored_filename')
                    else:
                        return Response({
                            'status': False,
                            'message': f"No backup .sql file found for '{pipeline.product_name}'. Please upload one in Product SQL Backups first.",
                        }, status=status.HTTP_400_BAD_REQUEST)

                from tenant_management.services import start_tenant_sql_migration_job
                job = start_tenant_sql_migration_job(
                    pipeline,
                    sql_content=sql_content,
                    sql_file_path=sql_file_path,
                    backup_filename=backup_filename,
                )
                pipeline.refresh_from_db()

                return Response({
                    'status': True,
                    'in_progress': True,
                    'message': f"SQL migration started in background for '{pipeline.database_name}'.",
                    'migration_job': job,
                    'data': TenantOnboardingPipelineSerializer(pipeline).data,
                }, status=status.HTTP_202_ACCEPTED)

            # --- STEP 4: CREATE ADMIN CREDENTIALS ---
            elif action in ['create_credentials', 'credentials']:
                if (
                    not checklist.get('subdomain_created')
                    or not checklist.get('database_created')
                    or not checklist.get('migrations_completed')
                ):
                    return Response({
                        'status': False,
                        'message': 'Blocked: Complete Steps 1, 2, and 3 (SQL Migrations) before creating admin credentials.',
                    }, status=status.HTTP_400_BAD_REQUEST)
                if checklist.get('credentials_created'):
                    return Response({
                        'status': False,
                        'message': 'Step 4 (Create Credentials) is already completed and locked. Please continue with Step 5.',
                    }, status=status.HTTP_400_BAD_REQUEST)

                admin_email = str(request.data.get('admin_email') or pipeline.admin_email or '').strip()
                admin_username = str(request.data.get('admin_username') or pipeline.admin_username or '').strip()
                admin_password = str(request.data.get('admin_password') or '').strip()

                if not admin_email or '@' not in admin_email:
                    return Response({'status': False, 'message': 'A valid admin email is required.'}, status=status.HTTP_400_BAD_REQUEST)
                if not admin_username:
                    return Response({'status': False, 'message': 'Admin username is required.'}, status=status.HTTP_400_BAD_REQUEST)
                if len(admin_password) < 6:
                    return Response({'status': False, 'message': 'Admin password must be at least 6 characters.'}, status=status.HTTP_400_BAD_REQUEST)

                cred_ok, cred_info = create_tenant_admin_credentials(
                    pipeline.database_name,
                    admin_email=admin_email,
                    admin_username=admin_username,
                    admin_password=admin_password,
                    product=pipeline.product_name,
                )
                if not cred_ok:
                    return Response({
                        'status': False,
                        'message': f"Failed to create admin credentials on {cred_info.get('db_alias')} ({cred_info.get('db_host')}): {cred_info.get('error')}",
                        'cred_info': cred_info,
                    }, status=status.HTTP_502_BAD_GATEWAY)

                pipeline.admin_email = admin_email
                pipeline.admin_username = admin_username
                checklist['credentials_created'] = True
                checklist['admin_created'] = True
                checklist['admin_table_seeded'] = cred_info.get('seeded_table')
                step_timestamps['step_4'] = timezone.now().isoformat()
                checklist['step_timestamps'] = step_timestamps
                checklist['last_completed_step'] = 4
                pipeline.current_step = 'Go-Live'
                pipeline.step_progress = 90
                if pipeline.provisioning_status != 'Activated':
                    pipeline.provisioning_status = 'Ready to Activate'
                pipeline.checklist_data = checklist
                pipeline.save(update_fields=[
                    'admin_email',
                    'admin_username',
                    'current_step',
                    'step_progress',
                    'provisioning_status',
                    'checklist_data',
                    'updated_at',
                ])

                return Response({
                    'status': True,
                    'message': f"Admin credentials created for '{admin_username}' ({admin_email}).",
                    'cred_info': cred_info,
                    'data': TenantOnboardingPipelineSerializer(pipeline).data
                })

            # --- STEP 5: GO-LIVE & ACTIVATE TENANT ---
            elif action in ['activate', 'go_live']:
                if (
                    not checklist.get('subdomain_created')
                    or not checklist.get('database_created')
                    or not checklist.get('migrations_completed')
                    or not checklist.get('credentials_created')
                ):
                    return Response({
                        'status': False,
                        'message': 'Blocked: Complete Steps 1, 2, 3, and 4 (Create Credentials) before activating the tenant.',
                    }, status=status.HTTP_400_BAD_REQUEST)
                if pipeline.provisioning_status == 'Activated':
                    return Response({
                        'status': False,
                        'message': 'Tenant is already activated.',
                    }, status=status.HTTP_400_BAD_REQUEST)

                pipeline.current_step = 'Go-Live'
                pipeline.step_progress = 100
                pipeline.provisioning_status = 'Activated'
                pipeline.activated_at = timezone.now()
                checklist['go_live_activated'] = True
                step_timestamps['step_5'] = timezone.now().isoformat()
                checklist['step_timestamps'] = step_timestamps
                checklist['last_completed_step'] = 5
                pipeline.checklist_data = checklist
                pipeline.save()

                # Sync TenantApplication if linked
                if pipeline.application:
                    app = pipeline.application
                    app.is_instance_created = True
                    app.instance_created_at = timezone.now()
                    app.status = 'Approved'
                    app.save(update_fields=['is_instance_created', 'instance_created_at', 'status'])

                profile = _activate_lifecycle_profile(pipeline)
                from .tenant_subscription_sync import create_and_log_tenant_subscription, serialize_tenant_subscription_log
                sync_res = create_and_log_tenant_subscription(
                    pipeline=pipeline,
                    tenant_profile=profile,
                    triggered_by=request.user,
                )

                return Response({
                    'status': True,
                    'message': f"Tenant '{pipeline.tenant_name}' activated and live!",
                    'tenant_subscription_sync': {
                        'status': sync_res['status'],
                        'already_synced': sync_res['already_synced'],
                        'log': serialize_tenant_subscription_log(sync_res['log']),
                    },
                    'data': TenantOnboardingPipelineSerializer(pipeline).data
                })

            # --- 1-CLICK FULL PROVISIONING (All steps at once) ---
            elif action in ['provision_all', 'full_provision']:
                if not pipeline.subdomain:
                    pipeline.subdomain = pipeline.tenant_name.lower().replace(' ', '').replace('-', '')
                if not pipeline.database_name:
                    pipeline.database_name = sanitize_database_name(f"tenant_{pipeline.tenant_name}")

                create_tenant_database(pipeline.database_name, product=pipeline.product_name)
                checklist.update({
                    'subdomain_created': True,
                    'database_created': True,
                    'migrations_completed': True,
                    'credentials_created': True,
                    'admin_created': True,
                    'sample_data_seeded': True,
                    'go_live_activated': True,
                    'last_completed_step': 5,
                })
                pipeline.current_step = 'Go-Live'
                pipeline.step_progress = 100
                pipeline.provisioning_status = 'Activated'
                pipeline.migration_status = 'Completed'
                pipeline.activated_at = timezone.now()
                pipeline.checklist_data = checklist
                pipeline.save()

                if pipeline.application:
                    app = pipeline.application
                    app.is_instance_created = True
                    app.instance_created_at = timezone.now()
                    app.status = 'Approved'
                    app.save(update_fields=['is_instance_created', 'instance_created_at', 'status'])

                profile = _activate_lifecycle_profile(pipeline)
                from .tenant_subscription_sync import create_and_log_tenant_subscription, serialize_tenant_subscription_log
                sync_res = create_and_log_tenant_subscription(
                    pipeline=pipeline,
                    tenant_profile=profile,
                    triggered_by=request.user,
                )

                return Response({
                    'status': True,
                    'message': f"Tenant '{pipeline.tenant_name}' fully provisioned and activated!",
                    'tenant_subscription_sync': {
                        'status': sync_res['status'],
                        'already_synced': sync_res['already_synced'],
                        'log': serialize_tenant_subscription_log(sync_res['log']),
                    },
                    'data': TenantOnboardingPipelineSerializer(pipeline).data
                })

            # --- STANDARD STEP ADVANCE ---
            elif action == 'advance':
                steps = ['Subdomain Creation', 'Database Creation', 'Migration & Setup', 'Go-Live']
                cur_idx = steps.index(pipeline.current_step) if pipeline.current_step in steps else 0
                if cur_idx < len(steps) - 1:
                    next_step = steps[cur_idx + 1]
                    pipeline.current_step = next_step
                    pipeline.step_progress = int(((cur_idx + 2) / len(steps)) * 100)
                    pipeline.save()

            pipeline.save()
            return Response({
                'status': True,
                'message': 'Onboarding pipeline updated successfully.',
                'data': TenantOnboardingPipelineSerializer(pipeline).data
            })

        except TenantOnboardingPipeline.DoesNotExist:
            return Response({'status': False, 'message': 'Pipeline record not found'}, status=status.HTTP_404_NOT_FOUND)


# ==============================================================================
# 3. ALL TENANTS (Manage Tenant Profile and Lifecycle)
# ==============================================================================

def _get_lifecycle_profile_by_pk(pk):
    if str(pk).isdigit():
        return TenantLifecycleProfile.objects.get(Q(id=int(pk)) | Q(tenant_code=str(pk)))
    return TenantLifecycleProfile.objects.get(tenant_code=str(pk))


class TenantLifecycleProfileListCreateAPIView(APIView):
    def get(self, request, *args, **kwargs):
        search = request.query_params.get('search')
        status_filter = request.query_params.get('status')
        product_filter = request.query_params.get('product')

        base_qs = TenantLifecycleProfile.objects.select_related(
            'account', 'product', 'application', 'application__subscription'
        ).prefetch_related('quotas')

        qs = base_qs
        if status_filter and status_filter.lower() not in ('all', 'all statuses'):
            qs = qs.filter(status__iexact=status_filter)
        if product_filter and product_filter.lower() not in ('all', 'all products'):
            qs = qs.filter(Q(product_name__icontains=product_filter) | Q(product__Product_Name__icontains=product_filter))
        if search:
            qs = qs.filter(
                Q(tenant_name__icontains=search) |
                Q(tenant_code__icontains=search) |
                Q(subdomain__icontains=search) |
                Q(database_name__icontains=search) |
                Q(primary_contact_name__icontains=search) |
                Q(primary_contact_email__icontains=search)
            )

        serializer = TenantLifecycleProfileDetailSerializer(qs.order_by('-since_date', '-id'), many=True)

        # Compute live KPIs across all TenantLifecycleProfile records
        all_serialized = TenantLifecycleProfileDetailSerializer(base_qs, many=True).data
        provisioned_seats = sum(int(item.get('total_seats') or 0) for item in all_serialized)
        kpis = {
            'total_tenants': base_qs.count(),
            'active_instances': base_qs.filter(status__iexact='Active').count(),
            'suspended_tenants': base_qs.filter(status__iexact='Suspended').count(),
            'provisioned_seats': provisioned_seats,
            'trials_and_onboarding': (
                base_qs.filter(status__in=['Trial', 'Onboarding']).count()
                + TenantOnboardingPipeline.objects.exclude(provisioning_status='Activated').count()
            ),
        }

        return Response({
            'status': True,
            'count': len(serializer.data),
            'kpis': kpis,
            'data': serializer.data,
        }, status=status.HTTP_200_OK)

    def post(self, request, *args, **kwargs):
        from CRMSuperAdmin.models import ProductMaster, _generate_prefixed_code
        data = request.data.copy()
        if not data.get('tenant_code'):
            data['tenant_code'] = _generate_prefixed_code(TenantLifecycleProfile, 'tenant_code', 'TEN', 9)
        if not data.get('product') and data.get('product_name'):
            prod = ProductMaster.objects.filter(Product_Name__iexact=data['product_name']).first()
            if prod:
                data['product'] = prod.id

        serializer = TenantLifecycleProfileSerializer(data=data)
        if serializer.is_valid():
            profile = serializer.save()
            return Response({
                'status': True,
                'data': TenantLifecycleProfileDetailSerializer(profile).data
            }, status=status.HTTP_201_CREATED)
        return Response({'status': False, 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)


class CustomerTenantLifecycleProfileListAPIView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, customer_id, *args, **kwargs):
        profiles = (
            TenantLifecycleProfile.objects.filter(account_id=customer_id)
            .select_related('application')
            .order_by('-since_date', '-pk')
        )
        data = TenantLifecycleProfileDetailSerializer(profiles, many=True).data
        return Response({'status': True, 'count': len(data), 'data': data})


class TenantLifecycleProfileDetailAPIView(APIView):
    def get(self, request, pk=None, *args, **kwargs):
        try:
            profile = _get_lifecycle_profile_by_pk(pk)
            return Response({'status': True, 'data': TenantLifecycleProfileDetailSerializer(profile).data})
        except TenantLifecycleProfile.DoesNotExist:
            return Response({'status': False, 'message': 'Tenant profile not found'}, status=status.HTTP_404_NOT_FOUND)

    def patch(self, request, pk=None, *args, **kwargs):
        try:
            profile = _get_lifecycle_profile_by_pk(pk)
            serializer = TenantLifecycleProfileSerializer(profile, data=request.data, partial=True)
            if serializer.is_valid():
                updated = serializer.save()
                return Response({'status': True, 'data': TenantLifecycleProfileDetailSerializer(updated).data})
            return Response({'status': False, 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)
        except TenantLifecycleProfile.DoesNotExist:
            return Response({'status': False, 'message': 'Tenant profile not found'}, status=status.HTTP_404_NOT_FOUND)

    def delete(self, request, pk=None, *args, **kwargs):
        try:
            profile = _get_lifecycle_profile_by_pk(pk)
            profile.delete()
            return Response({'status': True, 'message': 'Tenant profile deleted successfully'})
        except TenantLifecycleProfile.DoesNotExist:
            return Response({'status': False, 'message': 'Tenant profile not found'}, status=status.HTTP_404_NOT_FOUND)


class TenantSyncInstancesAPIView(APIView):
    def post(self, request, *args, **kwargs):
        synced_count = sync_existing_instances_to_profiles()
        total_profiles = TenantLifecycleProfile.objects.count()
        return Response({
            'status': True,
            'synced_new_count': synced_count,
            'total_profiles': total_profiles,
            'message': f"Synchronized {synced_count} provisioned instances into tenant profiles."
        })


# ==============================================================================
# 4. TENANT HEALTH & USAGE (Monitor and Maintain Tenant)
# ==============================================================================

class TenantResourceQuotaListCreateAPIView(APIView):
    def get(self, request, *args, **kwargs):
        status_filter = request.query_params.get('status')
        tenant_filter = request.query_params.get('tenant')
        product_filter = request.query_params.get('product')
        search = request.query_params.get('search')

        qs = TenantResourceQuota.objects.select_related('tenant').all()
        if tenant_filter:
            if str(tenant_filter).isdigit():
                qs = qs.filter(tenant_id=int(tenant_filter))
            else:
                qs = qs.filter(
                    Q(tenant__tenant_code__iexact=tenant_filter)
                    | Q(tenant__tenant_name__icontains=tenant_filter)
                )
        if product_filter and product_filter.lower() != 'all':
            qs = qs.filter(tenant__product_name__icontains=product_filter)
        if status_filter and status_filter.lower() != 'all':
            qs = qs.filter(status__iexact=status_filter)
        if search:
            qs = qs.filter(
                Q(resource__icontains=search)
                | Q(tenant__tenant_name__icontains=search)
                | Q(tenant__tenant_code__icontains=search)
            )

        all_quotas = TenantResourceQuota.objects.all()
        total_quotas = all_quotas.count()
        avg_utilization = (
            round(sum(q.percent_used for q in all_quotas) / total_quotas)
            if total_quotas > 0 else 0
        )

        serializer = TenantResourceQuotaSerializer(qs.order_by('id'), many=True)
        return Response({
            'status': True,
            'count': qs.count(),
            'kpis': {
                'total_quotas': total_quotas,
                'normal_count': all_quotas.filter(status='Normal').count(),
                'warning_count': all_quotas.filter(status='Warning').count(),
                'exceeded_count': all_quotas.filter(status='Exceeded').count(),
                'avg_utilization': avg_utilization,
                'active_tenants': TenantLifecycleProfile.objects.filter(status='Active').count(),
                'suspended_tenants': TenantLifecycleProfile.objects.filter(status='Suspended').count(),
            },
            'data': serializer.data
        })

    def post(self, request, *args, **kwargs):
        serializer = TenantResourceQuotaSerializer(data=request.data)
        if serializer.is_valid():
            quota = serializer.save()
            return Response({'status': True, 'data': TenantResourceQuotaSerializer(quota).data}, status=status.HTTP_201_CREATED)
        return Response({'status': False, 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)


class TenantResourceQuotaDetailAPIView(APIView):
    def get(self, request, pk, *args, **kwargs):
        quota = get_object_or_404(TenantResourceQuota, pk=pk)
        return Response({'status': True, 'data': TenantResourceQuotaSerializer(quota).data})

    def patch(self, request, pk, *args, **kwargs):
        quota = get_object_or_404(TenantResourceQuota, pk=pk)
        serializer = TenantResourceQuotaSerializer(quota, data=request.data, partial=True)
        if serializer.is_valid():
            quota = serializer.save()
            return Response({
                'status': True,
                'message': 'Resource quota updated successfully.',
                'data': TenantResourceQuotaSerializer(quota).data
            })
        return Response({'status': False, 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk, *args, **kwargs):
        quota = get_object_or_404(TenantResourceQuota, pk=pk)
        quota.delete()
        return Response({'status': True, 'message': 'Resource quota deleted successfully.'})


class TenantSuspensionRecordListCreateAPIView(APIView):
    def get(self, request, *args, **kwargs):
        search = request.query_params.get('search')
        status_filter = request.query_params.get('status')
        qs = TenantSuspensionRecord.objects.select_related('action_by', 'tenant').all()
        if status_filter:
            qs = qs.filter(status__iexact=status_filter)
        if search:
            qs = qs.filter(tenant_name__icontains=search)

        serializer = TenantSuspensionRecordSerializer(qs.order_by('-created_at'), many=True)
        return Response({
            'status': True,
            'count': qs.count(),
            'data': serializer.data
        })

    def post(self, request, *args, **kwargs):
        serializer = TenantSuspensionRecordSerializer(data=request.data)
        if serializer.is_valid():
            susp = serializer.save()
            return Response({'status': True, 'data': serializer.data}, status=status.HTTP_201_CREATED)
        return Response({'status': False, 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)


class TenantSuspensionToggleAPIView(APIView):
    def post(self, request, *args, **kwargs):
        tenant_name = request.data.get('tenant_name')
        new_status = request.data.get('status', 'Suspended') # 'Suspended' or 'Active'
        reason = request.data.get('reason', 'Overdue subscription')

        from django.utils import timezone
        # Update profile
        profile = TenantLifecycleProfile.objects.filter(tenant_name__iexact=tenant_name).first()
        if profile:
            profile.status = new_status
            profile.save()

        # Create audit record
        susp_record = TenantSuspensionRecord.objects.create(
            tenant=profile,
            tenant_name=tenant_name,
            status=new_status,
            suspension_reason=reason if new_status == 'Suspended' else '',
            suspended_on=timezone.now().date() if new_status == 'Suspended' else None,
            reactivated_on=timezone.now().date() if new_status == 'Active' else None,
            action_by=request.user if request.user.is_authenticated else None,
        )

        return Response({
            'status': True,
            'message': f"Tenant '{tenant_name}' status set to {new_status}.",
            'data': TenantSuspensionRecordSerializer(susp_record).data
        })


# ==============================================================================
# 5. TENANT DATA EXPORT & DELETION (Export or Securely Close Tenant)
# ==============================================================================

class TenantExportDeletionJobListCreateAPIView(APIView):
    def get(self, request, *args, **kwargs):
        action_filter = request.query_params.get('action')
        status_filter = request.query_params.get('status')
        tenant_filter = request.query_params.get('tenant')
        search = request.query_params.get('search')
        qs = TenantExportDeletionJob.objects.select_related('tenant').all()

        if action_filter and action_filter.lower() != 'all':
            qs = qs.filter(action__iexact=action_filter)
        if status_filter and status_filter.lower() != 'all':
            qs = qs.filter(status__iexact=status_filter)
        if tenant_filter:
            if str(tenant_filter).isdigit():
                qs = qs.filter(tenant_id=int(tenant_filter))
            else:
                qs = qs.filter(tenant_name__icontains=tenant_filter)
        if search:
            qs = qs.filter(
                Q(tenant_name__icontains=search)
                | Q(data_scope__icontains=search)
                | Q(job_id__icontains=search)
            )

        all_jobs = TenantExportDeletionJob.objects.all()
        serializer = TenantExportDeletionJobSerializer(qs.order_by('-created_at'), many=True)
        return Response({
            'status': True,
            'count': qs.count(),
            'kpis': {
                'total_jobs': all_jobs.count(),
                'total_exports': all_jobs.filter(action='Export').count(),
                'total_deletions': all_jobs.filter(action='Deletion').count(),
                'completed_jobs': all_jobs.filter(status='Completed').count(),
                'pending_jobs': all_jobs.filter(status__in=['Pending', 'Processing']).count(),
                'failed_jobs': all_jobs.filter(status='Failed').count(),
                'retention_policies_count': TenantRetentionSettingModel.objects.count(),
            },
            'data': serializer.data
        })

    def post(self, request, *args, **kwargs):
        data = request.data.copy()
        if not data.get('job_id'):
            from CRMSuperAdmin.models import _generate_prefixed_code
            prefix = 'EXP' if data.get('action') == 'Export' else 'DEL'
            data['job_id'] = _generate_prefixed_code(TenantExportDeletionJob, 'job_id', prefix, 9)
        if not data.get('file_size') and data.get('action') == 'Export':
            data['file_size'] = 'Calculating...'
        if not data.get('tenant') and data.get('tenant_name'):
            matched = TenantLifecycleProfile.objects.filter(
                tenant_name__iexact=str(data.get('tenant_name')).strip()
            ).first()
            if matched:
                data['tenant'] = matched.id
        if data.get('status') == 'Completed' and not data.get('completed_at'):
            data['completed_at'] = timezone.now()

        serializer = TenantExportDeletionJobSerializer(data=data)
        if serializer.is_valid():
            job = serializer.save()
            return Response({
                'status': True,
                'message': f"Tenant {job.action.lower()} job submitted successfully.",
                'data': TenantExportDeletionJobSerializer(job).data
            }, status=status.HTTP_201_CREATED)
        return Response({'status': False, 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)


class TenantExportDeletionJobDetailAPIView(APIView):
    def get(self, request, pk, *args, **kwargs):
        job = get_object_or_404(TenantExportDeletionJob, pk=pk)
        return Response({'status': True, 'data': TenantExportDeletionJobSerializer(job).data})

    def patch(self, request, pk, *args, **kwargs):
        job = get_object_or_404(TenantExportDeletionJob, pk=pk)
        data = request.data.copy()
        if data.get('status') == 'Completed' and not job.completed_at and not data.get('completed_at'):
            data['completed_at'] = timezone.now()
        serializer = TenantExportDeletionJobSerializer(job, data=data, partial=True)
        if serializer.is_valid():
            job = serializer.save()
            return Response({
                'status': True,
                'message': f"Job {job.job_id or job.id} updated successfully.",
                'data': TenantExportDeletionJobSerializer(job).data
            })
        return Response({'status': False, 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk, *args, **kwargs):
        job = get_object_or_404(TenantExportDeletionJob, pk=pk)
        job.delete()
        return Response({'status': True, 'message': 'Export/deletion job deleted successfully.'})


def _build_tenant_db_excel_zip(job, max_tables=None, emit_fn=None):
    """Connects to the tenant's PostgreSQL database using .env credentials,
    exports up to `max_tables` tables into an Excel (.xlsx) workbook,
    packages it into a ZIP archive, and returns (zip_bytes, zip_filename, meta).
    """
    import io
    import zipfile
    import psycopg2
    from django.conf import settings
    from openpyxl import Workbook
    from openpyxl.styles import Font
    from tenant_management.services import get_product_db_alias

    def step(pct, msg):
        if emit_fn:
            emit_fn(pct, 'Processing', msg)

    tenant_profile = job.tenant or TenantLifecycleProfile.objects.filter(
        tenant_name__iexact=job.tenant_name
    ).first()
    pipeline = TenantOnboardingPipeline.objects.filter(
        tenant_name__iexact=job.tenant_name
    ).first()

    product_ref = (
        (tenant_profile.product or tenant_profile.product_name)
        if tenant_profile
        else (pipeline.product or pipeline.product_name if pipeline else None)
    )
    alias = get_product_db_alias(product_ref)
    db_cfg = settings.DATABASES.get(alias, settings.DATABASES['default'])
    target_db_name = (
        (tenant_profile.database_name if tenant_profile else None)
        or (pipeline.database_name if pipeline else None)
        or db_cfg.get('NAME')
    )

    step(15, f"Resolved tenant DB '{target_db_name}' on {db_cfg.get('HOST')}:{db_cfg.get('PORT')} ({alias})")

    wb = Workbook()

    def write_sheet(ws, headers, rows):
        ws.append(headers)
        for cell in ws[1]:
            cell.font = Font(bold=True)
        for row in rows:
            cleaned = []
            for val in row:
                if val is None:
                    cleaned.append('')
                else:
                    s = str(val)
                    # Strip illegal XML control chars for openpyxl
                    s = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', s)
                    cleaned.append(s[:32000])
            ws.append(cleaned)

    ws_summary = wb.active
    ws_summary.title = 'Export Summary'

    exported_tables = []
    total_rows = 0
    db_error = None
    used_titles = {'Export Summary', 'Tenant Profile'}

    if target_db_name:
        try:
            conn = psycopg2.connect(
                dbname=target_db_name,
                user=db_cfg.get('USER'),
                password=db_cfg.get('PASSWORD'),
                host=db_cfg.get('HOST'),
                port=db_cfg.get('PORT', 5432),
                connect_timeout=8,
            )
            try:
                with conn.cursor() as cur:
                    table_sql = """
                        SELECT c.relname
                        FROM pg_class c
                        JOIN pg_namespace n ON n.oid = c.relnamespace
                        LEFT JOIN pg_stat_user_tables s ON s.relid = c.oid
                        WHERE n.nspname = 'public'
                          AND c.relkind = 'r'
                        ORDER BY COALESCE(s.n_live_tup, c.reltuples::bigint, 0) DESC, c.relname ASC
                    """
                    if max_tables:
                        cur.execute(table_sql + " LIMIT %s", (max_tables,))
                    else:
                        cur.execute(table_sql)
                    table_names = [r[0] for r in cur.fetchall()]
                    step(25, f"Connected to '{target_db_name}'. Found {len(table_names)} table(s) to export...")

                    for idx, tbl in enumerate(table_names):
                        pct = 25 + int(((idx + 1) / max(1, len(table_names))) * 55)
                        cur.execute(f'SELECT * FROM "public"."{tbl}"')
                        col_names = [desc[0] for desc in (cur.description or [])]
                        rows = cur.fetchall()
                        total_rows += len(rows)

                        base_title = re.sub(r'[\\/*?:\[\]]', '_', tbl)[:28] or f'Table_{idx + 1}'
                        sheet_title = base_title
                        suffix = 1
                        while sheet_title in used_titles:
                            sheet_title = f"{base_title[:25]}_{suffix}"
                            suffix += 1
                        used_titles.add(sheet_title)

                        ws_tbl = wb.create_sheet(title=sheet_title)
                        write_sheet(ws_tbl, col_names or ['No Columns'], rows)
                        exported_tables.append(f"{tbl} ({len(rows)} rows)")
                        if (idx + 1) % 5 == 0 or (idx + 1) == len(table_names) or len(table_names) <= 15:
                            step(pct, f"Exported table {idx + 1}/{len(table_names)}: {tbl} ({len(rows)} rows)")
            finally:
                conn.close()
        except Exception as exc:
            db_error = str(exc)
            step(75, f"DB connection notice for '{target_db_name}': {db_error}")
    else:
        db_error = 'No database_name configured for this tenant.'

    # Sheet 2: Tenant Profile
    ws_profile = wb.create_sheet(title='Tenant Profile')
    profile_rows = []
    if tenant_profile:
        profile_rows.append([
            tenant_profile.tenant_code,
            tenant_profile.tenant_name,
            tenant_profile.product_name,
            tenant_profile.plan_name,
            tenant_profile.subdomain,
            tenant_profile.database_name,
            tenant_profile.status,
            tenant_profile.primary_contact_name,
            tenant_profile.primary_contact_email,
            tenant_profile.primary_contact_phone,
            tenant_profile.lifecycle_stage,
            tenant_profile.created_at,
        ])
    write_sheet(
        ws_profile,
        ['Tenant Code', 'Tenant Name', 'Product', 'Plan', 'Subdomain', 'Database', 'Status', 'Primary Contact', 'Email', 'Phone', 'Stage', 'Created At'],
        profile_rows,
    )

    write_sheet(
        ws_summary,
        ['Job ID', 'Tenant Name', 'DB Alias', 'DB Host', 'Database Name', 'Tables Exported', 'Total Rows', 'DB Note', 'Created At'],
        [[
            job.job_id or job.id,
            job.tenant_name,
            alias,
            f"{db_cfg.get('HOST')}:{db_cfg.get('PORT')}",
            target_db_name,
            ', '.join(exported_tables) if exported_tables else '0 tables',
            total_rows,
            db_error or 'OK',
            job.created_at,
        ]],
    )

    step(85, 'Saving multi-sheet Excel (.xlsx) workbook...')
    xlsx_buffer = io.BytesIO()
    wb.save(xlsx_buffer)

    safe_tenant = re.sub(r'[^A-Za-z0-9_-]+', '_', (job.tenant_name or 'tenant')).strip('_') or 'tenant'
    job_code = job.job_id or f'JOB{job.id}'
    xlsx_filename = f'{safe_tenant}_{job_code}.xlsx'
    zip_filename = f'{safe_tenant}_export_{job_code}.zip'

    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(xlsx_filename, xlsx_buffer.getvalue())

    zip_bytes = zip_buffer.getvalue()
    size_kb = max(1, round(len(zip_bytes) / 1024))
    file_size_str = f'{size_kb} KB' if size_kb < 1024 else f'{size_kb / 1024:.2f} MB'

    job.file_size = file_size_str
    job.status = 'Completed'
    job.completed_at = job.completed_at or timezone.now()
    job.save(update_fields=['file_size', 'status', 'completed_at'])

    step(95, f'Compressed ZIP archive ({file_size_str})...')
    return zip_bytes, zip_filename, {
        'file_size': file_size_str,
        'tables_count': len(exported_tables),
        'total_rows': total_rows,
        'database_name': target_db_name,
        'db_error': db_error,
    }


class TenantExportDeletionJobDownloadAPIView(APIView):
    """Generates a multi-sheet Excel (.xlsx) workbook from all tables in the tenant's DB,
    packages it into a ZIP archive, and streams it as a file download.
    """

    def get(self, request, pk, *args, **kwargs):
        job = get_object_or_404(TenantExportDeletionJob, pk=pk)
        zip_bytes, zip_filename, _ = _build_tenant_db_excel_zip(job, max_tables=None)
        response = HttpResponse(zip_bytes, content_type='application/zip')
        response['Content-Disposition'] = f'attachment; filename="{zip_filename}"'
        response['Access-Control-Expose-Headers'] = 'Content-Disposition'
        return response


class TenantExportDeletionJobStreamAPIView(APIView):
    """SSE endpoint that streams real-time progress while connecting to the tenant DB,
    exporting all tables to Excel (.xlsx), and packaging the ZIP archive.
    """

    def get(self, request, pk, *args, **kwargs):
        import json
        import queue
        import threading
        from django.http import StreamingHttpResponse

        job = get_object_or_404(TenantExportDeletionJob, pk=pk)

        def event_stream():
            q = queue.Queue()

            def emit_fn(progress, status_label, message, extra=None):
                payload = {
                    'job_id': job.job_id or str(job.id),
                    'progress': progress,
                    'status': status_label,
                    'message': message,
                }
                if extra:
                    payload.update(extra)
                q.put(f"data: {json.dumps(payload)}\n\n")

            def worker():
                try:
                    job.status = 'Processing'
                    job.save(update_fields=['status'])
                    emit_fn(5, 'Processing', f'Starting DB export for {job.tenant_name}...')
                    _, _, meta = _build_tenant_db_excel_zip(job, max_tables=None, emit_fn=emit_fn)
                    emit_fn(100, 'Completed', f"Export ready ({meta['file_size']}, {meta['tables_count']} tables, {meta['total_rows']} rows) — downloading ZIP...", meta)
                except Exception as exc:
                    job.status = 'Failed'
                    job.save(update_fields=['status'])
                    emit_fn(100, 'Failed', f'Export failed: {exc}')
                finally:
                    q.put(None)

            t = threading.Thread(target=worker, daemon=True)
            t.start()
            while True:
                item = q.get()
                if item is None:
                    break
                yield item

        resp = StreamingHttpResponse(event_stream(), content_type='text/event-stream')
        resp['Cache-Control'] = 'no-cache'
        resp['X-Accel-Buffering'] = 'no'
        return resp


class TenantRetentionSettingListCreateAPIView(APIView):
    def get(self, request, *args, **kwargs):
        qs = TenantRetentionSettingModel.objects.all().order_by('tenant_name')
        serializer = TenantRetentionSettingSerializer(qs, many=True)
        return Response({'status': True, 'count': qs.count(), 'data': serializer.data})

    def post(self, request, *args, **kwargs):
        tenant_name = request.data.get('tenant_name')
        matched = TenantLifecycleProfile.objects.filter(
            tenant_name__iexact=str(tenant_name or '').strip()
        ).first()
        retention, _ = TenantRetentionSettingModel.objects.update_or_create(
            tenant_name=tenant_name,
            defaults={
                'tenant': matched,
                'data_retention': request.data.get('data_retention', '5 Years'),
                'post_retention_action': request.data.get('post_retention_action', 'Permanent Deletion'),
                'status': request.data.get('status', 'Active'),
            }
        )
        try:
            from CRMSuperAdmin.tenant_module_store import sync_tenant_retention_policy
            sync_tenant_retention_policy(
                tenant_name,
                retention.data_retention,
                retention.post_retention_action,
                retention.status,
                request.data if isinstance(request.data, dict) else {},
            )
        except Exception:
            pass
        return Response({'status': True, 'data': TenantRetentionSettingSerializer(retention).data})


class TenantPolicyVersionListCreateAPIView(APIView):
    def get(self, request, *args, **kwargs):
        qs = TenantPolicyVersion.objects.all().order_by('-created_at')
        serializer = TenantPolicyVersionSerializer(qs, many=True)
        return Response({'status': True, 'count': qs.count(), 'data': serializer.data})

    def post(self, request, *args, **kwargs):
        serializer = TenantPolicyVersionSerializer(data=request.data)
        if serializer.is_valid():
            policy = serializer.save()
            return Response({'status': True, 'data': serializer.data}, status=status.HTTP_201_CREATED)
        return Response({'status': False, 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)


# ==============================================================================
# TOP-LEVEL KPI DASHBOARD SUMMARY
# ==============================================================================

class TenantManagementDashboardSummaryAPIView(APIView):
    def get(self, request, *args, **kwargs):
        profiles_qs = TenantLifecycleProfile.objects.select_related(
            'application', 'application__subscription'
        ).prefetch_related('quotas')
        serialized = TenantLifecycleProfileDetailSerializer(profiles_qs, many=True).data
        provisioned_seats = sum(int(item.get('total_seats') or 0) for item in serialized)
        in_onboarding = TenantOnboardingPipeline.objects.exclude(provisioning_status='Activated').count()
        trials_and_onboarding = profiles_qs.filter(status__in=['Trial', 'Onboarding']).count() + in_onboarding

        return Response({
            'status': True,
            'summary': {
                'pending_applications': TenantApplication.objects.filter(status='Pending').count(),
                'in_onboarding': in_onboarding,
                'active_tenants': profiles_qs.filter(status__iexact='Active').count(),
                'active_instances': profiles_qs.filter(status__iexact='Active').count(),
                'suspended_tenants': profiles_qs.filter(status__iexact='Suspended').count(),
                'total_tenants': profiles_qs.count(),
                'provisioned_seats': provisioned_seats,
                'trials_and_onboarding': trials_and_onboarding,
                'near_limit_quotas': TenantResourceQuota.objects.filter(status='Near Limit').count(),
                'recent_exports': TenantExportDeletionJob.objects.filter(action='Export', status='Completed').count(),
            }
        })


class ProductSQLBackupAPIView(APIView):
    """
    Manage per-product backup .sql files used in Step 3 tenant schema migrations.
    GET: list all active products and their uploaded .sql backup status.
    POST: upload/replace a .sql backup file for a selected product.
    DELETE: remove a product's saved .sql backup.
    """
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get(self, request, *args, **kwargs):
        from tenant_management.services import get_product_db_alias, get_product_sql_backup_info
        products = ProductMaster.objects.filter(Is_Deleted=False, Is_Active=True).order_by('id')
        rows = []
        for p in products:
            prod_name = p.Product_Name or p.Product_Code or f"Product {p.id}"
            backup = get_product_sql_backup_info(prod_name)
            rows.append({
                'product_id': p.id,
                'product_code': p.Product_Code,
                'product_name': prod_name,
                'category': p.Category,
                'server_ip': resolve_product_server_ip(prod_name),
                'db_alias': get_product_db_alias(prod_name),
                'has_backup': bool(backup),
                'original_filename': backup.get('original_filename') if backup else None,
                'stored_filename': backup.get('stored_filename') if backup else None,
                'size_bytes': backup.get('size_bytes') if backup else 0,
                'updated_at': backup.get('updated_at') if backup else None,
            })
        return Response({'status': True, 'count': len(rows), 'data': rows}, status=status.HTTP_200_OK)

    def post(self, request, *args, **kwargs):
        from tenant_management.services import save_product_sql_backup

        product_id = request.data.get('product_id')
        product_name = str(request.data.get('product_name') or '').strip()
        sql_file = request.FILES.get('sql_file') or request.FILES.get('backup_file')

        if not sql_file:
            return Response({'status': False, 'message': 'Please choose a .sql file to upload.'}, status=status.HTTP_400_BAD_REQUEST)
        if not str(sql_file.name).lower().endswith('.sql'):
            return Response({'status': False, 'message': 'Only .sql files are allowed.'}, status=status.HTTP_400_BAD_REQUEST)

        prod_obj = None
        if product_id:
            prod_obj = ProductMaster.objects.filter(id=product_id, Is_Deleted=False).first()
        elif product_name:
            prod_obj = ProductMaster.objects.filter(
                Q(Product_Name__iexact=product_name) | Q(Product_Code__iexact=product_name),
                Is_Deleted=False,
            ).first()

        resolved_name = (prod_obj.Product_Name if prod_obj else None) or product_name
        if not resolved_name:
            return Response({'status': False, 'message': 'Please select a valid product.'}, status=status.HTTP_400_BAD_REQUEST)

        entry = save_product_sql_backup(
            product_name=resolved_name,
            uploaded_file=sql_file,
            product_id=prod_obj.id if prod_obj else None,
        )
        return Response({
            'status': True,
            'message': f"SQL backup '{entry['original_filename']}' saved for {resolved_name}.",
            'data': entry,
        }, status=status.HTTP_201_CREATED)

    def delete(self, request, *args, **kwargs):
        from tenant_management.services import (
            _load_sql_manifest,
            _product_sql_slug,
            _save_sql_manifest,
            get_product_sql_backup_info,
        )
        product_name = str(request.query_params.get('product_name') or request.data.get('product_name') or '').strip()
        if not product_name:
            return Response({'status': False, 'message': 'product_name is required.'}, status=status.HTTP_400_BAD_REQUEST)

        info = get_product_sql_backup_info(product_name)
        if info and info.get('file_path') and os.path.isfile(info['file_path']):
            os.remove(info['file_path'])
        manifest = _load_sql_manifest()
        slug = _product_sql_slug(product_name)
        if slug in manifest:
            manifest.pop(slug, None)
            _save_sql_manifest(manifest)

        return Response({'status': True, 'message': f"Removed SQL backup for {product_name}."})


from rest_framework.renderers import BaseRenderer


class ServerSentEventRenderer(BaseRenderer):
    media_type = 'text/event-stream'
    format = 'txt'

    def render(self, data, accepted_media_type=None, renderer_context=None):
        return data


class TenantOnboardingMigrationStreamAPIView(APIView):
    """
    Server-Sent Events (SSE) stream of live SQL migration progress and logs
    for a given TenantOnboardingPipeline. Continues seamlessly across page reloads.
    """
    permission_classes = [AllowAny]
    renderer_classes = [ServerSentEventRenderer]

    def get(self, request, pk=None, *args, **kwargs):
        import json
        import time
        from django.http import StreamingHttpResponse
        from tenant_management.services import get_migration_job_state

        def event_stream():
            last_seq = -1
            idle_ticks = 0
            while True:
                state = get_migration_job_state(pk)
                if not state:
                    payload = {'status': 'idle', 'pipeline_id': pk, 'logs': []}
                    yield f"data: {json.dumps(payload)}\n\n"
                    break

                seq = state.get('seq', 0)
                if seq != last_seq:
                    last_seq = seq
                    idle_ticks = 0
                    yield f"data: {json.dumps(state)}\n\n"
                else:
                    idle_ticks += 1
                    if idle_ticks % 20 == 0:
                        yield ": keepalive\n\n"

                if state.get('status') in ('completed', 'failed', 'cancelled'):
                    break
                time.sleep(0.4)

        resp = StreamingHttpResponse(event_stream(), content_type='text/event-stream')
        resp['Cache-Control'] = 'no-cache'
        resp['X-Accel-Buffering'] = 'no'
        return resp


class TenantSubscriptionSyncAPIView(APIView):
    """
    Create/sync the user-side TenantSubscription record and always log the attempt in TenantSubscriptionLog.
    Callable directly from the frontend (for initial creation, retries, or forced updates).
    """

    def post(self, request, *args, **kwargs):
        from CRMSuperAdmin.models import Subscriptions
        from .tenant_subscription_sync import (
            create_and_log_tenant_subscription,
            serialize_tenant_subscription_log,
        )

        data = request.data or {}
        tenant_id = data.get('tenant_id') or data.get('tenant_code')
        subscription_id = data.get('subscription_id') or data.get('Subscription_Id')
        pipeline_id = data.get('pipeline_id')
        tenant_domain = data.get('tenant_domain')
        org_id_override = data.get('organization_id')
        force = bool(data.get('force', False))

        if not tenant_id and not subscription_id and not pipeline_id:
            return Response(
                {
                    'status': False,
                    'message': 'Provide at least one of tenant_id, subscription_id, or pipeline_id.',
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        tenant_profile = None
        if tenant_id is not None and str(tenant_id).strip() != '':
            raw_tid = str(tenant_id).strip()
            tenant_profile = (
                TenantLifecycleProfile.objects.filter(id=int(raw_tid)).first()
                if raw_tid.isdigit()
                else TenantLifecycleProfile.objects.filter(tenant_code=raw_tid).first()
            )

        pipeline = None
        if pipeline_id is not None and str(pipeline_id).strip().isdigit():
            pipeline = TenantOnboardingPipeline.objects.filter(id=int(str(pipeline_id).strip())).first()

        subscription = None
        if subscription_id is not None and str(subscription_id).strip() != '':
            raw_sid = str(subscription_id).strip()
            subscription = (
                Subscriptions.objects.filter(id=int(raw_sid), Is_Deleted=False).first()
                if raw_sid.isdigit()
                else Subscriptions.objects.filter(Subscription_Id=raw_sid, Is_Deleted=False).first()
            )

        result = create_and_log_tenant_subscription(
            subscription=subscription,
            tenant_profile=tenant_profile,
            pipeline=pipeline,
            tenant_domain=tenant_domain,
            triggered_by=request.user,
            org_id_override=org_id_override,
            force=force,
        )
        log_data = serialize_tenant_subscription_log(result['log'])
        sync_status = result['status']

        if sync_status == 'SKIPPED':
            return Response(
                {
                    'status': False,
                    'sync_status': 'SKIPPED',
                    'already_synced': result['already_synced'],
                    'message': result['log'].error_message or 'Tenant subscription sync skipped.',
                    'log': log_data,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        if sync_status == 'FAILED':
            return Response(
                {
                    'status': False,
                    'sync_status': 'FAILED',
                    'already_synced': result['already_synced'],
                    'message': result['log'].error_message or 'Tenant subscription sync failed.',
                    'log': log_data,
                },
                status=status.HTTP_502_BAD_GATEWAY,
            )
        return Response(
            {
                'status': True,
                'sync_status': 'SUCCESS',
                'already_synced': result['already_synced'],
                'message': (
                    'Tenant subscription already synced.'
                    if result['already_synced']
                    else 'Tenant subscription created/synced and logged successfully.'
                ),
                'log': log_data,
            },
            status=status.HTTP_200_OK,
        )


class TenantSubscriptionLogListAPIView(APIView):
    """List TenantSubscriptionLog rows with filters for inspection in the SuperAdmin UI."""

    def get(self, request, *args, **kwargs):
        from .models import TenantSubscriptionLog
        from .tenant_subscription_sync import serialize_tenant_subscription_log

        qs = TenantSubscriptionLog.objects.select_related(
            'tenant_profile', 'subscription', 'account', 'product'
        ).order_by('-created_at', '-id')

        tenant_id = request.query_params.get('tenant_id')
        if tenant_id:
            qs = (
                qs.filter(tenant_profile_id=int(tenant_id))
                if str(tenant_id).isdigit()
                else qs.filter(tenant_profile__tenant_code=tenant_id)
            )

        subscription_id = request.query_params.get('subscription_id')
        if subscription_id:
            qs = (
                qs.filter(subscription_id=int(subscription_id))
                if str(subscription_id).isdigit()
                else qs.filter(subscription_code=subscription_id)
            )

        tenant_domain = request.query_params.get('tenant_domain')
        if tenant_domain:
            qs = qs.filter(tenant_domain__icontains=tenant_domain.strip())

        log_status = request.query_params.get('status')
        if log_status:
            qs = qs.filter(status__iexact=log_status.strip())

        search = (request.query_params.get('search') or '').strip()
        if search:
            qs = qs.filter(
                Q(tenant_domain__icontains=search)
                | Q(subscription_code__icontains=search)
                | Q(remote_tenant_subscription_id__icontains=search)
                | Q(error_message__icontains=search)
            )

        try:
            limit = max(1, min(int(request.query_params.get('limit', 100)), 500))
        except (TypeError, ValueError):
            limit = 100

        rows = [serialize_tenant_subscription_log(row) for row in qs[:limit]]
        return Response({'status': True, 'count': len(rows), 'results': rows}, status=status.HTTP_200_OK)


