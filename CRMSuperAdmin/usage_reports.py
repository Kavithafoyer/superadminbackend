"""Reports & Analytics. Period flows use inclusive dates. Snapshots use recorded coverage."""
import re
from collections import Counter, defaultdict
from datetime import timedelta
from decimal import Decimal
from calendar import monthrange

from django.db.models import Q
from django.utils import timezone
from rest_framework import serializers
from partner.models import Partner, PartnerPayout, PartnerDeal, ImplementationProject, PartnerCustomerLead
from partneracademy.models import Certificate, ModuleEnrollment
from tenant_management.models import TenantLifecycleProfile
from .models import Account, ProductMaster, Plan, Subscriptions, Addsubscriptionrequest
from .revenue_reports import invoices, money, allocate

REPORTS = ('executive-dashboard', 'product-wise-reports', 'subscription-revenue',
           'partner-performance', 'customer-growth-retention', 'addon-sales')
PERIODS = ('last_30_days', 'last_90_days', 'last_12_months', 'ytd', 'custom')
FORMATS = ('csv', 'xlsx', 'pdf')


def month(d):
    return d.strftime('%Y-%m')


def day(dt):
    return timezone.localdate(dt) if timezone.is_aware(dt) else dt.date()


def periods(today):
    first = today.replace(day=1)
    return dict(last_30_days=today-timedelta(days=29), last_90_days=today-timedelta(days=89),
                last_12_months=first.replace(year=first.year-1)+timedelta(days=monthrange(first.year-1, first.month)[1]),
                ytd=first.replace(month=1))


def months(start, end):
    d = start.replace(day=1)
    while d <= end:
        last = d.replace(day=monthrange(d.year, d.month)[1])
        yield month(d), min(last, end)
        d = last + timedelta(days=1)


class ReportParams(serializers.Serializer):
    date_range = serializers.ChoiceField(PERIODS, required=False)
    from_date = serializers.DateField(required=False)
    to_date = serializers.DateField(required=False)
    product_id = serializers.IntegerField(min_value=1, required=False)
    customer_id = serializers.IntegerField(min_value=1, required=False)
    partner_id = serializers.IntegerField(min_value=1, required=False)
    plan_id = serializers.IntegerField(min_value=1, required=False)
    format = serializers.ChoiceField(FORMATS, required=False)

    def validate(self, attrs):
        unknown = set(self.initial_data) - set(self.fields)
        if unknown:
            raise serializers.ValidationError({key: 'Unsupported parameter' for key in unknown})
        today = timezone.localdate()
        custom = 'from_date' in attrs or 'to_date' in attrs
        period = attrs.setdefault('date_range', 'custom' if custom else 'last_12_months')
        if period == 'custom':
            if not {'from_date', 'to_date'} <= attrs.keys():
                raise serializers.ValidationError('Provide both from_date and to_date.')
            start, end = attrs['from_date'], attrs['to_date']
            if start.year < 1900 or end.year > 9998 or not 0 <= (end-start).days <= 3660:
                raise serializers.ValidationError('Use ordered dates spanning at most 3661 days.')
        elif custom:
            raise serializers.ValidationError('Use date_range=custom with explicit dates.')
        else:
            attrs.update(from_date=periods(today)[period], to_date=today)
        for key in ('product_id', 'partner_id', 'plan_id', 'customer_id'):
            if key in attrs and key not in dimensions(self.context['report']):
                raise serializers.ValidationError({key: 'Not available for this report.'})
        return attrs


def dimensions(report):
    if report == 'partner-performance':
        return ['partner_id']
    keys = ['product_id', 'partner_id']
    if report in ('subscription-revenue', 'customer-growth-retention', 'addon-sales'):
        keys.extend(['customer_id', 'plan_id'])
    elif report == 'product-wise-reports':
        keys.append('plan_id')
    return keys


