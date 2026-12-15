from django.test import SimpleTestCase
from django.urls import resolve

from CRMSuperAdmin.models import (
    CommunicationCampaign,
    CommunicationMessage,
    CommunicationTemplate,
    PaymentGatewayConfiguration,
)
from CRMSuperAdmin.serializer import (
    CommunicationCampaignSerializer,
    CommunicationCampaignSerializers,
    CommunicationMessageSerializer,
    CommunicationMessageSerializers,
    CommunicationTemplateSerializer,
    CommunicationTemplateSerializers,
    PaymentGatewayConfigurationSerializer,
    PaymentGatewayConfigurationSerializers,
)
from CRMSuperAdmin.views import (
    CommunicationCampaignCRUD,
    CommunicationCampaignExportAPI,
    CommunicationCampaignFilter,
    CommunicationCampaignListwithPagination,
    CommunicationCampaignSearch,
    CommunicationCampaignlistwithoutpaginaton,
    CommunicationMessageCRUD,
    CommunicationMessageExportAPI,
    CommunicationMessageFilter,
    CommunicationMessageListwithPagination,
    CommunicationMessageSearch,
    CommunicationMessagelistwithoutpaginaton,
    CommunicationOverviewKPIAPI,
    CommunicationSendAPI,
    CommunicationTemplateCRUD,
    CommunicationTemplateExportAPI,
    CommunicationTemplateFilter,
    CommunicationTemplateListwithPagination,
    CommunicationTemplateSearch,
    CommunicationTemplatelistwithoutpaginaton,
    CommunicationWebhookCallbackAPI,
    PaymentGatewayConfigurationCRUD,
    PaymentGatewayConfigurationExportAPI,
    PaymentGatewayConfigurationFilter,
    PaymentGatewayConfigurationListwithPagination,
    PaymentGatewayConfigurationSearch,
    PaymentGatewayConfigurationlistwithoutpaginaton,
    PaymentGatewayTestConnectionAPI,
    PaymentGatewayTransactionsAPI,
    PaymentGatewayWebhookVerifyAPI,
)


