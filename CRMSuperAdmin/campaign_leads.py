"""Sales campaign recipients, registration review and CRM conversion."""
import csv
from collections import Counter
from django.utils import timezone

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse
from rest_framework import serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from partner.models import Partner
from .models import Account, Campaign, Leads

STAGES = ('New', 'Contacted', 'Interested', 'Qualified', 'Rejected', 'Converted')


def allowed_audience(campaign):
    target = (campaign.Target_Audience or '').strip().casefold()
    return next((group for group in ('leads', 'customers', 'partners')
                 if target in (group, group[:-1])), None)


def directory_contact(pk, email, name, company=None, partner=None, phone=None):
    address = (email or '').strip()
    return {'id': pk, 'email': address, 'phone': (phone or '').strip(),
            'name': (name or '').strip() or partner or company or address or str(pk),
            'company_name': company or '', 'partner_name': partner or ''}


def directory(user, source, ids=None):
    org = user.Organization_Id
    if not org:
        return []
    filters = {'Is_Deleted': False}
    if ids is not None:
        filters['pk__in'] = ids
    if source == 'leads':
        rows = Leads.objects.filter(Organization_Id_id=org, **filters).values_list(
            'pk', 'LeadFirstName', 'LeadLastName', 'CompanyName', 'EmailId', 'PhoneNo')
        return [directory_contact(pk, email, ' '.join(filter(None, [first, last])), company, phone=phone)
                for pk, first, last, company, email, phone in rows]
    if source == 'customers':
        rows = Account.objects.filter(Organization_Id_id=org, **filters).values_list(
            'pk', 'Organization_Name', 'Contact_Name', 'Mail', 'Phone_Number')
        return [directory_contact(pk, email, name, company, phone=phone) for pk, company, name, email, phone in rows]
    if source == 'partners':
        rows = Partner.objects.filter(**filters)
        if not user.is_superuser:
            rows = rows.filter(Q(Organization_Id_id=org) | Q(Organization_Id__isnull=True))
        return [directory_contact(pk, email, contact, legal or trade, trade or legal or contact, phone=phone)
                for pk, trade, legal, contact, email, phone in
                rows.values_list('pk', 'Trade_Name', 'Legal_Name', 'Primary_Contact_Name', 'Primary_Email', 'Primary_Phone')]
    raise serializers.ValidationError({'Error': 'Unknown recipient type.'})