def filters(report):
    today = timezone.localdate()
    result = dict(report=report, formats=FORMATS, date_ranges=[
        dict(value=k, from_date=v, to_date=today) for k, v in periods(today).items()
    ] + [dict(value='custom')])
    if 'product_id' in dimensions(report):
        result['products'] = [dict(id=i, name=n or code) for i,n,code in ProductMaster.objects.filter(
            Is_Deleted=False).order_by('Product_Name','id').values_list('id','Product_Name','Product_Code')]
    if 'plan_id' in dimensions(report):
        result['plans'] = list(Plan.objects.filter(Is_Deleted=False).order_by('Plan_Name','id').values('id','Plan_Name','Product'))
    if 'customer_id' in dimensions(report):
        result['customers'] = [dict(id=i, name=org or contact) for i, org, contact in Account.objects.filter(
            Is_Deleted=False).order_by('Organization_Name', 'id').values_list('id', 'Organization_Name', 'Contact_Name')]
    result['partners'] = [dict(id=i, name=n or legal or code) for i,n,legal,code in Partner.objects.filter(
        Is_Deleted=False).order_by('Trade_Name','id').values_list('id','Trade_Name','Legal_Name','Partner_Code')]
    return result


def pct(n, total):
    return round(100*n/total, 2) if total else None


def groups(counter):
    return [dict(name=k, count=v) for k,v in counter.most_common()]


def scoped(qs, p, product='Product_Id_id', partner='Customer_Id__Partner_Id_id'):
    if 'product_id' in p:
        qs = qs.filter(**{product:p['product_id']})
    if 'partner_id' in p:
        qs = qs.filter(**{partner:p['partner_id']})
    return qs


def billing_months(term, plan_cycle):
    """The subscription term overrides the current plan's billing cycle."""
    for value in (term, plan_cycle):
        cycle = (value or '').strip().lower()
        match = re.fullmatch(r'([1-9]\d*)[\s-]*(months?|mos?|years?|yrs?)', cycle)
        if match:
            return int(match[1]) * (12 if match[2].startswith('y') else 1)
        if cycle in ('semiannual', 'semi-annual', 'half yearly', 'half-yearly'):
            return 6
        if 'year' in cycle or 'annual' in cycle:
            return 12
        if 'quarter' in cycle:
            return 3
        if cycle in ('month', 'monthly'):
            return 1
    return 1


def coverage(p, include_bookings=False):
    qs = scoped(Subscriptions.objects.filter(Is_Deleted=False, Is_Archived=False), p)
    if 'customer_id' in p:
        qs = qs.filter(Customer_Id_id=p['customer_id'])
    if 'plan_id' in p:
        qs = qs.filter(Plan_Id_id=p['plan_id'])
    rows = []
    for s in qs.exclude(status__iexact='pending_payment').values(
        'id','Customer_Id_id','Customer_Id__Organization_Name','Customer_Name','Transaction_Type',
        'Renewal_Date','Next_Renewal_Date','Product_Id_id','Product_Id__Product_Name','Plan_Id_id',
        'Plan_Id__Plan_Name','Plan_Name','Plan_Id__billing_cycle','status','SubscriptionPeriod',
        'SuscriptionAmount','start_date','SubscriptionDate','end_date','Cancelled_Date',
        'is_trial','previous_subscription_id','Currency_Code').iterator():
        start = s['start_date'] or s['SubscriptionDate']
        # A renewal can be purchased before the next service period starts.
        renewed = bool(s['previous_subscription_id'])
        booked = (s['Renewal_Date'] or start) if renewed else start
        if not start or (start > p['to_date'] and not (
                include_bookings and renewed and p['from_date'] <= booked <= p['to_date'])):
            continue
        end = s['end_date']
        if s['Cancelled_Date']:
            last = day(s['Cancelled_Date'])-timedelta(days=1)
            end = min(end,last) if end else last
        if (s['status'] or '').lower() in ('expired','cancelled','suspended') and not end:
            continue
        divisor = billing_months(s['SubscriptionPeriod'], s['Plan_Id__billing_cycle'])
        rate = money(s['SuscriptionAmount']) / divisor if not s['is_trial'] else Decimal(0)
        rows.append(dict(id=s['id'], customer=s['Customer_Id_id'], product=s['Product_Id_id'],
                         customer_name=s['Customer_Id__Organization_Name'] or s['Customer_Name'],
                         amount=money(s['SuscriptionAmount']), booked=booked,
                         transaction_type=s['Transaction_Type'] or ('Renewal' if renewed else 'New'),
                         next_renewal=s['Next_Renewal_Date'],
                         name=s['Product_Id__Product_Name'], plan=s['Plan_Id__Plan_Name'] or s['Plan_Name'],
                         start=start, end=end, mrr=rate, trial=s['is_trial'], status=s['status'],
                         currency=s['Currency_Code'] or 'INR', renewal=s['previous_subscription_id']))
    return rows