class IntegrationPhase2UnitTests(SimpleTestCase):
    def test_all_phase2_urls_resolve_properly(self):
        routes = [
            ('/pegatto/superadmin/CommunicationTemplateCRUD/', CommunicationTemplateCRUD),
            ('/pegatto/superadmin/CommunicationTemplateListwithPagination/', CommunicationTemplateListwithPagination),
            ('/pegatto/superadmin/CommunicationTemplateSearch/', CommunicationTemplateSearch),
            ('/pegatto/superadmin/CommunicationTemplatelistwithoutpaginaton/', CommunicationTemplatelistwithoutpaginaton),
            ('/pegatto/superadmin/CommunicationTemplateFilter/', CommunicationTemplateFilter),
            ('/pegatto/superadmin/CommunicationTemplateExport/', CommunicationTemplateExportAPI),
            ('/pegatto/superadmin/CommunicationMessageCRUD/', CommunicationMessageCRUD),
            ('/pegatto/superadmin/CommunicationMessageListwithPagination/', CommunicationMessageListwithPagination),
            ('/pegatto/superadmin/CommunicationMessageSearch/', CommunicationMessageSearch),
            ('/pegatto/superadmin/CommunicationMessagelistwithoutpaginaton/', CommunicationMessagelistwithoutpaginaton),
            ('/pegatto/superadmin/CommunicationMessageFilter/', CommunicationMessageFilter),
            ('/pegatto/superadmin/CommunicationMessageExport/', CommunicationMessageExportAPI),
            ('/pegatto/superadmin/CommunicationSend/', CommunicationSendAPI),
            ('/pegatto/superadmin/CommunicationWebhookCallback/', CommunicationWebhookCallbackAPI),
            ('/pegatto/superadmin/CommunicationCampaignCRUD/', CommunicationCampaignCRUD),
            ('/pegatto/superadmin/CommunicationCampaignListwithPagination/', CommunicationCampaignListwithPagination),
            ('/pegatto/superadmin/CommunicationCampaignSearch/', CommunicationCampaignSearch),
            ('/pegatto/superadmin/CommunicationCampaignlistwithoutpaginaton/', CommunicationCampaignlistwithoutpaginaton),
            ('/pegatto/superadmin/CommunicationCampaignFilter/', CommunicationCampaignFilter),
            ('/pegatto/superadmin/CommunicationCampaignExport/', CommunicationCampaignExportAPI),
            ('/pegatto/superadmin/CommunicationOverviewKPI/', CommunicationOverviewKPIAPI),
            ('/pegatto/superadmin/PaymentGatewayConfigurationCRUD/', PaymentGatewayConfigurationCRUD),
            ('/pegatto/superadmin/PaymentGatewayConfigurationListwithPagination/', PaymentGatewayConfigurationListwithPagination),
            ('/pegatto/superadmin/PaymentGatewayConfigurationSearch/', PaymentGatewayConfigurationSearch),
            ('/pegatto/superadmin/PaymentGatewayConfigurationlistwithoutpaginaton/', PaymentGatewayConfigurationlistwithoutpaginaton),
            ('/pegatto/superadmin/PaymentGatewayConfigurationFilter/', PaymentGatewayConfigurationFilter),
            ('/pegatto/superadmin/PaymentGatewayConfigurationExport/', PaymentGatewayConfigurationExportAPI),
            ('/pegatto/superadmin/PaymentGatewayTestConnection/', PaymentGatewayTestConnectionAPI),
            ('/pegatto/superadmin/PaymentGatewayTransactions/', PaymentGatewayTransactionsAPI),
            ('/pegatto/superadmin/PaymentGatewayWebhookVerify/', PaymentGatewayWebhookVerifyAPI),
        ]
        for path_str, view_cls in routes:
            self.assertEqual(resolve(path_str).func.view_class, view_cls)

    def test_payment_gateway_masking_and_validation(self):
        gw = PaymentGatewayConfiguration(
            Gateway_Id='PGC000000001',
            Display_Name='Razorpay',
            Gateway_Type='Razorpay',
            Mode='Test',
            Test_Key_Id='rzp_test_1234',
            Test_Key_Secret='rzp_secret_test_9876',
            Live_Key_Secret='rzp_secret_live_5432',
            Webhook_Secret='whsec_99887766',
        )
        rep = PaymentGatewayConfigurationSerializer(gw).data
        self.assertEqual(rep['Test_Key_Id'], 'rzp_test_1234')
        self.assertTrue(rep['Test_Key_Secret'].endswith('9876') and rep['Test_Key_Secret'].startswith('*'))
        self.assertTrue(rep['Live_Key_Secret'].endswith('5432') and rep['Live_Key_Secret'].startswith('*'))
        self.assertTrue(rep['Webhook_Secret'].endswith('7766') and rep['Webhook_Secret'].startswith('*'))

        invalid_ser = PaymentGatewayConfigurationSerializer(data={
            'Display_Name': 'Stripe',
            'Gateway_Type': 'Stripe',
            'Mode': 'Live',
            'Is_Enabled': True,
        })
        self.assertFalse(invalid_ser.is_valid())

        for model_cls, flat_ser, depth_ser, table_name in [
            (CommunicationTemplate, CommunicationTemplateSerializer, CommunicationTemplateSerializers, 'CommunicationTemplate'),
            (CommunicationMessage, CommunicationMessageSerializer, CommunicationMessageSerializers, 'CommunicationMessage'),
            (CommunicationCampaign, CommunicationCampaignSerializer, CommunicationCampaignSerializers, 'CommunicationCampaign'),
            (PaymentGatewayConfiguration, PaymentGatewayConfigurationSerializer, PaymentGatewayConfigurationSerializers, 'PaymentGatewayConfiguration'),
        ]:
            self.assertEqual(model_cls._meta.db_table, table_name)
            self.assertIs(flat_ser.Meta.model, model_cls)
            self.assertIs(depth_ser.Meta.model, model_cls)
            self.assertEqual(depth_ser.Meta.depth, 1)
