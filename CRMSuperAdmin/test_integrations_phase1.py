from django.test import SimpleTestCase
from django.urls import resolve

from CRMSuperAdmin.models import (
    IntegrationCategory,
    IntegrationCredential,
    IntegrationLog,
    IntegrationProvider,
    mask_integration_secret,
)
from CRMSuperAdmin.serializer import (
    IntegrationCategorySerializer,
    IntegrationCategorySerializers,
    IntegrationCredentialSerializer,
    IntegrationCredentialSerializers,
    IntegrationLogSerializer,
    IntegrationLogSerializers,
    IntegrationProviderSerializer,
    IntegrationProviderSerializers,
)
from CRMSuperAdmin.views import (
    IntegrationCategoryCRUD,
    IntegrationCategoryExportAPI,
    IntegrationCategoryFilter,
    IntegrationCategoryListwithPagination,
    IntegrationCategorySearch,
    IntegrationCategorylistwithoutpaginaton,
    IntegrationCredentialCRUD,
    IntegrationCredentialFilter,
    IntegrationCredentialListwithPagination,
    IntegrationCredentialSearch,
    IntegrationCredentiallistwithoutpaginaton,
    IntegrationLogCRUD,
    IntegrationLogExportAPI,
    IntegrationLogFilter,
    IntegrationLogListwithPagination,
    IntegrationLogSearch,
    IntegrationLoglistwithoutpaginaton,
    IntegrationLogsSummaryKPIAPI,
    IntegrationProviderCRUD,
    IntegrationProviderExportAPI,
    IntegrationProviderFilter,
    IntegrationProviderListwithPagination,
    IntegrationProviderSearch,
    IntegrationProviderTestConnectionAPI,
    IntegrationProviderToggleStatusAPI,
    IntegrationProviderlistwithoutpaginaton,
)


class IntegrationPhase1UnitTests(SimpleTestCase):
    def test_all_phase1_urls_resolve_properly(self):
        routes = [
            ('/pegatto/superadmin/IntegrationCategoryCRUD/', IntegrationCategoryCRUD),
            ('/pegatto/superadmin/IntegrationCategoryListwithPagination/', IntegrationCategoryListwithPagination),
            ('/pegatto/superadmin/IntegrationCategorySearch/', IntegrationCategorySearch),
            ('/pegatto/superadmin/IntegrationCategorylistwithoutpaginaton/', IntegrationCategorylistwithoutpaginaton),
            ('/pegatto/superadmin/IntegrationCategoryFilter/', IntegrationCategoryFilter),
            ('/pegatto/superadmin/IntegrationCategoryExport/', IntegrationCategoryExportAPI),
            ('/pegatto/superadmin/IntegrationProviderCRUD/', IntegrationProviderCRUD),
            ('/pegatto/superadmin/IntegrationProviderListwithPagination/', IntegrationProviderListwithPagination),
            ('/pegatto/superadmin/IntegrationProviderSearch/', IntegrationProviderSearch),
            ('/pegatto/superadmin/IntegrationProviderlistwithoutpaginaton/', IntegrationProviderlistwithoutpaginaton),
            ('/pegatto/superadmin/IntegrationProviderFilter/', IntegrationProviderFilter),
            ('/pegatto/superadmin/IntegrationProviderExport/', IntegrationProviderExportAPI),
            ('/pegatto/superadmin/IntegrationProviderTestConnection/', IntegrationProviderTestConnectionAPI),
            ('/pegatto/superadmin/IntegrationProviderToggleStatus/', IntegrationProviderToggleStatusAPI),
            ('/pegatto/superadmin/IntegrationCredentialCRUD/', IntegrationCredentialCRUD),
            ('/pegatto/superadmin/IntegrationCredentialListwithPagination/', IntegrationCredentialListwithPagination),
            ('/pegatto/superadmin/IntegrationCredentialSearch/', IntegrationCredentialSearch),
            ('/pegatto/superadmin/IntegrationCredentiallistwithoutpaginaton/', IntegrationCredentiallistwithoutpaginaton),
            ('/pegatto/superadmin/IntegrationCredentialFilter/', IntegrationCredentialFilter),
            ('/pegatto/superadmin/IntegrationLogCRUD/', IntegrationLogCRUD),
            ('/pegatto/superadmin/IntegrationLogListwithPagination/', IntegrationLogListwithPagination),
            ('/pegatto/superadmin/IntegrationLogSearch/', IntegrationLogSearch),
            ('/pegatto/superadmin/IntegrationLoglistwithoutpaginaton/', IntegrationLoglistwithoutpaginaton),
            ('/pegatto/superadmin/IntegrationLogFilter/', IntegrationLogFilter),
            ('/pegatto/superadmin/IntegrationLogExport/', IntegrationLogExportAPI),
            ('/pegatto/superadmin/IntegrationLogsSummaryKPI/', IntegrationLogsSummaryKPIAPI),
        ]
        for path_str, view_cls in routes:
            self.assertEqual(resolve(path_str).func.view_class, view_cls)

    def test_secret_masking_and_serializer_pairs(self):
        self.assertEqual(mask_integration_secret('EAAGm0PX4ZCpsBA12345678904567'), '************4567')
        self.assertEqual(mask_integration_secret('1234'), '****')
        self.assertEqual(mask_integration_secret(''), '')

        cred = IntegrationCredential(
            Credential_Id='ICR000000001',
            App_Id='APP1234567',
            Access_Token='EAAGm0PX4ZCpsBA12345678904567',
            Verify_Token='verify_secret_3210',
            Api_Key='pk_live_1234567890abcd',
            Api_Secret='sk_live_secret_9999',
        )
        rep = IntegrationCredentialSerializer(cred).data
        self.assertEqual(rep['App_Id'], 'APP1234567')
        self.assertTrue(rep['Access_Token'].endswith('4567') and rep['Access_Token'].startswith('*'))
        self.assertTrue(rep['Verify_Token'].endswith('3210') and rep['Verify_Token'].startswith('*'))
        self.assertTrue(rep['Api_Key'].endswith('abcd') and rep['Api_Key'].startswith('*'))
        self.assertTrue(rep['Api_Secret'].endswith('9999') and rep['Api_Secret'].startswith('*'))

        for model_cls, flat_ser, depth_ser, table_name in [
            (IntegrationCategory, IntegrationCategorySerializer, IntegrationCategorySerializers, 'IntegrationCategory'),
            (IntegrationProvider, IntegrationProviderSerializer, IntegrationProviderSerializers, 'IntegrationProvider'),
            (IntegrationCredential, IntegrationCredentialSerializer, IntegrationCredentialSerializers, 'IntegrationCredential'),
            (IntegrationLog, IntegrationLogSerializer, IntegrationLogSerializers, 'IntegrationLog'),
        ]:
            self.assertEqual(model_cls._meta.db_table, table_name)
            self.assertIs(flat_ser.Meta.model, model_cls)
            self.assertIs(depth_ser.Meta.model, model_cls)
            self.assertEqual(depth_ser.Meta.depth, 1)