def active(s, at):
    return s['start'] <= at and (not s['end'] or s['end'] >= at)


def customers(rows, at):
    return {s['customer'] for s in rows if s['customer'] and active(s, at)}


def sales(p):
    # Allocate the invoice header once, before filtering individual lines.
    # The invoice helper calls the billing account ID tenant_id.
    params = dict(p, tenant_id=p['customer_id']) if 'customer_id' in p else p
    for invoice in invoices(params,p['from_date'],p['to_date']):
        lines = invoice.report_lines or [None]
        weights = [max(money(l.TotalAmount)-money(l.TaxAmount),0) if l else 1 for l in lines]
        for line, amount in zip(lines, allocate(money(invoice.InvoiceAmount),weights)):
            product = line.Product_Id_id if line else invoice.Product_Id_id
            plan = line.Plan_Id_id if line else None
            if p.get('product_id',product) != product or p.get('plan_id',plan) != plan:
                continue
            kind = ((line.Item_Type if line else invoice.InvoiceFor) or 'other').lower()
            yield dict(date=day(invoice.Invoice_Date), customer=invoice.Customer_Id_id, product=product,
                       partner=invoice.Customer_Id.Partner_Id_id if invoice.Customer_Id_id else None,
                       plan=plan, category=kind, amount=amount, quantity=line.Quantity if line else 1,
                       name=(line.Description if line else None) or kind)


def addons(p, subs, billed):
    entries = [s for s in billed if s['category'] in ('addon','add-on','license','storage','extension')]
    eligible = {s['customer'] for s in subs if s['customer'] and (not s['end'] or s['end'] >= p['from_date'])}
    buyers = {s['customer'] for s in entries if s['customer']}
    names = dict(ProductMaster.objects.values_list('pk','Product_Name'))
    plans = dict(Plan.objects.values_list('pk','Plan_Name'))
    def summarize(rows):
        return dict(revenue=money(sum(s['amount'] for s in rows)),
                    units=sum(s['quantity'] for s in rows), customers=len({s['customer'] for s in rows if s['customer']}))
    def grouped(key):
        buckets = defaultdict(list)
        for row in entries:
            buckets[row[key]].append(row)
        return sorted([dict(**{key:k},**summarize(rows)) for k,rows in buckets.items()],
                      key=lambda r:r['revenue'],reverse=True)
    products = grouped('product')
    for r in products:
        key = r['product']
        base = {s['customer'] for s in subs if s['product']==key and s['customer'] and
                (not s['end'] or s['end']>=p['from_date'])}
        attached = {s['customer'] for s in entries if s['product']==key}
        r.update(name=names.get(key),eligible_customers=len(base),attach_rate=pct(len(base & attached),len(base)))
    by_plan = grouped('plan')
    for r in by_plan:
        r['name'] = plans.get(r['plan'])
    requests = scoped(Addsubscriptionrequest.objects.filter(RequestDate__range=(p['from_date'],p['to_date'])),p)
    if 'customer_id' in p:
        requests = requests.filter(Customer_Id_id=p['customer_id'])
    if 'plan_id' in p:
        requests = requests.filter(Plan_Id_id=p['plan_id'])
    conversion = Counter(requests.values_list('Paymentsflg',flat=True))
    requested = sum(conversion.values())
    totals = summarize(entries)
    return dict(kpis=dict(addon_revenue=totals['revenue'],addons_sold=totals['units'],
                requests=requested, paid_requests=conversion[True],conversion_rate=pct(conversion[True],requested),
                customers_with_addons=len(buyers), eligible_customers=len(eligible),
                avg_addons_per_customer=round(totals['units']/len(buyers),2) if buyers else None,
                attach_rate=pct(len(eligible & buyers),len(eligible))),
                trend=[dict(month=m,**summarize([s for s in entries if month(s['date'])==m]))
                       for m,_ in months(p['from_date'],p['to_date'])],
                by_category=grouped('category'),top_addons=grouped('name'),by_plan=by_plan,by_product=products)


