from django.test import SimpleTestCase
from django.urls import resolve

from CRMSuperAdmin.models import (
    APIKey,
    ConnectorSyncJob,
    ThirdPartyConnector,
    WebhookDelivery,
    WebhookEndpoint,
)
from CRMSuperAdmin.serializer import (
    APIKeySerializer,
    APIKeySerializers,
    ConnectorSyncJobSerializer,
    ConnectorSyncJobSerializers,
    ThirdPartyConnectorSerializer,
    ThirdPartyConnectorSerializers,
    WebhookDeliverySerializer,
    WebhookDeliverySerializers,
    WebhookEndpointSerializer,
    WebhookEndpointSerializers,
)
from CRMSuperAdmin.views import (
    APIKeyCRUD,
    APIKeyFilter,
    APIKeyListwithPagination,
    APIKeyRevokeAPI,
    APIKeySearch,
    APIKeyValidateAndTrackAPI,
    APIKeylistwithoutpaginaton,
    ConnectorOAuthAuthorizeAPI,
    ConnectorSyncJobListwithPagination,
    ConnectorSyncRunAPI,
    IntegrationOverviewDashboardAPI,
    IntegrationProviderDetailInterlinkAPI,
    ThirdPartyConnectorCRUD,
    ThirdPartyConnectorExportAPI,
    ThirdPartyConnectorFilter,
    ThirdPartyConnectorListwithPagination,
    ThirdPartyConnectorSearch,
    ThirdPartyConnectorlistwithoutpaginaton,
    WebhookDeliveryListwithPagination,
    WebhookDispatchAPI,
    WebhookEndpointCRUD,
    WebhookEndpointFilter,
    WebhookEndpointListwithPagination,
    WebhookEndpointSearch,
    WebhookEndpointlistwithoutpaginaton,
)


class IntegrationPhase3UnitTests(SimpleTestCase):
    def test_all_phase3_and_interlink_urls_resolve(self):
        routes = [
            ('/pegatto/superadmin/ThirdPartyConnectorCRUD/', ThirdPartyConnectorCRUD),
            ('/pegatto/superadmin/ThirdPartyConnectorListwithPagination/', ThirdPartyConnectorListwithPagination),
            ('/pegatto/superadmin/ThirdPartyConnectorSearch/', ThirdPartyConnectorSearch),
            ('/pegatto/superadmin/ThirdPartyConnectorlistwithoutpaginaton/', ThirdPartyConnectorlistwithoutpaginaton),
            ('/pegatto/superadmin/ThirdPartyConnectorFilter/', ThirdPartyConnectorFilter),
            ('/pegatto/superadmin/ThirdPartyConnectorExport/', ThirdPartyConnectorExportAPI),
            ('/pegatto/superadmin/ConnectorOAuthAuthorize/', ConnectorOAuthAuthorizeAPI),
            ('/pegatto/superadmin/ConnectorSyncRun/', ConnectorSyncRunAPI),
            ('/pegatto/superadmin/ConnectorSyncJobListwithPagination/', ConnectorSyncJobListwithPagination),
            ('/pegatto/superadmin/APIKeyCRUD/', APIKeyCRUD),
            ('/pegatto/superadmin/APIKeyListwithPagination/', APIKeyListwithPagination),
            ('/pegatto/superadmin/APIKeySearch/', APIKeySearch),
            ('/pegatto/superadmin/APIKeylistwithoutpaginaton/', APIKeylistwithoutpaginaton),
            ('/pegatto/superadmin/APIKeyFilter/', APIKeyFilter),
            ('/pegatto/superadmin/APIKeyRevoke/', APIKeyRevokeAPI),
            ('/pegatto/superadmin/APIKeyValidate/', APIKeyValidateAndTrackAPI),
            ('/pegatto/superadmin/WebhookEndpointCRUD/', WebhookEndpointCRUD),
            ('/pegatto/superadmin/WebhookEndpointListwithPagination/', WebhookEndpointListwithPagination),
            ('/pegatto/superadmin/WebhookEndpointSearch/', WebhookEndpointSearch),
            ('/pegatto/superadmin/WebhookEndpointlistwithoutpaginaton/', WebhookEndpointlistwithoutpaginaton),
            ('/pegatto/superadmin/WebhookEndpointFilter/', WebhookEndpointFilter),
            ('/pegatto/superadmin/WebhookDispatch/', WebhookDispatchAPI),
            ('/pegatto/superadmin/WebhookDeliveryListwithPagination/', WebhookDeliveryListwithPagination),
            ('/pegatto/superadmin/IntegrationProviderInterlink/', IntegrationProviderDetailInterlinkAPI),
            ('/pegatto/superadmin/IntegrationOverviewDashboard/', IntegrationOverviewDashboardAPI),
        ]
        for path_str, view_cls in routes:
            self.assertEqual(resolve(path_str).func.view_class, view_cls)

    def test_phase3_masking_https_and_model_pairs(self):
        conn = ThirdPartyConnector(
            Connector_Id='TPC000000001',
            Connector_Name='Google Workspace',
            Client_Id='client-123',
            Client_Secret='secret-abc-9999',
            OAuth_Access_Token='ya29.a0AfH6SMC1234',
        )
        conn_rep = ThirdPartyConnectorSerializer(conn).data
        self.assertTrue(conn_rep['Client_Secret'].endswith('9999') and conn_rep['Client_Secret'].startswith('*'))
        self.assertTrue(conn_rep['OAuth_Access_Token'].endswith('1234') and conn_rep['OAuth_Access_Token'].startswith('*'))

        key = APIKey(APIKey_Id='APK000000001', Key_Name='CRM Integration', Key_Hash='abc', Key_Masked='pk_live_********8f3d')
        key_rep = APIKeySerializer(key).data
        self.assertNotIn('Key_Hash', key_rep)

        bad_wh = WebhookEndpointSerializer(data={'Webhook_Name': 'Insecure', 'Endpoint_URL': 'http://example.com/hook'})
        self.assertFalse(bad_wh.is_valid())

        wh = WebhookEndpoint(Webhook_Id='WHE000000001', Webhook_Name='CRM Hook', Endpoint_URL='https://crm.foyertech.com/hook', Signing_Secret='whsec_12345678abcd')
        wh_rep = WebhookEndpointSerializer(wh).data
        self.assertTrue(wh_rep['Signing_Secret'].endswith('abcd') and wh_rep['Signing_Secret'].startswith('*'))

        for model_cls, flat_ser, depth_ser, table_name in [
            (ThirdPartyConnector, ThirdPartyConnectorSerializer, ThirdPartyConnectorSerializers, 'ThirdPartyConnector'),
            (ConnectorSyncJob, ConnectorSyncJobSerializer, ConnectorSyncJobSerializers, 'ConnectorSyncJob'),
            (APIKey, APIKeySerializer, APIKeySerializers, 'APIKey'),
            (WebhookEndpoint, WebhookEndpointSerializer, WebhookEndpointSerializers, 'WebhookEndpoint'),
            (WebhookDelivery, WebhookDeliverySerializer, WebhookDeliverySerializers, 'WebhookDelivery'),
        ]:
            self.assertEqual(model_cls._meta.db_table, table_name)
            self.assertIs(flat_ser.Meta.model, model_cls)
            self.assertIs(depth_ser.Meta.model, model_cls)
            self.assertEqual(depth_ser.Meta.depth, 1)
