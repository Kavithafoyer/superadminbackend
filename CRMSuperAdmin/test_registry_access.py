"""Isolated registry regression tests. No project database or network required."""
import inspect
import os
from unittest import TestCase
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import connections
from django.db.utils import ConnectionHandler
from rest_framework.exceptions import PermissionDenied
from rest_framework.test import APIRequestFactory, force_authenticate

from . import views, whatsapp_service, linkedin_service
from .integration_access import RegistryPermission, smtp_account
from .models import IntegrationCategory, IntegrationProvider, IntegrationCredential
from .serializer import IntegrationCredentialSerializer


class RegistryTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        original = connections['default']
        db = ConnectionHandler({'default': {'ENGINE': 'django.db.backends.sqlite3',
                                            'NAME': ':memory:'}})['default']
        connections['default'] = db
        cls.addClassCleanup(connections.__setitem__, 'default', original)
        cls.addClassCleanup(db.close)
        cls.endpoints = {c for _, c in inspect.getmembers(views, inspect.isclass)
                         if RegistryPermission in getattr(c, 'permission_classes', ())}
        with db.schema_editor() as editor:
            for model in {v.registry_model for v in cls.endpoints} | {views.PurchasePaymentTransaction, views.Campaign, views.Userorganizationmaster, get_user_model()}:
                editor.create_model(model)
        # Organization and user ids are fixture references outside the three tables.
        db.disable_constraint_checking()
        views.Userorganizationmaster.objects.create(pk=1, Organization_Name='Fixture org')

    def setUp(self):
        self.user = get_user_model()(pk=10, Organization_Id=1, is_active=True)
        self.user.has_perm = lambda p: True
        self.factory = APIRequestFactory()
        for model in (IntegrationCredential, IntegrationProvider, IntegrationCategory):
            model.objects.all()._raw_delete('default')
        self.provider, self.cred = self.add(1, 'whatsapp')
        self.other, self.foreign = self.add(2, 'whatsapp')

    def add(self, org, code):
        provider = IntegrationProvider.objects.create(
            Organization_Id_id=org, Provider_Name=code, Provider_Code=code,
            Status='Connected', Protocol='SMTP' if code == 'email' else 'REST API')
        cred = IntegrationCredential.objects.create(
            Organization_Id_id=org, Integration_Id=provider, Access_Token=f'test-token-{org}',
            Phone_Instance_Id='1234', Api_Secret='test-password', App_Id='sender@example.invalid',
            Api_Key='client', Extra_Config={'smtp_host': 'smtp.invalid', 'refresh_token': 'refresh'})
        return provider, cred

    def call(self, view, method='get', data=None):
        if method == 'delete':
            req = self.factory.delete('/?id=' + str(data['id']))
        else:
            req = getattr(self.factory, method)('/', data or {}, format='json')
        force_authenticate(req, self.user)
        return view.as_view()(req)

    def test_management_endpoints_deny_missing_tenant_and_permissions(self):
        classes = self.endpoints
        self.assertEqual(len(classes), 81)
        for view in classes:
            method = 'get' if hasattr(view, 'get') else 'post'
            with self.subTest(view=view.__name__):
                self.user.Organization_Id = None
                self.assertEqual(self.call(view, method).status_code, 403)
                self.user.Organization_Id = 1
                self.user.has_perm = lambda p: False
                self.assertEqual(self.call(view, method).status_code, 403)
                self.user.has_perm = lambda p: True

    def test_lists_detail_filter_and_write(self):
        for view, method in [(views.IntegrationCredentiallistwithoutpaginaton, 'get'),
                             (views.IntegrationCredentialFilter, 'post'),
                             (views.IntegrationProviderlistwithoutpaginaton, 'get')]:
            response = self.call(view, method)
            self.assertEqual(response.status_code, 200, response.content)
            self.assertIn(b'"Organization_Id":1', response.content)
            self.assertNotIn(b'"Organization_Id":2', response.content)
            self.assertNotIn(b'test-password', response.content)
        self.assertGreaterEqual(self.call(views.IntegrationCredentialCRUD,
                                          data={'id': self.foreign.pk}).status_code, 400)
        for data in ({'Integration_Id': self.other.pk}, {'Organization_Id': 2}):
            self.assertEqual(self.call(views.IntegrationCredentialCRUD, 'post', data).status_code, 403)

    @patch('urllib.request.urlopen')
    def test_whatsapp_isolation_and_denial(self, urlopen):
        urlopen.return_value.__enter__.return_value.read.return_value = b'{}'
        ok, _ = whatsapp_service.test_whatsapp_connection(self.user)
        self.assertTrue(ok)
        self.assertEqual(urlopen.call_args.args[0].get_header('Authorization'), 'Bearer test-token-1')
        urlopen.reset_mock()
        with patch.dict(os.environ, WHATSAPP_ACCESS_TOKEN='legacy'):
            for status in ['Disconnected', 'Disabled', 'Error']:
                self.provider.Status = status
                self.provider.save()
                with self.assertRaises(PermissionDenied):
                    whatsapp_service.test_whatsapp_connection(self.user, {'access_token': 'override'})
            self.provider.Status = 'Connected'
            self.provider.save()
            self.cred.Organization_Id_id = 2
            self.cred.save()
            with self.assertRaises(PermissionDenied):
                whatsapp_service.get_whatsapp_config(self.user)
        urlopen.assert_not_called()

    def test_linkedin_smtp_and_permissions(self):
        self.add(1, 'linkedin_api')
        self.add(2, 'linkedin_api')
        self.assertEqual(linkedin_service.get_linkedin_config(self.user)['client_id'], 'sender@example.invalid')
        self.add(1, 'email')
        self.assertEqual(linkedin_service.get_linkedin_config(self.user)['access_token'], 'test-token-1')
        with patch.object(views, 'SendMailCcccc') as send:
            views._send_campaign_email(self.user, None, ['to@example.invalid'], 'subject', 'body')
            self.assertEqual(send.call_args.kwargs['Host'], 'smtp.invalid')
        self.user.has_perm = lambda p: p.endswith('view_integrationcredential')
        self.assertRaises(PermissionDenied, smtp_account, self.user)
        self.assertRaises(PermissionDenied, linkedin_service.publish_linkedin_post, self.user, 'body')
        self.assertTrue(whatsapp_service.serialize_whatsapp_config(self.user)['has_token'])
        self.assertRaises(PermissionDenied, whatsapp_service.save_whatsapp_config, self.user, '123', 'v1')

    def test_masked_update_and_ambiguous_accounts(self):
        serializer = IntegrationCredentialSerializer(self.cred, partial=True, data={
            'Access_Token': '', 'Api_Secret': '****', 'Extra_Config': {'refresh_token': '***'}})
        serializer.is_valid(raise_exception=True)
        saved = serializer.save()
        self.assertEqual(saved.Access_Token, 'test-token-1')
        self.assertEqual(saved.Api_Secret, 'test-password')
        self.assertEqual(saved.Extra_Config['refresh_token'], 'refresh')
        self.assertEqual(saved.Extra_Config['smtp_host'], 'smtp.invalid')
        self.add(1, 'whatsapp_cloud')
        self.assertRaises(PermissionDenied, whatsapp_service.get_whatsapp_config, self.user)



    def test_owned_provider_with_unassigned_category(self):
        category = IntegrationCategory.objects.create(Category_Name='Private legacy category')
        self.provider.Category_Id = category
        self.provider.save(update_fields=['Category_Id'])
        self.other.Category_Id = category
        self.other.save(update_fields=['Category_Id'])
        view = views.IntegrationProviderListwithPagination
        result = self.call(view)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.data['count'], 1)
        row = result.data['results'][0]
        self.assertEqual(row['id'], self.provider.pk)
        self.assertIsNone(row['Category_Id'])
        self.assertIsNone(row['Category_Name'])
        self.assertNotIn(b'Private legacy category', self.call(views.IntegrationProviderExportAPI).content)
        category.Organization_Id_id = 2
        category.save(update_fields=['Organization_Id'])
        self.assertEqual(self.call(view).data['count'], 0)

    def test_foreign_tenant_reads(self):
        self.user.Organization_Id = 3
        for view in self.endpoints:
            if not hasattr(view, 'get') and 'Filter' not in view.__name__:
                continue
            method = 'post' if 'Filter' in view.__name__ else 'get'
            with self.subTest(view=view.__name__):
                response = self.call(view, method, {'id': self.foreign.pk, 'search': 'whatsapp'})
                if hasattr(response, 'render'):
                    response.render()
                if view.__name__.endswith(('CRUD', 'InterlinkAPI')):
                    self.assertGreaterEqual(response.status_code, 400)
                else:
                    self.assertEqual(response.status_code, 200, response.content[:160])
                self.assertNotIn(b'"whatsapp"', response.content.lower())
                self.assertNotIn(b'test-token', response.content)

    def test_smtp_disabled_and_default_account(self):
        provider, cred = self.add(1, 'email')
        IntegrationCredential.objects.create(Organization_Id_id=1, Integration_Id=provider,
                                             App_Id='other@example.invalid', Api_Secret='other')
        self.assertRaises(PermissionDenied, smtp_account, self.user)
        cred.Extra_Config.update(account_label='Default', sender_email='from@example.invalid')
        cred.save()
        with patch('smtplib.SMTP') as transport:
            views._send_campaign_email(self.user, None, ['to@example.invalid'], 'subject', 'body')
            transport.return_value.login.assert_called_once_with('sender@example.invalid', 'test-password')
            self.assertEqual(transport.return_value.sendmail.call_args.args[0], 'from@example.invalid')
            provider.Is_Active = False
            provider.save()
            self.assertRaises(PermissionDenied, views._send_campaign_email,
                              self.user, None, ['to@example.invalid'], 'subject', 'body')
            self.assertEqual(transport.call_count, 1)

    @patch('CRMSuperAdmin.tenant_settings.resolve_tenant')
    def test_separate_tenant_database(self, lookup):
        from unittest.mock import Mock
        profile = Mock(application_id=2)
        profile.application.organization_id = 2
        lookup.return_value = profile, 'fake', {}
        for method, view in [('get', views.IntegrationProviderlistwithoutpaginaton),
                             ('post', views.IntegrationProviderCRUD), ('put', views.IntegrationProviderCRUD)]:
            response = self.call(view, method, {'Tenant_Id': 'foreign'})
            self.assertEqual(response.status_code, 403)

    @patch('CRMSuperAdmin.quick_email.get_connection')
    def test_quick_email(self, connection):
        from .quick_email import sender_for
        self.add(1, 'email')
        self.assertEqual(sender_for(self.user)[0], 'sender@example.invalid')
        self.assertEqual(connection.call_args.kwargs['host'], 'smtp.invalid')

    def test_configuration_endpoints_and_execution_only_role(self):
        self.add(1, 'linkedin')
        for view in (views.WhatsAppConfigAPI, views.LinkedInConfigAPI):
            result = self.call(view)
            self.assertEqual(result.status_code, 200)
            self.assertTrue(result.data['has_token'])
            self.assertNotIn('test-token-1', str(result.data))
        self.user.has_perm = lambda p: p == 'CRMSuperAdmin.execute_integrationprovider'
        self.assertEqual(self.call(views.WhatsAppConfigAPI).status_code, 403)
        self.assertEqual(self.call(views.LinkedInConfigAPI).status_code, 403)
        self.assertEqual(whatsapp_service.get_whatsapp_config(self.user)['access_token'], 'test-token-1')
        self.assertEqual(linkedin_service.get_linkedin_config(self.user)['access_token'], 'test-token-1')

    def test_foreign_writes_and_server_assigned_org(self):
        for view in self.endpoints:
            for method in ('post', 'put', 'patch'):
                if hasattr(view, method):
                    with self.subTest(endpoint=view.__name__, method=method):
                        result = self.call(view, method, {'Organization_Id': 2})
                        self.assertEqual(result.status_code, 403)
        response = self.call(views.IntegrationCredentialCRUD, 'post', {
            'Integration_Id': self.provider.pk, 'Access_Token': 'fixture', 'Is_Active': False})
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(IntegrationCredential.objects.get(Access_Token='fixture').Organization_Id_id, 1)
        for method in ('patch', 'delete'):
            result = self.call(views.IntegrationCredentialCRUD, method, {
                'id': self.foreign.pk, 'Access_Token': 'overwrite'})
            self.assertGreaterEqual(result.status_code, 400)
        self.foreign.refresh_from_db()
        self.assertFalse(self.foreign.Is_Deleted)
        self.assertEqual(self.foreign.Access_Token, 'test-token-2')