def growth(p, subs, billed):
    start,end = p['from_date'],p['to_date']
    first = {}
    for s in subs:
        if s['customer']:
            first[s['customer']] = min(s['start'],first.get(s['customer'],s['start']))
    def stats(a,b):
        previous = customers(subs,a-timedelta(days=1))
        current = customers(subs,b)
        return dict(total_customers=sum(d<=b for d in first.values()),active_customers=len(current),
                    new_customers=sum(a<=d<=b for d in first.values()),churned_customers=len(previous-current),
                    retention_rate=pct(len(previous & current),len(previous)),
                    churn_rate=pct(len(previous-current),len(previous)))
    cohorts = defaultdict(set)
    for key,d in first.items():
        if d>=start:
            cohorts[month(d)].add(key)
    snapshots = {m:customers(subs,d) for m,d in months(start,end)}
    def segments(field):
        buckets = defaultdict(set)
        for s in subs:
            if s['customer'] and active(s,end):
                buckets[s[field]].add(s['customer'])
        return [dict(name=k,customers=len(v)) for k,v in buckets.items()]
    kpis=stats(start,end)
    current=customers(subs,end)
    net=len(current)-len(customers(subs,start-timedelta(days=1)))
    income=sum(s['amount'] for s in billed if s['customer'] in current)
    arpu=money(income/len(current)) if current else None
    tenure=round(sum((end-first[c]).days for c in current)/len(current),1) if current else None
    kpis.update(net_customer_growth=net,avg_tenure_days=tenure,arpu=arpu,
                estimated_lifetime_revenue=money(arpu*100/Decimal(str(kpis['churn_rate'])))
                if arpu is not None and kpis['churn_rate'] else None)
    return dict(kpis=kpis,by_product=segments('name'),by_plan=segments('plan'),
                trend=[dict(month=m,**stats(max(start,d.replace(day=1)),d)) for m,d in months(start,end)],
                cohorts=[dict(month=k,size=len(ids),retention={m:pct(len(ids & customers_at),len(ids))
                         for m,customers_at in snapshots.items() if m>=k}) for k,ids in sorted(cohorts.items())])


def subscription_summary(subs,a,b):
    current = [s for s in subs if active(s,b)]
    mrr = sum((s['mrr'] for s in current if s['currency']=='INR'),Decimal(0))
    renewed = {s['renewal'] for s in subs if s['renewal'] and s.get('booked', s['start'])<=b}
    due = {s['id'] for s in subs if not s['trial'] and s['end'] and a<=s['end']<=b}
    return dict(mrr=money(mrr),arr=money(mrr*12),active_subscriptions=len(current),
                due_for_renewal=len(due),renewal_rate=pct(len(renewed & due),len(due)))


def subscription(p, subs, billed):
    start,end = p['from_date'],p['to_date']
    def summary(a,b):
        types = Counter()
        for row in billed:
            if a<=row['date']<=b:
                types[row['category']]+=row['amount']
        return dict(**subscription_summary(subs,a,b),
                    new_subscriptions=sum(a<=s['start']<=b and not s['renewal'] for s in subs),
                    renewals=sum(bool(s['renewal']) and a<=s['booked']<=b for s in subs),
                    subscription_revenue=types['plan']+types['subscription'],revenue_by_type=dict(types))
    kpis=summary(start,end)
    kpis.update(transactions=groups(Counter(s['transaction_type'] for s in subs if start<=s['booked']<=end)),
                arpu=money(kpis['mrr']/len(customers(subs,end))) if customers(subs,end) else None)
    return dict(kpis=kpis,
                trend=[dict(month=m,**summary(max(start,d.replace(day=1)),d)) for m,d in months(start,end)],
                by_plan=groups(Counter(s['plan'] for s in subs if active(s,end))),
                recent_subscriptions=sorted([dict(id=s['id'],product=s['name'],plan=s['plan'],
                    customer_name=s['customer_name'],amount=s['amount'],currency=s['currency'],
                    transaction_type=s['transaction_type'],booked=s['booked'],next_renewal=s['next_renewal'],
                    start=s['start'],end=s['end'],renewal=bool(s['renewal']),status=s['status'])
                    for s in subs if start<=s['booked']<=end],key=lambda r:(r['booked'],r['id']),reverse=True)[:25])


