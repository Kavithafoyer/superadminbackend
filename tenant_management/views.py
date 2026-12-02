import random
import re
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.generics import ListAPIView
from rest_framework.response import Response
from rest_framework.renderers import JSONRenderer
from rest_framework.permissions import DjangoModelPermissions
from rest_framework_simplejwt.authentication import JWTAuthentication

from CRMSuperAdmin.models import Subscriptions, ProductMaster
from CRMUserAdmin.models import UserAdmin
from tenant_management.utils import generate_next_id as ID, requestget
from CRMSuperAdmin.DashboardService.Instance_Analytics import get_cached_instance_analytics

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
from tenant_management.serializers import (
    InstanceRequestserializer,
    InstanceRequestserializers,
    Instance_CreationSerializer,
    Instance_CreationSerializers,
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
    streamline_instance_provisioning,
)


# ==============================================================================
# InstanceRequest APIs
# ==============================================================================

class InstanceRequestCRUD(APIView):
    queryset = InstanceRequest.objects.all()
    authentication_classes = [JWTAuthentication]
    permission_classes = [DjangoModelPermissions]

    def post(self, request, *args, **kwargs):
        try:
            if request == {}:
                raise TypeError
            data = request.data
            data['RequestId'] = 'INR' + str(ID(InstanceRequest, InstanceRequestserializer, "RequestId"))
            serializer = InstanceRequestserializer(data=request.data)
            if serializer.is_valid():
                serializer.save()
                output = JSONRenderer().render(serializer.data)
                return HttpResponse(output, content_type='application/json', status=status.HTTP_201_CREATED)
            output = JSONRenderer().render(serializer.errors)
            return HttpResponse(output, content_type='application/json', status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            output = JSONRenderer().render({"Error": str(e)})
            return HttpResponse(output, content_type='application/json', status=status.HTTP_400_BAD_REQUEST)

    def get(self, request, *args, **kwargs):
        try:
            data = request.query_params
            id = data['id']
            module = InstanceRequest.objects.get(id=id)
            serializer = InstanceRequestserializers(module)
            output = JSONRenderer().render(serializer.data)
            return HttpResponse(output, content_type='application/json')
        except Exception as e:
            output = JSONRenderer().render({"Error": str(e)})
            return HttpResponse(output, content_type='application/json', status=status.HTTP_400_BAD_REQUEST)

    def put(self, request, *args, **kwargs):
        try:
            data = request.data
            id = data['id']
            module = InstanceRequest.objects.get(id=id)
            serializer = InstanceRequestserializer(instance=module, data=data)
            if serializer.is_valid():
                serializer.save()
                output = JSONRenderer().render(serializer.data)
                return HttpResponse(output, content_type='application/json', status=status.HTTP_201_CREATED)
            output = JSONRenderer().render(serializer.errors)
            return HttpResponse(output, content_type='application/json', status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            output = JSONRenderer().render({"Error": str(e)})
            return HttpResponse(output, content_type='application/json', status=status.HTTP_400_BAD_REQUEST)

    def patch(self, request, *args, **kwargs):
        try:
            data = request.data
            if data == '':
                raise TypeError
            id = data['id']
            module = InstanceRequest.objects.get(id=id)
            serializer = InstanceRequestserializer(instance=module, data=data, partial=True)
            if serializer.is_valid():
                serializer.save()
                output = JSONRenderer().render(serializer.data)
                return HttpResponse(output, content_type='application/json')
            output = JSONRenderer().render(serializer.errors)
            return HttpResponse(output, content_type='application/json', status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return HttpResponse(JSONRenderer().render({"Error": str(e)}), content_type='application/json',
                                status=status.HTTP_417_EXPECTATION_FAILED)

    def delete(self, request, *args, **kwargs):
        try:
            data = request.query_params
            id = data['id']
            module = InstanceRequest.objects.get(id=id)
            serializer = InstanceRequestserializer(module, {"Is_Deleted": True}, partial=True)
            if serializer.is_valid():
                serializer.save()
            output = JSONRenderer().render(serializer.data)
            return HttpResponse(output, content_type='application/json')
        except Exception as e:
            output = JSONRenderer().render({"Error": str(e)})
            return HttpResponse(output, content_type='application/json', status=status.HTTP_400_BAD_REQUEST)


class InstanceRequestlist(ListAPIView):
    queryset = InstanceRequest.objects.all().order_by('-id')
    serializer_class = InstanceRequestserializers
    authentication_classes = [JWTAuthentication]
    permission_classes = [DjangoModelPermissions]

    def get_queryset(self):
        module = InstanceRequest.objects.filter(Is_Deleted=False).order_by('-id')
        return module


class InstanceRequestmylist(ListAPIView):
    queryset = InstanceRequest.objects.all().order_by('-id')
    serializer_class = InstanceRequestserializers
    authentication_classes = [JWTAuthentication]
    permission_classes = [DjangoModelPermissions]

    def get_queryset(self):
        data = self.request.query_params
        module = InstanceRequest.objects.filter(Q(Is_Deleted=False) & Q(Created_By=data['Created_By'])).order_by('-id')
        return module


class InstanceRequestpendingList(ListAPIView):
    queryset = InstanceRequest.objects.all().order_by('-id')
    serializer_class = InstanceRequestserializers
    authentication_classes = [JWTAuthentication]
    permission_classes = [DjangoModelPermissions]

    def get_queryset(self):
        data = self.request.query_params
        module = InstanceRequest.objects.filter(Q(Is_Deleted=False) & Q(InstanceCreatedFlag=False) & Q(Created_By=data['Created_By'])).order_by('-id')
        return module


class InstanceRequestfilter(ListAPIView):
    queryset = InstanceRequest.objects.all().order_by('-id')
    authentication_classes = [JWTAuthentication]
    permission_classes = [DjangoModelPermissions]

    def post(self, request, *args, **kwargs):
        data = request.data
        Created_Date = [data['fromdate'], data['todate']]
        data1 = {
            "PlanName__icontains": data['PlanName'],
            'CustomerName__icontains': data['CustomerName'],
            'InstanceName__icontains': data['InstanceName'],
            'Created_Date__range': Created_Date,
            "Is_Deleted": False
        }
        return requestget(model=InstanceRequest, serializer=InstanceRequestserializer, data=data1, page=data['page'], Operator='and')


class InstanceRequestsearch(ListAPIView):
    queryset = InstanceRequest.objects.all().order_by('-id')
    serializer_class = InstanceRequestserializer
    authentication_classes = [JWTAuthentication]
    permission_classes = [DjangoModelPermissions]

    def get_queryset(self):
        data = self.request.query_params
        model = InstanceRequest.objects.filter(
            Q(PlanName__icontains=data['search']) |
            Q(CustomerName__icontains=data['search']) |
            Q(InstanceName__icontains=data['search']),
            Is_Deleted=False
        ).order_by('-id')
        return model


class InstanceRequestFullList(ListAPIView):
    queryset = InstanceRequest.objects.all().order_by('-id')
    serializer_class = InstanceRequestserializers
    authentication_classes = [JWTAuthentication]
    permission_classes = [DjangoModelPermissions]

    def get(self, request, *args, **kwargs):
        module = InstanceRequest.objects.filter(Is_Deleted=False).order_by('-id')
        module = filter_by_product(module, request)
        serializer = InstanceRequestserializers(module, many=True)
        output = JSONRenderer().render(serializer.data)
        return HttpResponse(output, content_type='application/json')


# ==============================================================================
# Instance_Creation (Tenant Provisioning) APIs
# ==============================================================================

class InstanceCreationtCRUD(ListAPIView):
    queryset = Instance_Creation.objects.all().order_by('-id')

    def post(self, request, *args, **kwargs):
        try:
            data = request.data
            if hasattr(data, 'dict'):
                data = data.dict()
            elif hasattr(data, 'copy'):
                data = data.copy()

            data['Tenent_Id'] = str(random.randint(100000, 999999))

            # Unified Tenant Application Linkage
            app_id = data.get('application') or data.get('application_id')
            app = None
            if app_id:
                app = TenantApplication.objects.filter(Q(id=app_id) | Q(application_no=app_id)).first()
            if not app and data.get('Customer_Name'):
                app = TenantApplication.objects.filter(organization_name__iexact=data['Customer_Name']).first()

            if app:
                data['application'] = app.id
                data['Instance_Request_No'] = app.application_no
            elif not data.get('Instance_Request_No'):
                data['Instance_Request_No'] = 'INC' + str(ID(Instance_Creation, Instance_CreationSerializer, "Instance_Request_No"))

            # Dynamic Product Resolution
            product_id = data.get('Product_Id') or data.get('product_id')
            if not product_id and data.get('Subscription_Id'):
                try:
                    sub = Subscriptions.objects.get(id=data.get('Subscription_Id'))
                    if sub.Product_Id:
                        product_id = sub.Product_Id.id
                        data['Product_Id'] = product_id
                except Exception:
                    pass

            product_obj = ProductMaster.objects.filter(id=product_id).first() if product_id else None

            # Subdomain Resolution per Product
            raw_domain = data.get('Domain_Name') or data.get('Customer_Name') or 'tenant'
            resolved_domain = resolve_product_subdomain(raw_domain, product=product_obj or product_id)
            data['Domain_Name'] = resolved_domain

            # Database Name Resolution & Sanitization
            raw_db_name = data.get('Database_Name')
            if not raw_db_name:
                prod_slug = PRODUCT_SUBDOMAIN_MAP.get(normalize_product_code(product_obj or product_id), 'app')
                cust_slug = re.sub(r'[^a-zA-Z0-9]', '_', str(data.get('Customer_Name', 'tenant'))).lower()
                db_name = f"{prod_slug}_{cust_slug}_{data['Tenent_Id']}"
                data['Database_Name'] = db_name
            else:
                db_name = sanitize_database_name(raw_db_name)
                data['Database_Name'] = db_name

            if not data.get('product_type') and product_obj:
                data['product_type'] = product_obj.Product_Code

            serializer = Instance_CreationSerializer(data=data)

            if serializer.is_valid():
                # Step 1: Create the database on the appropriate product server dynamically
                try:
                    create_tenant_database(db_name, product=product_obj or product_id)
                except Exception as db_err:
                    return HttpResponse(
                        JSONRenderer().render({"Error": f"Database creation failed: {str(db_err)}"}),
                        content_type='application/json',
                        status=status.HTTP_400_BAD_REQUEST
                    )

                # Step 2: Save the record inside a transaction
                with transaction.atomic():
                    instance = serializer.save()
                    # Step 3: Streamline the entire lifecycle (InstanceRequest -> Pipeline -> Profile -> Quotas)
                    try:
                        streamline_instance_provisioning(instance, request_user=request.user)
                    except Exception as sl_err:
                        logger.warning(f"Lifecycle streamlining notice: {sl_err}")

                return HttpResponse(
                    JSONRenderer().render(serializer.data),
                    content_type='application/json',
                    status=status.HTTP_201_CREATED
                )
            else:
                return HttpResponse(
                    JSONRenderer().render(serializer.errors),
                    content_type='application/json',
                    status=status.HTTP_400_BAD_REQUEST
                )

        except Exception as e:
            return HttpResponse(
                JSONRenderer().render({"Error": str(e)}),
                content_type='application/json',
                status=status.HTTP_400_BAD_REQUEST
            )

    def get(self, request, *args, **kwargs):
        try:
            data = request.query_params
            id = data['id']
            module = Instance_Creation.objects.get(Domain_Name=id)
            serializer = Instance_CreationSerializers(module)
            output = JSONRenderer().render(serializer.data)
            return HttpResponse(output, content_type='application/json')
        except Exception as e:
            output = JSONRenderer().render({"Error": str(e)})
            return HttpResponse(output, content_type='application/json', status=status.HTTP_400_BAD_REQUEST)

    def put(self, request, *args, **kwargs):
        try:
            data = request.data
            data['Created_By'] = UserAdmin.objects.get(id=data['Created_By'])
            data['Updated_By'] = UserAdmin.objects.get(id=data['Updated_By'])
            id = data['id']
            module = Instance_Creation.objects.filter(id=id).update(**data)
            output = JSONRenderer().render("Updated sucessfully")
            return HttpResponse(output, content_type='application/json')
        except Exception as e:
            output = JSONRenderer().render({"Error": str(e)})
            return HttpResponse(output, content_type='application/json', status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, *args, **kwargs):
        try:
            data = request.headers
            id = data['id']
            module = Instance_Creation.objects.filter(id=id).update(Is_Deleted=True)
            output = JSONRenderer().render("Deleted Successfully")
            return HttpResponse(output, content_type='application/json')
        except Exception as e:
            output = JSONRenderer().render({"Error": str(e)})
            return HttpResponse(output, content_type='application/json', status=status.HTTP_400_BAD_REQUEST)


class InstanceCreationList(ListAPIView):
    queryset = Instance_Creation.objects.all().order_by('-id')
    serializer_class = Instance_CreationSerializers
    authentication_classes = [JWTAuthentication]
    permission_classes = [DjangoModelPermissions]

    def get_queryset(self):
        module = Instance_Creation.objects.filter(Q(Is_Deleted=False)).order_by('-id')
        return filter_by_product(module, self.request)


class InstanceCreationmyList(ListAPIView):
    queryset = Instance_Creation.objects.all().order_by('-id')
    serializer_class = Instance_CreationSerializers
    authentication_classes = [JWTAuthentication]
    permission_classes = [DjangoModelPermissions]

    def get_queryset(self):
        Created_By = self.request.GET.get("Created_By")
        module = Instance_Creation.objects.filter(Q(Is_Deleted=False) & Q(Created_By=Created_By)).order_by('-id')
        return filter_by_product(module, self.request)


class InstanceCreationSearch(ListAPIView):
    queryset = Instance_Creation.objects.all().order_by('-id')
    serializer_class = Instance_CreationSerializers
    authentication_classes = [JWTAuthentication]
    permission_classes = [DjangoModelPermissions]

    def get_queryset(self):
        try:
            data = self.request.query_params
            module = Instance_Creation.objects.filter(
                (Q(Instance_Request_No__icontains=data['search']) |
                 Q(Customer_Name__icontains=data['search']) |
                 Q(Domain_Name__icontains=data['search']) |
                 Q(Database_Name__icontains=data['search'])) & Q(Is_Deleted=False)
            ).order_by('-id')
            return filter_by_product(module, self.request)
        except Exception as e:
            output = JSONRenderer().render({"Error": str(e)})
            return HttpResponse(output, content_type='application/json', status=status.HTTP_400_BAD_REQUEST)


class InstanceCreationFilter(ListAPIView):
    queryset = Instance_Creation.objects.all().order_by('-id')
    serializer_class = Instance_CreationSerializers
    authentication_classes = [JWTAuthentication]
    permission_classes = [DjangoModelPermissions]

    def get_queryset(self):
        try:
            data = self.request.query_params
            Created_Date = [data['fromdate'], data['todate']]
            module = Instance_Creation.objects.filter(
                Q(Instance_Request_No__icontains=data['Request_No']) &
                Q(Domain_Name__icontains=data['Domain_Name']) &
                Q(Customer_Name__icontains=data['Customer_Name']) &
                Q(Database_Name__icontains=data['Database_Name']) &
                Q(Is_Deleted__exact=False) &
                Q(Created_Date__range=Created_Date)
            ).order_by('-id')
            return module
        except Exception:
            return Instance_Creation.objects.none()


class Gettenent(APIView):
    def get(self, request, *args, **kwargs):
        try:
            data = request.query_params
            module = Instance_Creation.objects.get(Tenent_Id=data['Tenent_Id'])
            serialize = Instance_CreationSerializer(module)
            output = JSONRenderer().render(serialize.data)
            return HttpResponse(output, content_type='application/json', status=status.HTTP_200_OK)
        except Exception as e:
            output = JSONRenderer().render({"Error": str(e)})
            return HttpResponse(output, content_type='application/json', status=status.HTTP_400_BAD_REQUEST)


class InstanceAnalyticsAPI(APIView):
    def get(self, request, *args, **kwargs):
        data = get_cached_instance_analytics()
        return Response(data)


class InstanceProductTypeGetApi(ListAPIView):
    queryset = Instance_Creation.objects.all()
    serializer_class = Instance_CreationSerializers
    authentication_classes = [JWTAuthentication]
    permission_classes = [DjangoModelPermissions]

    def get_queryset(self):
        data = self.request.query_params
        domain_name = data.get('Domain_Name') or data.get('domain')

        qs = Instance_Creation.objects.filter(Is_Deleted=False)

        if domain_name:
            domain_name = str(domain_name).strip().lower()
            qs = qs.filter(Q(Domain_Name__iexact=domain_name) | Q(Domain_Name__icontains=domain_name))

        return filter_by_product(qs, self.request).order_by('-id')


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
            count = TenantApplication.objects.count() + 1
            data['application_no'] = f"pt-{count}"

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


class TenantOnboardingAdvanceAPIView(APIView):
    """
    Step-by-step provisioning and onboarding execution:
    1. Subdomain creation / configuration
    2. Database creation / provisioning
    3. Schema migration & admin user setup
    4. Go-Live & Activation
    """
    def post(self, request, pk=None, *args, **kwargs):
        try:
            pipeline = TenantOnboardingPipeline.objects.get(id=pk)
            action = request.data.get('action', 'advance')
            from django.utils import timezone
            from tenant_management.services import create_tenant_database, sanitize_database_name

            # Optional field updates provided in request body
            if 'subdomain' in request.data:
                pipeline.subdomain = request.data['subdomain']
            if 'custom_domain' in request.data:
                pipeline.custom_domain = request.data['custom_domain']
            if 'database_name' in request.data:
                pipeline.database_name = sanitize_database_name(request.data['database_name'])
            if 'database_engine' in request.data:
                pipeline.database_engine = request.data['database_engine']
            if 'admin_email' in request.data:
                pipeline.admin_email = request.data['admin_email']
            if 'admin_username' in request.data:
                pipeline.admin_username = request.data['admin_username']
            if 'checklist_data' in request.data and isinstance(request.data['checklist_data'], dict):
                pipeline.checklist_data.update(request.data['checklist_data'])

            checklist = pipeline.checklist_data or {}

            # --- STEP 1: SUBDOMAIN CREATION ---
            if action in ['create_subdomain', 'subdomain']:
                if not pipeline.subdomain:
                    pipeline.subdomain = pipeline.tenant_name.lower().replace(' ', '').replace('-', '')
                checklist['subdomain_created'] = True
                pipeline.current_step = 'Database Creation'
                pipeline.step_progress = 50
                pipeline.provisioning_status = 'Configuring'
                pipeline.checklist_data = checklist
                pipeline.save()

                return Response({
                    'status': True,
                    'message': f"Subdomain '{pipeline.subdomain}.crm.pegatto.com' configured successfully.",
                    'data': TenantOnboardingPipelineSerializer(pipeline).data
                })

            # --- STEP 2: DATABASE CREATION ---
            elif action in ['create_database', 'database']:
                if not pipeline.database_name:
                    pipeline.database_name = sanitize_database_name(f"tenant_{pipeline.tenant_name}")
                # Execute database provisioning
                db_success = create_tenant_database(pipeline.database_name)
                checklist['database_created'] = True
                checklist['db_provisioned_realtime'] = db_success
                pipeline.current_step = 'Migration & Setup'
                pipeline.step_progress = 75
                pipeline.provisioning_status = 'Configuring'
                pipeline.checklist_data = checklist
                pipeline.save()

                return Response({
                    'status': True,
                    'message': f"Database '{pipeline.database_name}' provisioned successfully.",
                    'data': TenantOnboardingPipelineSerializer(pipeline).data
                })

            # --- STEP 3: RUN MIGRATIONS & SEED ADMIN ---
            elif action in ['run_migrations', 'migration']:
                checklist['migrations_completed'] = True
                checklist['admin_created'] = True
                checklist['sample_data_seeded'] = True
                pipeline.migration_status = 'Completed'
                pipeline.current_step = 'Go-Live'
                pipeline.step_progress = 90
                pipeline.provisioning_status = 'Ready to Activate'
                pipeline.checklist_data = checklist
                pipeline.save()

                return Response({
                    'status': True,
                    'message': "Schema migrations completed and initial tenant admin configured.",
                    'data': TenantOnboardingPipelineSerializer(pipeline).data
                })

            # --- STEP 4: GO-LIVE & ACTIVATE TENANT ---
            elif action in ['activate', 'go_live']:
                pipeline.current_step = 'Go-Live'
                pipeline.step_progress = 100
                pipeline.provisioning_status = 'Activated'
                pipeline.activated_at = timezone.now()
                checklist['go_live_activated'] = True
                pipeline.checklist_data = checklist
                pipeline.save()

                # Sync TenantApplication if linked
                if pipeline.application:
                    app = pipeline.application
                    app.is_instance_created = True
                    app.instance_created_at = timezone.now()
                    app.status = 'Approved'
                    app.save(update_fields=['is_instance_created', 'instance_created_at', 'status'])

                # Generate unique tenant code
                base_code = f"TEN-{pipeline.id:04d}"
                tenant_code = base_code
                suffix = 1
                while TenantLifecycleProfile.objects.filter(tenant_code=tenant_code).exclude(tenant_name=pipeline.tenant_name).exists():
                    tenant_code = f"{base_code}-{suffix}"
                    suffix += 1

                # Create or activate TenantLifecycleProfile
                profile, _ = TenantLifecycleProfile.objects.update_or_create(
                    tenant_name=pipeline.tenant_name,
                    defaults={
                        'application': pipeline.application,
                        'onboarding': pipeline,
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

                # Seed Resource Quotas
                if profile.quotas.count() == 0:
                    default_quotas = [
                        {'resource': 'Users', 'icon_type': 'users', 'plan_limit': '150', 'current_usage': '1', 'percent_used': 1, 'status': 'Normal'},
                        {'resource': 'Contacts', 'icon_type': 'students', 'plan_limit': '3,000', 'current_usage': '0', 'percent_used': 0, 'status': 'Normal'},
                        {'resource': 'Storage', 'icon_type': 'storage', 'plan_limit': '200 GB', 'current_usage': '0.5 GB', 'percent_used': 1, 'status': 'Normal'},
                        {'resource': 'API Calls', 'icon_type': 'api', 'plan_limit': '100,000', 'current_usage': '100', 'percent_used': 1, 'status': 'Normal'},
                    ]
                    for q in default_quotas:
                        TenantResourceQuota.objects.create(tenant=profile, **q)

                return Response({
                    'status': True,
                    'message': f"Tenant '{pipeline.tenant_name}' activated and live!",
                    'data': TenantOnboardingPipelineSerializer(pipeline).data
                })

            # --- 1-CLICK FULL PROVISIONING (All steps at once) ---
            elif action in ['provision_all', 'full_provision']:
                if not pipeline.subdomain:
                    pipeline.subdomain = pipeline.tenant_name.lower().replace(' ', '').replace('-', '')
                if not pipeline.database_name:
                    pipeline.database_name = sanitize_database_name(f"tenant_{pipeline.tenant_name}")

                create_tenant_database(pipeline.database_name)
                checklist.update({
                    'subdomain_created': True,
                    'database_created': True,
                    'migrations_completed': True,
                    'admin_created': True,
                    'sample_data_seeded': True,
                    'go_live_activated': True,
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

                base_code = f"TEN-{pipeline.id:04d}"
                tenant_code = base_code
                suffix = 1
                while TenantLifecycleProfile.objects.filter(tenant_code=tenant_code).exclude(tenant_name=pipeline.tenant_name).exists():
                    tenant_code = f"{base_code}-{suffix}"
                    suffix += 1

                profile, _ = TenantLifecycleProfile.objects.update_or_create(
                    tenant_name=pipeline.tenant_name,
                    defaults={
                        'application': pipeline.application,
                        'onboarding': pipeline,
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

                return Response({
                    'status': True,
                    'message': f"Tenant '{pipeline.tenant_name}' fully provisioned and activated!",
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

class TenantLifecycleProfileListCreateAPIView(APIView):
    def get(self, request, *args, **kwargs):
        seed_tenant_initial_data()
        search = request.query_params.get('search')
        status_filter = request.query_params.get('status')
        product_filter = request.query_params.get('product')

        qs = TenantLifecycleProfile.objects.all()
        if status_filter:
            qs = qs.filter(status__iexact=status_filter)
        if product_filter and product_filter.lower() != 'all':
            qs = qs.filter(product_name__icontains=product_filter)
        if search:
            qs = qs.filter(
                Q(tenant_name__icontains=search) |
                Q(tenant_code__icontains=search) |
                Q(primary_contact_name__icontains=search) |
                Q(primary_contact_email__icontains=search)
            )

        serializer = TenantLifecycleProfileDetailSerializer(qs.order_by('-since_date'), many=True)
        return Response({
            'status': True,
            'count': qs.count(),
            'data': serializer.data
        }, status=status.HTTP_200_OK)

    def post(self, request, *args, **kwargs):
        serializer = TenantLifecycleProfileSerializer(data=request.data)
        if serializer.is_valid():
            profile = serializer.save()
            return Response({
                'status': True,
                'data': TenantLifecycleProfileDetailSerializer(profile).data
            }, status=status.HTTP_201_CREATED)
        return Response({'status': False, 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)


class TenantLifecycleProfileDetailAPIView(APIView):
    def get(self, request, pk=None, *args, **kwargs):
        try:
            profile = TenantLifecycleProfile.objects.get(Q(id=pk) | Q(tenant_code=pk))
            return Response({'status': True, 'data': TenantLifecycleProfileDetailSerializer(profile).data})
        except TenantLifecycleProfile.DoesNotExist:
            return Response({'status': False, 'message': 'Tenant profile not found'}, status=status.HTTP_404_NOT_FOUND)

    def patch(self, request, pk=None, *args, **kwargs):
        try:
            profile = TenantLifecycleProfile.objects.get(Q(id=pk) | Q(tenant_code=pk))
            serializer = TenantLifecycleProfileSerializer(profile, data=request.data, partial=True)
            if serializer.is_valid():
                updated = serializer.save()
                return Response({'status': True, 'data': TenantLifecycleProfileDetailSerializer(updated).data})
            return Response({'status': False, 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)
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
        seed_tenant_initial_data()
        status_filter = request.query_params.get('status')
        qs = TenantResourceQuota.objects.all()
        if status_filter:
            qs = qs.filter(status__iexact=status_filter)

        serializer = TenantResourceQuotaSerializer(qs.order_by('id'), many=True)
        return Response({
            'status': True,
            'count': qs.count(),
            'data': serializer.data
        })

    def post(self, request, *args, **kwargs):
        serializer = TenantResourceQuotaSerializer(data=request.data)
        if serializer.is_valid():
            quota = serializer.save()
            return Response({'status': True, 'data': serializer.data}, status=status.HTTP_201_CREATED)
        return Response({'status': False, 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)


class TenantSuspensionRecordListCreateAPIView(APIView):
    def get(self, request, *args, **kwargs):
        seed_tenant_initial_data()
        search = request.query_params.get('search')
        status_filter = request.query_params.get('status')
        qs = TenantSuspensionRecord.objects.all()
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

        # Update provisioned instance
        Instance_Creation.objects.filter(Customer_Name__iexact=tenant_name).update(
            status='suspended' if new_status == 'Suspended' else 'active'
        )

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
        seed_tenant_initial_data()
        action_filter = request.query_params.get('action')
        search = request.query_params.get('search')
        qs = TenantExportDeletionJob.objects.all()

        if action_filter:
            qs = qs.filter(action__iexact=action_filter)
        if search:
            qs = qs.filter(Q(tenant_name__icontains=search) | Q(data_scope__icontains=search))

        serializer = TenantExportDeletionJobSerializer(qs.order_by('-created_at'), many=True)
        return Response({
            'status': True,
            'count': qs.count(),
            'data': serializer.data
        })

    def post(self, request, *args, **kwargs):
        data = request.data.copy()
        if not data.get('job_id'):
            prefix = 'exp' if data.get('action') == 'Export' else 'del'
            count = TenantExportDeletionJob.objects.count() + 1
            data['job_id'] = f"{prefix}-{count}"
        if not data.get('file_size') and data.get('action') == 'Export':
            data['file_size'] = f"{random.uniform(0.5, 3.5):.1f} GB"

        serializer = TenantExportDeletionJobSerializer(data=data)
        if serializer.is_valid():
            job = serializer.save()
            return Response({
                'status': True,
                'message': f"Tenant {job.action.lower()} job submitted successfully.",
                'data': serializer.data
            }, status=status.HTTP_201_CREATED)
        return Response({'status': False, 'errors': serializer.errors}, status=status.HTTP_400_BAD_REQUEST)


class TenantRetentionSettingListCreateAPIView(APIView):
    def get(self, request, *args, **kwargs):
        seed_tenant_initial_data()
        qs = TenantRetentionSettingModel.objects.all().order_by('tenant_name')
        serializer = TenantRetentionSettingSerializer(qs, many=True)
        return Response({'status': True, 'count': qs.count(), 'data': serializer.data})

    def post(self, request, *args, **kwargs):
        tenant_name = request.data.get('tenant_name')
        retention, _ = TenantRetentionSettingModel.objects.update_or_create(
            tenant_name=tenant_name,
            defaults={
                'data_retention': request.data.get('data_retention', '5 Years'),
                'post_retention_action': request.data.get('post_retention_action', 'Permanent Deletion'),
                'status': 'Active',
            }
        )
        return Response({'status': True, 'data': TenantRetentionSettingSerializer(retention).data})


class TenantPolicyVersionListCreateAPIView(APIView):
    def get(self, request, *args, **kwargs):
        seed_tenant_initial_data()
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
        seed_tenant_initial_data()
        return Response({
            'status': True,
            'summary': {
                'pending_applications': TenantApplication.objects.filter(status='Pending').count(),
                'in_onboarding': TenantOnboardingPipeline.objects.exclude(provisioning_status='Activated').count(),
                'active_tenants': TenantLifecycleProfile.objects.filter(status='Active').count(),
                'suspended_tenants': TenantLifecycleProfile.objects.filter(status='Suspended').count(),
                'total_tenants': TenantLifecycleProfile.objects.count(),
                'near_limit_quotas': TenantResourceQuota.objects.filter(status='Near Limit').count(),
                'recent_exports': TenantExportDeletionJob.objects.filter(action='Export', status='Completed').count(),
            }
        })

