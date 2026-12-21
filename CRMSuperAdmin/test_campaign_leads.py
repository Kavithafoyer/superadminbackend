from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import resolve
from django.utils import timezone
from rest_framework.test import APIRequestFactory, force_authenticate

from partner.models import Partner
from .models import Account, Campaign, Leads, Userorganizationmaster


class CampaignLeadTests(TestCase):
    def setUp(self):
        self.factory = APIRequestFactory()
        self.org = Userorganizationmaster.objects.create(Organization_Name='Test organization')
        self.user = get_user_model().objects.create(username='sales', Organization_Id=self.org.pk, UserType='SuperAdmin')
        self.campaign = self.create_campaign('C-001')
        self.form = dict(LeadFirstName='Sample', CompanyName='Sample Ltd', EmailId='test@example.org',
                         Mobile_No='1234567890', City='Chennai', Notes='Interested')

    def create_campaign(self, code):
        today = timezone.localdate()
        return Campaign.objects.create(Organization_Id=self.org, Campaign_ID=code, Campaign_Name='Demo',
            Channels=['Email'], Product='Product', Status='Running', Start_Date=today,
            End_Date=today + timedelta(days=7), Objective='Demo', Target_Audience='Prospects')

    def call(self, endpoint, method='get', **data):
        path = '/demo/superadmin/Campaign' + endpoint + '/'
        match = resolve(path)
        request = getattr(self.factory, method)(path, data, format='json')
        if endpoint not in ('Register', 'PublicInfo'):
            force_authenticate(request, user=self.user)
        return match.func(request, **match.kwargs)

    def register(self, code='C-001'):
        return self.call('Register', 'post', Campaign_ID=code, **self.form)

    def edit(self, row, stage):
        return self.call('Registrations', 'patch', id=row.pk, Status=stage,
                         Remarks='Reviewed', assigned_to=self.user.pk)

    def test_direct_registration_and_history(self):
        self.assertTrue(self.call('PublicInfo', campaign='C-001').data['is_open'])
        self.assertEqual(self.register().status_code, 201)
        self.form['EmailId'] = 'TEST@example.org'
        self.assertTrue(self.register().data['already_registered'])
        first = Leads.objects.get()
        self.assertEqual((first.LeadSource, first.Lead_Stage, first.Lead_Status), ('Email Campaign', 'New', 'open'))
        self.assertEqual(self.edit(first, 'Qualified').status_code, 200)
        self.create_campaign('C-002')
        self.assertEqual(self.register('C-002').status_code, 201)
        crm = Leads.objects.get()
        self.assertEqual(crm.Campaign_Id, 'C-002')
        self.assertEqual(crm.Lead_Stage, 'Qualified')
        self.assertEqual(self.call('Registrations', campaign='C-001').data['count'], 1)
        self.assertEqual(self.call('Registrations').data['stats']['qualified'], 2)
        self.assertEqual(self.call('Registrations', campaign='C-002', product='Product').data['count'], 1)
        self.assertIn(b'Sample Ltd', self.call('Registrations', export='csv').content)

    def test_conflicting_matches_and_isolation(self):
        Leads.objects.create(Organization_Id=self.org, EmailId=self.form['EmailId'])
        Leads.objects.create(Organization_Id=self.org, Mobile_No=self.form['Mobile_No'])
        self.assertEqual(self.register().status_code, 400)
        self.form.update(EmailId='other@example.org', Mobile_No='9876543210')
        self.assertEqual(self.register().status_code, 201)
        row = Leads.objects.get(EmailId=self.form['EmailId'])
        self.user.Organization_Id += 1
        self.assertEqual(self.call('Registrations').data['count'], 0)
        self.assertEqual(self.edit(row, 'Rejected').status_code, 404)
        self.assertEqual(self.call('Directory', source='leads').data, [])

    @patch('CRMSuperAdmin.views._send_campaign_email', return_value=(['partner@example.org'], []))
    def test_partner_audience(self, send):
        self.campaign.Target_Audience = 'Partners'
        self.campaign.save(update_fields=['Target_Audience'])
        partner = Partner.objects.create(Primary_Email='partner@example.org')
        for source, field in [('leads', 'lead_ids'), ('customers', 'account_ids')]:
            self.assertEqual(self.call('Directory', source=source, campaign='C-001').status_code, 400)
            self.assertEqual(self.call('SendMail', 'post', id=self.campaign.pk, **{field: [1]}).status_code, 400)
        send.assert_not_called()
        self.assertEqual(self.call('Directory', source='partners', campaign='C-001').data[0]['id'], partner.pk)
        self.assertEqual(self.call('SendMail', 'post', id=self.campaign.pk, partner_ids=[partner.pk]).status_code, 200)
        self.assertEqual(send.call_args.args[2], ['partner@example.org'])

    @patch('CRMSuperAdmin.views._send_campaign_email', return_value=(['a', 'b', 'c', 'd'], []))
    def test_recipients_and_link(self, send):
        lead = Leads.objects.create(Organization_Id=self.org, EmailId='lead@example.org')
        account = Account.objects.create(Account_Id='A-1', Organization_Id=self.org, Mail='customer@example.org')
        partner = Partner.objects.create(Primary_Email='partner@example.org')
        for source in ('leads', 'customers', 'partners', 'employees'):
            self.assertEqual(len(self.call('Directory', source=source).data), 1)
        payload = dict(id=self.campaign.pk, lead_ids=[lead.pk], account_ids=[account.pk],
                       partner_ids=[partner.pk], recipients=['LEAD@example.org', 'manual@example.org'],
                       register_base_url='https://example.org', body='<a href="{{register_url}}">Register Now</a>')
        response = self.call('SendMail', 'post', **payload)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(len(send.call_args.args[2]), 4)
        self.assertIn('https://example.org/campaign-register?campaign=C-001&tenant=demo', send.call_args.args[4])
        self.assertEqual(self.call('SendMail', 'post', preview_emails=[], **payload).status_code, 409)
        self.assertEqual(send.call_count, 1)