class CampaignDirectoryAPI(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        if request.query_params.get('source') == 'employees':
            users = get_user_model().objects.filter(Organization_Id=request.user.Organization_Id, is_active=True)
            return Response([{'id': user.pk, 'name': user.get_full_name() or user.get_username()}
                             for user in users.order_by('username')])
        source = request.query_params.get('source')
        code = request.query_params.get('campaign')
        if code:
            campaign = Campaign.objects.filter(Campaign_ID=code, Organization_Id_id=request.user.Organization_Id,
                                               Is_Deleted=False).first()
            if not campaign:
                return Response({'Error': 'Campaign not found.'}, status=404)
            if allowed_audience(campaign) not in (None, source):
                return Response({'Error': 'This directory is outside the campaign audience.'}, status=400)
        rows = directory(request.user, source)
        return Response(sorted(rows, key=lambda item: item['name'].lower()))


class CampaignFilters(serializers.Serializer):
    page = serializers.IntegerField(default=1, min_value=1, max_value=2147483647)
    page_size = serializers.IntegerField(default=10, min_value=1, max_value=100)
    stage = serializers.ChoiceField(choices=STAGES, required=False, allow_blank=True)
    search = serializers.CharField(required=False, allow_blank=True, max_length=250)
    product = serializers.CharField(required=False, allow_blank=True, max_length=150)
    fromdate = serializers.DateField(required=False)
    todate = serializers.DateField(required=False)


class CampaignLeadEdit(serializers.Serializer):
    id = serializers.IntegerField(min_value=1, max_value=2**63-1)
    Status = serializers.ChoiceField(choices=STAGES)
    Remarks = serializers.CharField(max_length=3000, required=False, allow_blank=True)
    assigned_to = serializers.IntegerField(required=False, allow_null=True, min_value=1)


def metadata(lead):
    if lead.Lead_Json is None:
        return {}
    if not isinstance(lead.Lead_Json, dict) or not isinstance(lead.Lead_Json.get('campaigns', {}), dict):
        raise serializers.ValidationError({'Error': 'This lead requires manual review.'})
    return lead.Lead_Json.copy()


@transaction.atomic
def register_lead(campaign, name, company, email, phone, city, notes, registered=None):
    # One CRM contact can respond to more than one campaign.
    org = campaign.Organization_Id_id
    Leads._meta.get_field('Organization_Id').related_model.objects.select_for_update().only('pk').get(pk=org)
    matches = list(Leads.objects.select_for_update().filter(
        Q(EmailId__iexact=email) | Q(Mobile_No=phone), Organization_Id_id=org, Is_Deleted=False)[:2])
    if len(matches) > 1:
        raise serializers.ValidationError({'Error': 'Contact details match different leads. Please contact the organizer.'})
    code = campaign.Campaign_ID
    registered = registered or timezone.localdate()
    product = (campaign.Product or getattr(campaign.Product_Id, 'Product_Name', '') or '')[:100]
    lead = matches[0] if matches else Leads(
        Organization_Id_id=org, LeadFirstName=name[:50], LeadLastName=name[50:] or None,
        CompanyName=company, EmailId=email, Mobile_No=phone, City=city, Created_Date=registered,
        LeadSource='Email Campaign', Lead_Status='open', Lead_Stage='New', Partner_Or_Customer_Leads='Lead',
        Product_Id_id=campaign.Product_Id_id, Product_Name=product, Notes=notes[:250], LeadDescription=notes)
    info = metadata(lead)
    history = info.setdefault('campaigns', {})
    if code in history or (lead.Campaign_Id or '').lower() == code.lower():
        return lead, False
    if lead.Campaign_Id and lead.Campaign_Id not in history:
        history[lead.Campaign_Id] = {}
    history[code] = {'date': registered.isoformat(), 'product': product, 'notes': notes,
                     'name': name, 'company': company, 'email': email, 'phone': phone, 'city': city}
    lead.Lead_Json = info
    lead.Campaign_Id = code
    if lead.pk:
        # Public registrations must never replace a CRM contact's identity or owner.
        lead.LeadSource = lead.LeadSource or 'Email Campaign'
        lead.save(update_fields=['Lead_Json', 'Campaign_Id', 'LeadSource'])
    else:
        lead.save()
    return lead, True


def render(row, code, campaign_name):
    info = row.Lead_Json if isinstance(row.Lead_Json, dict) else {}
    details = info.get('campaigns', {}).get(code, {})
    return {
        'id': row.pk, 'campaign': campaign_name, 'code': code,
        'name': details.get('name') or ' '.join(filter(None, (row.LeadFirstName, row.LeadLastName))),
        'company': details.get('company', row.CompanyName), 'email': details.get('email', row.EmailId),
        'phone': details.get('phone', row.Mobile_No), 'city': details.get('city', row.City),
        'product': details.get('product', row.Product_Name), 'created': details.get('date') or str(row.Created_Date or ''),
        'status': row.Lead_Stage or 'New', 'notes': details.get('notes', row.Notes),
        'remarks': info.get('campaign_remarks', ''), 'lead_id': row.pk, 'assigned_to': row.Lead_Owner_Id_id,
        'owner': row.Lead_Owner_Id.get_username() if row.Lead_Owner_Id_id else None,
    }


def export_leads(rows):
    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = 'attachment; filename="campaign-leads.csv"'
    writer = csv.writer(response)
    columns = ['code', 'campaign', 'created', 'product', 'name', 'company', 'email', 'phone',
               'city', 'status', 'owner', 'notes', 'remarks', 'lead_id']
    writer.writerow(columns)
    for values in rows:
        cells = [str(values[key] or '') for key in columns]
        writer.writerow(["'" + cell if cell.lstrip().startswith(('=', '+', '-', '@')) else cell for cell in cells])
    return response


class CampaignRegistrationsAPI(APIView):
    permission_classes = [IsAuthenticated]

    def campaigns(self):
        return Campaign.objects.filter(Organization_Id_id=self.request.user.Organization_Id, Is_Deleted=False)

    def rows(self):
        return Leads.objects.filter(Organization_Id_id=self.request.user.Organization_Id, Is_Deleted=False,
                                    Campaign_Id__in=self.campaigns().values('Campaign_ID'))

    def get(self, request, *args, **kwargs):
        params = request.query_params
        form = CampaignFilters(data=params)
        form.is_valid(raise_exception=True)
        data = form.validated_data
        campaigns = self.campaigns()
        code = params.get('Campaign_ID') or params.get('campaign')
        if code:
            campaigns = campaigns.filter(Campaign_ID__iexact=code)
        if params.get('id'):
            if not params['id'].isascii() or not params['id'].isdigit() or len(params['id']) > 18:
                return Response({'Error': 'Invalid campaign ID.'}, status=400)
            campaigns = campaigns.filter(pk=params['id'])
        names = dict(campaigns.values_list('Campaign_ID', 'Campaign_Name'))
        rows = self.rows().select_related('Lead_Owner_Id').order_by('-pk')
        if code or params.get('id'):
            if not names:
                return Response({'Error': 'Campaign not found.'}, status=404)
            key = next(iter(names))
            rows = rows.filter(Q(Campaign_Id=key) | Q(Lead_Json__campaigns__has_key=key))
        if data.get('stage'):
            rows = rows.filter(Lead_Stage=data['stage'])
        term = data.get('search', '').casefold()
        product = data.get('product', '').casefold()
        results = []
        for lead in rows.iterator():
            info = lead.Lead_Json if isinstance(lead.Lead_Json, dict) else {}
            for key in dict.fromkeys([lead.Campaign_Id, *info.get('campaigns', {})]):
                if key not in names:
                    continue
                record = render(lead, key, names[key])
                if term and not any(term in str(record[field]).casefold() for field in
                                    ('name', 'email', 'company', 'phone', 'campaign')):
                    continue
                if product and product not in (record['product'] or '').casefold():
                    continue
                if data.get('fromdate') and record['created'] < data['fromdate'].isoformat():
                    continue
                if data.get('todate') and record['created'] > data['todate'].isoformat():
                    continue
                results.append(record)
        results.sort(key=lambda row: row['created'], reverse=True)
        if params.get('export') == 'csv':
            return export_leads(results)
        counts = Counter(row['status'] for row in results)
        stats = {'total': len(results), 'qualified': counts['Qualified'], 'converted': counts['Converted'],
                 'rejected': counts['Rejected']}
        size, page = data['page_size'], data['page']
        start = (page - 1) * size
        return Response({'count': len(results), 'stats': stats, 'page': page, 'page_size': size,
                         'results': results[start:start + size]})

    @transaction.atomic
    def patch(self, request, *args, **kwargs):
        form = CampaignLeadEdit(data=request.data)
        form.is_valid(raise_exception=True)
        data = form.validated_data
        row = self.rows().select_for_update().filter(pk=data['id']).first()
        if not row:
            return Response({'Error': 'Lead not found.'}, status=404)
        if 'assigned_to' in data:
            owner = data['assigned_to']
            if owner and not get_user_model().objects.filter(
                    pk=owner, Organization_Id=request.user.Organization_Id, is_active=True).exists():
                return Response({'Error': 'Choose an active employee in your organization.'}, status=400)
            row.Lead_Owner_Id_id = owner
        row.Lead_Stage = data['Status']
        info = metadata(row)
        info['campaign_remarks'] = data.get('Remarks', info.get('campaign_remarks', ''))
        row.Lead_Json = info
        row.Updated_Date = timezone.localdate()
        row.save(update_fields=['Lead_Stage', 'Lead_Json', 'Lead_Owner_Id', 'Updated_Date'])
        return Response(render(row, row.Campaign_Id, self.campaigns().get(Campaign_ID=row.Campaign_Id).Campaign_Name))
