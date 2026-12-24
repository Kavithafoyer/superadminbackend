from unittest.mock import patch

from django.test import SimpleTestCase

from CRMUserAdmin.models import Userlookup
from .serializer import CampaignSerializer, PartnerRecruitmentCampaignSerializer


class CampaignStatusTests(SimpleTestCase):
    def setUp(self):
        rows = [
            Userlookup(pk=1, Lookupid='L1', Lookupname='Campaign Status', Values=['Draft']),
            Userlookup(pk=2, Lookupid='L2', Lookupname='Campaign Status', Values=['Paused', 'running'], Defaultvalue='paused'),
            Userlookup(pk=3, Lookupid='L3', Lookupname='Recruitment Status', Values=[{'label': 'Review'}], Defaultvalue='Review'),
        ]
        query = patch.object(Userlookup.objects, 'filter')
        self.query = query.start()
        self.addCleanup(query.stop)
        self.query.return_value.only.return_value = rows

    def test_lookup_defaults_and_custom_values(self):
        for serializer, expected in [(CampaignSerializer, 'Paused'), (PartnerRecruitmentCampaignSerializer, 'Review')]:
            for data in [{}, {'Status': expected}]:
                form = serializer(data=data, partial=True)
                self.assertTrue(form.is_valid(), form.errors)
                self.assertEqual(form.validated_data['Status'], expected)
        self.query.assert_called_with(Is_Deleted=False)

    def test_operational_spelling_is_preserved(self):
        form = CampaignSerializer(data={'Status': 'Running'}, partial=True)
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.validated_data['Status'], 'Running')

    def test_retired_or_other_group_values_are_rejected(self):
        for serializer, value in [(CampaignSerializer, 'Draft'), (CampaignSerializer, 'Review'),
                                  (PartnerRecruitmentCampaignSerializer, 'Running')]:
            form = serializer(data={'Status': value}, partial=True)
            self.assertFalse(form.is_valid())
            self.assertIn('Status', form.errors)

    def test_missing_lookup_preserves_existing_records_only(self):
        self.query.return_value.only.return_value = []
        for serializer, identifier in [(CampaignSerializer, 'Campaign_ID'),
                                       (PartnerRecruitmentCampaignSerializer, 'Recruitment_Campaign_ID')]:
            instance = serializer.Meta.model(Status='Retired', **{identifier: 'test'})
            for data in [{}, {'Status': 'Retired'}]:
                self.assertTrue(serializer(instance, data=data, partial=True).is_valid())
                self.assertFalse(serializer(data=data, partial=True).is_valid())