def products(p, subs):
    start,end=p['from_date'],p['to_date']
    qs=scoped(TenantLifecycleProfile.objects.filter(since_date__lte=end),p,'product_id','account__Partner_Id_id')
    # Lifecycle profiles store plan names, not foreign keys.
    if 'plan_id' in p:
        plan = Plan.objects.filter(pk=p['plan_id'], Is_Deleted=False).first()
        if not plan or not plan.Plan_Name:
            qs = qs.none()
        else:
            qs = qs.filter(plan_name__iexact=plan.Plan_Name)
            if plan.Product_id:
                qs = qs.filter(product_id=plan.Product_id)
    tenants=list(qs.values('product_id','status','plan_name','since_date','account_id'))
    names=ProductMaster.objects.filter(Is_Deleted=False)
    if 'product_id' in p:
        names=names.filter(pk=p['product_id'])
    if 'partner_id' in p or 'plan_id' in p:
        names = names.filter(pk__in={s['product'] for s in subs} | {t['product_id'] for t in tenants})
    by_id=dict(names.order_by('Product_Name','id').values_list('id','Product_Name'))
    for s in subs:
        by_id.setdefault(s['product'],s['name'])
    for t in tenants:
        by_id.setdefault(t['product_id'],None)
    def metrics(rows,profiles):
        result=subscription_summary(rows,start,end)
        return dict(total_tenants=len(profiles), active_tenants=sum(t['status']=='Active' for t in profiles),
                    new_tenants=sum(start <= t['since_date'] <= end for t in profiles), **result)
    rows=[]
    for key,name in by_id.items():
        part=[s for s in subs if s['product']==key]
        profiles=[t for t in tenants if t['product_id']==key]
        rows.append(dict(product_id=key,name=name,**metrics(part,profiles),
                    trend=[dict(month=m,mrr=money(sum(s['mrr'] for s in part if active(s,d) and s['currency']=='INR')))
                           for m,d in months(start,end)]))
    kpis = metrics(subs, tenants)
    paying = {(s['customer'],s['product']) for s in subs if active(s,end) and s['mrr']>0}
    trials = {(s['customer'],s['product']) for s in subs if active(s,end) and s['trial']}
    counts = Counter()
    for tenant in tenants:
        account, product, plan = tenant['account_id'], tenant['product_id'], tenant['plan_name']
        key = (account,product)
        if account and key in paying:
            counts['paying_tenants'] += 1
        elif account and key in trials:
            counts['trial_tenants'] += 1
        elif 'free' in (plan or '').lower():
            counts['free_core_tenants'] += 1
        else:
            counts['unclassified_tenants'] += 1
    for key in ('paying_tenants','trial_tenants','free_core_tenants','unclassified_tenants'):
        kpis[key] = counts[key]
    return dict(kpis=kpis,products=rows,tenants_by_plan=groups(Counter(t['plan_name'] for t in tenants)),
                tenant_growth=[dict(month=m,total=sum(t['since_date']<=d for t in tenants),
                    new=sum(max(start,d.replace(day=1))<=t['since_date']<=d for t in tenants))
                    for m,d in months(start,end)])


