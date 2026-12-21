import json
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import resolve
from rest_framework.test import APIRequestFactory, force_authenticate
from rest_framework.exceptions import ValidationError
from partner.models import Partner
from partner.serializer import PartnerApplicationSerializer
from partner.views import PartnerApplicationCRUD
from partneracademy.models import Certificate

from .models import PartnerRecruitmentCampaign


class PartnerRecruitmentTests(TestCase):
    def setUp(self):
        self.factory = APIRequestFactory()
        self.user = get_user_model().objects.create(username='campaign-manager', UserType='SuperAdmin')

    def call(self, endpoint, method='get', **data):
        path = '/superadmin/PartnerRecruitmentCampaign' + endpoint + '/'
        request = getattr(self.factory, method)(path, data, format='json')
        force_authenticate(request, user=self.user)
        response = resolve(path).func(request)
        if not response.streaming and not hasattr(response, 'data'):
            response.data = json.loads(response.content)
        return response

    def test_anonymous_and_tenant_routes(self):
        path = '/demo/superadmin/PartnerRecruitmentCampaignKPIAPI/'
        match = resolve(path)
        request = self.factory.get(path)
        self.assertEqual(match.func(request, **match.kwargs).status_code, 401)
        force_authenticate(request, user=self.user)
        self.assertEqual(match.func(request, **match.kwargs).status_code, 200)

    def test_campaign_lifecycle(self):
        response = self.call('CRUD', 'post', Campaign_Name='West', Target_Region='Goa',
                             Channels=['Email'], Tracking_Mode='Manual', Signups=8, Qualified=5,
                             Onboarded=2, Is_Deleted=True)
        self.assertEqual(response.status_code, 201, response.data)
        campaign = response.data
        pk = campaign['id']
        self.assertEqual(campaign['Conversion'], 25)
        self.assertEqual(campaign['Created_By'], self.user.pk)
        self.assertEqual(self.call('CRUD', id=pk).data['Status'], 'Planned')
        self.assertEqual(self.call('CRUD', 'patch', id=pk, Status='Running').status_code, 200)
        self.call('CRUD', 'post', Campaign_Name='North')
        self.assertEqual(self.call('Search', search='west').data['count'], 1)
        self.assertEqual(self.call('Filter', region='goa', status='running').data['count'], 1)
        page = self.call('ListwithPagination', page_size=1).data
        self.assertEqual(len(page['results']), 1)
        self.assertEqual(page['status_counts']['Running'], 1)
        dashboard = self.call('KPIAPI').data
        self.assertEqual(dashboard['kpis']['total_signups'], 8)
        self.assertEqual(dashboard['trend'][-1]['cumulative'], 8)
        self.assertIn(b'25.0%', b''.join(self.call('ExportAPI', region='Goa').streaming_content))
        self.assertEqual(self.call('CRUD', 'delete', id=pk).status_code, 200)
        self.assertTrue(PartnerRecruitmentCampaign.objects.get(pk=pk).Is_Deleted)
        self.assertEqual(self.call('CRUD', id=pk).status_code, 404)
        self.assertEqual(self.call('KPIAPI').data['kpis']['total_signups'], 0)

    def test_campaign_management_format(self):
        campaign = self.call('CRUD', 'post', Campaign_Name='Launch', Target_Region='Goa').data
        code = campaign['Recruitment_Campaign_ID']
        self.assertEqual(self.call('CRUD', Recruitment_Campaign_ID=code).data['id'], campaign['id'])
        updated = self.call('CRUD', 'put', Recruitment_Campaign_ID=code,
                            Campaign_Name='Launch event', Status='Running')
        self.assertEqual(updated.data['Campaign_Name'], 'Launch event')
        self.call('CRUD', 'post', Campaign_Name='Another campaign')
        page = self.call('Filter', 'post', Status='Running', Target_Region='Goa').data
        self.assertEqual((page['count'], page['page']), (1, 1))
        self.assertEqual(page['results'][0]['id'], campaign['id'])
        self.assertEqual(len(self.call('ListWithoutPagination').data), 2)
        self.assertIn('next', self.call('ListwithPagination').data)
        self.assertIn('kpis', self.call('KPI', 'post', Status='Running').data)
        csv = b''.join(self.call('Export', 'post', Status='Running').streaming_content)
        self.assertIn(b'Launch event', csv)
        self.assertNotIn(b'Another campaign', csv)

    def test_invalid_inputs(self):
        self.assertEqual(self.call('CRUD', id='invalid').status_code, 400)
        for fields in [{'Reach': -1}, {'Channels': 'Email'}, {'Status': 'Unknown'}, {'Campaign_Name': ' '}]:
            payload = {'Campaign_Name': 'Test', **fields}
            self.assertEqual(self.call('CRUD', 'post', **payload).status_code, 400)
        for fields in [{'Signups': 2}, {'Tracking_Mode': 'Manual', 'Certified': 1},
                       {'Start_Date': '2026-11-02', 'End_Date': '2026-11-01'}]:
            self.assertEqual(self.call('CRUD', 'post', Campaign_Name='Test', **fields).status_code, 400)
        for fields in [{'page_size': 101}, {'start_date': 'bad'}, {'page': -1}]:
            self.assertEqual(self.call('ListwithPagination', **fields).status_code, 400)

    @patch('CRMSuperAdmin.views._send_campaign_email', return_value=(['contact@example.org'], []))
    def test_unassigned_partner_can_be_selected_and_emailed(self, send):
        campaign = PartnerRecruitmentCampaign.objects.create(
            Campaign_Name='Demo', Organization_Id=self.user.Organization_Id, Status='Running', Channels=['mail'])
        partner = Partner.objects.create(Legal_Name='Demo Partner', Primary_Email='contact@example.org')
        Partner.objects.create(Is_Deleted=True, Primary_Email='deleted@example.org')
        code = campaign.Recruitment_Campaign_ID
        rows = self.call('SendMail', Recruitment_Campaign_ID=code).data
        self.assertEqual(rows, [{'id': partner.pk, 'name': 'Demo Partner', 'email': partner.Primary_Email}])
        path = '/superadmin/PartnerRecruitmentCampaignSendMail/'
        request = self.factory.post(path, dict(Recruitment_Campaign_ID=code, partners=rows,
                                    subject='Demo', message='Register'), format='json',
                                    HTTP_ORIGIN='http://localhost:3004')
        force_authenticate(request, user=self.user)
        self.assertEqual(resolve(path).func(request).status_code, 200)
        self.assertEqual(send.call_args.args[2], [partner.Primary_Email])

    def test_registration_creates_partner_application(self):
        campaign = PartnerRecruitmentCampaign.objects.create(
            Campaign_Name='Demo', Organization_Id=self.user.Organization_Id, Status='Running')
        path = '/superadmin/PartnerRecruitmentRegister/'
        payload = dict(Campaign_ID=campaign.Recruitment_Campaign_ID, EmailId='test@example.org',
                       LeadFirstName='Example', CompanyName='Example Ltd', Mobile_No='1234567890')
        submit = resolve(path).func
        self.assertEqual(submit(self.factory.post(path, payload, format='json')).status_code, 201)
        payload['EmailId'] = 'TEST@example.org'
        self.assertEqual(submit(self.factory.post(path, payload, format='json')).status_code, 400)
        application = campaign.attributions.get().Application
        self.assertEqual(application.status, 'SUBMITTED')
        self.assertTrue(application.application_number)
        self.assertEqual(self.call('Leads').data['count'], 1)
        self.assertEqual(self.call('Leads', 'patch', id=application.pk, Status='QUALIFIED').status_code, 200)
        application.refresh_from_db()
        self.assertEqual(application.status, 'QUALIFIED')
        self.assertEqual(self.call('KPI').data['kpis']['total_signups'], 1)

    def test_live_tracking(self):
        campaign = self.call('CRUD', 'post', Campaign_Name='Live', Status='Running').data
        data = {'Recruitment_Campaign_ID': campaign['Recruitment_Campaign_ID'],
                'applicant_name': 'Applicant', 'email': 'applicant@example.com', 'status': 'APPROVED'}
        serializer = PartnerApplicationSerializer(data=data)
        serializer.is_valid(raise_exception=True)
        application = serializer.save()
        application.refresh_from_db()
        self.assertTrue(application.application_number)
        duplicate = PartnerApplicationSerializer(data=data)
        duplicate.is_valid(raise_exception=True)
        with self.assertRaises(ValidationError):
            duplicate.save()
        self.assertEqual(application.status, 'SUBMITTED')
        self.assertEqual(self.call('KPIAPI').data['kpis']['total_qualified'], 0)
        partner = Partner.objects.create(PartnerApplication_Id=application)
        for _ in range(2):
            Certificate.objects.create(Partner=partner, Status='Issued')
        pk = campaign['id']
        details = self.call('CRUD', id=pk).data
        self.assertEqual([details[k] for k in ('Signups', 'Qualified', 'Onboarded', 'Certified')], [1]*4)
        self.assertEqual(self.call('Applicants', id=pk).data['count'], 1)
        self.assertEqual(self.call('KPIAPI').data['trend'][0]['signups'], 1)
        Certificate.objects.filter(Partner=partner).update(Status='Revoked')
        self.assertEqual(self.call('KPIAPI').data['kpis']['total_certified'], 0)
        self.call('CRUD', 'patch', id=pk, Status='Completed')
        serializer = PartnerApplicationSerializer(data=data)
        serializer.is_valid(raise_exception=True)
        with self.assertRaises(ValidationError):
            serializer.save()

    def test_scope_and_permissions(self):
        pk = self.call('CRUD', 'post', Campaign_Name='Private').data['id']
        self.user.Organization_Id += 1
        self.assertEqual(self.call('CRUD', id=pk).status_code, 404)
        self.assertEqual(self.call('Applicants', id=pk).status_code, 404)
        self.assertEqual(self.call('ListWithoutPagination').data, [])
        self.assertNotIn(b'Private', b''.join(self.call('ExportAPI').streaming_content))
        self.user.UserType = 'User'
        self.assertEqual(self.call('KPIAPI').status_code, 403)

    def test_application_api_scope(self):
        campaign = self.call('CRUD', 'post', Campaign_Name='Tracking', Status='Running').data
        view = PartnerApplicationCRUD.as_view()
        response = view(self.factory.post('/', {
            'email': 'test@example.org', 'Recruitment_Campaign_ID': campaign['Recruitment_Campaign_ID'],
        }, format='json'))
        self.assertEqual(response.status_code, 201, response.content)
        pk = self.call('Applicants', id=campaign['id']).data['results'][0]['id']
        self.assertEqual(view(self.factory.get('/', {'id': pk})).status_code, 404)
        request = self.factory.patch('/', {'id': pk, 'status': 'APPROVED'}, format='json')
        force_authenticate(request, user=self.user)
        self.assertEqual(view(request).status_code, 200)
        self.assertEqual(self.call('KPIAPI').data['kpis']['total_qualified'], 1)
        self.user.Organization_Id += 1
        request = self.factory.delete('/?id=' + str(pk))
        force_authenticate(request, user=self.user)
        self.assertEqual(view(request).status_code, 404)

    def test_date_filter_and_safe_csv(self):
        self.call('CRUD', 'post', Campaign_Name='=SUM(1)')
        self.assertIn(b"'=SUM(1)", b''.join(self.call('ExportAPI').streaming_content))
        self.assertEqual(self.call('Search', end_date='2000-01-01').data['count'], 0)