def partners(p,billed,summary_only=False):
    start,end=p['from_date'],p['to_date']
    qs=Partner.objects.filter(Is_Deleted=False,Created_Date__date__lte=end)
    if 'partner_id' in p:
        qs=qs.filter(pk=p['partner_id'])
    if 'product_id' in p:
        from .models import Account
        # An account may have several product tenants and no primary product.
        product = p['product_id']
        profiles = TenantLifecycleProfile.objects.filter(product_id=product, since_date__lte=end)
        subscriptions = Subscriptions.objects.filter(
            Q(start_date__lte=end) | Q(start_date=None, SubscriptionDate__lte=end),
            Product_Id_id=product, Is_Deleted=False, Is_Archived=False,
        ).exclude(status__iexact='pending_payment')
        accounts = Account.objects.filter(
            Q(Product_Id_id=product) | Q(pk__in=profiles.values('account_id')) |
            Q(pk__in=subscriptions.values('Customer_Id_id')), Is_Deleted=False,
        )
        qs = qs.filter(Q(pk__in=accounts.values('Partner_Id_id')) |
                       Q(pk__in={row['partner'] for row in billed if row['partner']}))
    certs=set(Certificate.objects.filter(Is_Deleted=False,Status__iexact='issued',Issued_Date__date__lte=end,
              Partner_id__in=qs).filter(Q(Expiry_Date=None)|Q(Expiry_Date__date__gte=end)).values_list('Partner_id',flat=True))
    rows={i:dict(id=i,code=code,partner_code=partner_code,name=n or legal,tier=tier,status=status,source=source,
                 joined=day(created),certified=i in certs,revenue=Decimal(0))
          for i,code,partner_code,n,legal,tier,status,source,created in qs.values_list('id','Partner_Id','Partner_Code','Trade_Name',
          'Legal_Name','Tier','Status','Partner_Type','Created_Date')}
    kpis=dict(total_partners=len(rows),certified_partners=len(certs),
              active_partners=sum((r['status'] or '').lower()=='active' for r in rows.values()),
              new_partners=sum(r['joined']>=start for r in rows.values()))
    training=ModuleEnrollment.objects.filter(Partner_id__in=qs,Is_Deleted=False,
        Started_Date__date__lte=end).filter(Q(Completed_Date=None)|Q(Completed_Date__date__gt=end))
    kpis['training_in_progress']=training.values('Partner_id').distinct().count()
    codes = {str(value) for row in rows.values() for value in (row['id'], row['code'], row['partner_code']) if value}
    leads=PartnerCustomerLead.objects.filter(Is_Deleted=False,created_at__date__range=(start,end))
    if 'partner_id' in p or 'product_id' in p:
        leads=leads.filter(partner_org_id__in=codes)
    kpis['leads_generated']=leads.count()
    kpis['qualified_leads']=leads.filter(lead_status__iexact='qualified').count()
    kpis['billed_customers']=len({s['customer'] for s in billed if s['partner'] in rows and s['amount']>0})
    if summary_only:
        return kpis
    revenue=Counter()
    source=Counter()
    for s in billed:
        if s['partner'] in rows:
            row=rows[s['partner']]
            row['revenue']+=s['amount']
            source[row['source']]+=s['amount']
            revenue[month(s['date'])]+=s['amount']
    deals=PartnerDeal.objects.filter(Is_Deleted=False,created_at__date__range=(start,end))
    projects=ImplementationProject.objects.filter(Is_Deleted=False,created_at__date__range=(start,end))
    payouts=PartnerPayout.objects.filter(Is_Deleted=False,disbursement_date__range=(start,end))
    if 'partner_id' in p:
        deals=deals.filter(partner_org_id__in=codes)
        projects=projects.filter(partner_org_id__in=codes)
        payouts=payouts.filter(partner_id__in=codes)
    kpis.update(partner_revenue=sum(revenue.values()),commission_payout=money(sum(
        v or 0 for v in payouts.values_list('net_payable',flat=True))),deals=deals.count())
    return dict(kpis=kpis,by_tier=groups(Counter(r['tier'] for r in rows.values())),
                by_source=[dict(source=k,revenue=v) for k,v in source.items()],
                top_partners=sorted(rows.values(),key=lambda r:r['revenue'],reverse=True),
                implementations=groups(Counter(projects.values_list('status',flat=True))),
                deals_by_stage=groups(Counter(deals.values_list('deal_stage',flat=True))),
                trend=[dict(month=m,revenue=revenue[m],total=sum(r['joined']<=d for r in rows.values()),
                    new=sum(max(start,d.replace(day=1))<=r['joined']<=d for r in rows.values()))
                    for m,d in months(start,end)])


def split_products(subs):
    buckets = defaultdict(list)
    for s in subs:
        buckets[s['product'],s['name']].append(s)
    return buckets


def build(report,p):
    billed = [] if report == 'product-wise-reports' else list(sales(p))
    if report == 'partner-performance':
        return partners(p,billed)
    subs = coverage(p, include_bookings=report in ('subscription-revenue', 'executive-dashboard'))
    if report == 'customer-growth-retention':
        return growth(p,subs,billed)
    if report == 'addon-sales':
        return addons(p,subs,billed)
    if report == 'subscription-revenue':
        data = subscription(p,subs,billed)
        data['by_product'] = [dict(product_id=k,name=name,**subscription_summary(part,p['from_date'],p['to_date']))
                              for (k,name),part in split_products(subs).items()]
        return data
    data = products(p,subs)
    if report == 'executive-dashboard':
        data['kpis'].update(partners(p,billed,True))
        data['kpis']['addon_revenue'] = addons(p,subs,billed)['kpis']['addon_revenue']
        data['revenue_trend'] = subscription(p,subs,billed)['trend']
    return data
