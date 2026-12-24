from django.contrib.auth import get_user_model
from django.db import connections, transaction

from CRMUserAdmin.models import Userlookup


GROUP_NAMES = {
    "lead_sources": ("Lead Source", "Lead Sources", "LeadSource"),
    "lead_stages": ("Lead Stage", "Lead Stages", "LeadStage"),
    "lead_statuses": ("Lead Status", "Lead Statuses", "LeadStatus"),
    "lead_industries": ("Lead Industry", "Lead Industries", "Industry"),
    "request_sources": ("Request Source", "Demo Request Source", "Demo Source"),
    "demo_modes": ("Demo Mode", "Demo Modes", "DemoMode"),
    "demo_statuses": ("Demo Request Status", "Demo Status"),
    "demo_slots": ("Demo Time Slot", "Preferred Time Slot", "Demo Time Slots"),
    "campaign_audiences": ("Campaign Target Audience", "Campaign Target Audiences", "Target Audience"),
    "campaign_channels": ("Campaign Channel", "Campaign Channels", "Marketing Channel"),
    "campaign_objectives": ("Campaign Objective", "Campaign Objectives"),
    "campaign_statuses": ("Campaign Status", "Campaign Statuses"),
    "recruitment_statuses": ("Partner Recruitment Status", "Recruitment Status"),
    "recruitment_channels": ("Partner Recruitment Channel", "Recruitment Channel"),
    "template_channels": ("Template Channel", "Template Channels"),
    "template_categories": ("Template Category", "Template Categories"),
    "template_statuses": ("Template Status", "Template Statuses"),
    "referrer_types": ("Referrer Type", "Referral Source", "Referrer Types"),
    "referral_statuses": ("Referral Status", "Referral Tracking Status"),
    "pipeline_stages": ("Pipeline Stage", "Deal Stage", "Pipeline Stages", "Sales Pipeline Stage"),
    "deal_owners": ("Deal Owner", "Deal Owners", "Sales Deal Owner"),
    "conversion_dimensions": ("Conversion Breakdown Dimension", "Conversion Dimensions"),
    "conversion_periods": ("Conversion Reporting Period", "Conversion Reporting Periods"),
}

PIPELINE_STAGES = ["Qualified", "Proposal", "Negotiation", "Won", "Lost"]

FIXED_GROUPS = {
    "demo_statuses", "template_statuses",
    "referrer_types", "referral_statuses",
    "conversion_dimensions", "conversion_periods",
}


def _normalize_name(name):
    return "".join(char for char in name.casefold() if char.isalnum())


def _unique_strings(values):
    result = {}
    for value in values:
        if isinstance(value, dict):
            value = value.get("value") or value.get("label") or value.get("name")
        if isinstance(value, (str, int)) and not isinstance(value, bool):
            value = str(value).strip()
            if value:
                result.setdefault(value.casefold(), value)
    return list(result.values())


def _defaults(database):
    from CRMSuperAdmin.models import Campaign, CommunicationTemplate, DemoRequest, Leads, PartnerRecruitmentCampaign, ReferralTracking

    owners = get_user_model().objects.using(database).filter(is_active=True).order_by("id")
    industries = Leads.objects.using(database).filter(Is_Deleted=False).exclude(
        Lead_Industry__isnull=True
    ).exclude(Lead_Industry="").order_by("Lead_Industry").values_list("Lead_Industry", flat=True).distinct()
    return {
        "lead_sources": ["Website", "Partner", "Advertisement", "Expo", "Referral", "Campaign"],
        "lead_stages": ["New", "Contacted", "Qualified", "Demo Scheduled", "Proposal Sent", "Converted", "Lost"],
        "lead_statuses": ["open", "Contacted", "Qualified", "Demo Scheduled", "Proposal", "Converted", "Lost"],
        "lead_industries": _unique_strings(industries) or ["Education", "IT / Software", "Retail", "Real Estate", "Other"],
        "request_sources": ["Website", "Partner", "Advertisement", "Expo", "Referral", "Campaign"],
        "demo_modes": ["Online Video Call", "On-Site Visit", "Recorded Walkthrough"],
        "demo_statuses": [key for key, _ in DemoRequest.STATUS_CHOICES],
        "demo_slots": ["10:00 AM", "11:00 AM", "02:00 PM", "03:00 PM", "04:00 PM", "05:00 PM"],
        "campaign_channels": ["whatsapp", "email", "instagram", "facebook", "linkedin"],
        "campaign_audiences": ["Leads", "Customers", "Partners", "All audiences"],
        "campaign_channels": ["whatsapp", "email", "instagram", "facebook", "linkedin", "youtube"],
        "campaign_objectives": ["Lead Generation", "Brand Awareness", "Product Launch", "Customer Retention"],
        "campaign_statuses": [key for key, _ in Campaign.STATUS_CHOICES],
        "recruitment_statuses": [key for key, _ in PartnerRecruitmentCampaign.STATUS_CHOICES],
        "recruitment_channels": ["linkedin", "facebook", "mail", "instagram", "whatsapp", "youtube"],
        "template_channels": [key for key, _ in CommunicationTemplate.CHANNEL_CHOICES],
        "template_categories": ["Promotional", "Onboarding", "Follow-up", "Announcement", "Event / Webinar", "Partner Invite", "Newsletter"],
        "template_statuses": [key for key, _ in CommunicationTemplate.STATUS_CHOICES],
        "referrer_types": [key for key, _ in ReferralTracking.REFERRER_TYPE_CHOICES],
        "referral_statuses": [key for key, _ in ReferralTracking.STATUS_CHOICES],
        "pipeline_stages": PIPELINE_STAGES,
        "deal_owners": _unique_strings(user.get_full_name() or user.get_username() for user in owners),
        "conversion_dimensions": ["product", "channel", "campaign", "region", "partner"],
        "conversion_periods": ["30", "90", "180"],
    }


def _key_by_name():
    return {_normalize_name(alias): key for key, aliases in GROUP_NAMES.items() for alias in aliases}


def pipeline_stage_values(database="default"):
    names = {_normalize_name(name) for name in GROUP_NAMES["pipeline_stages"]}
    rows = Userlookup.objects.using(database).filter(Is_Deleted=False).order_by("id").values_list("Lookupname", "Values")
    canonical = {stage.casefold(): stage for stage in PIPELINE_STAGES}
    values = _unique_strings(
        value for name, values in rows
        if _normalize_name(name) in names and isinstance(values, list)
        for value in values
    )
    return _unique_strings([*(canonical.get(value.casefold(), value) for value in values), *PIPELINE_STAGES])


CAMPAIGN_STATUS_LIMITS = {"campaign_statuses": 50, "recruitment_statuses": 30}


def campaign_status_options(key, rows=None):
    """Match Userlookuplist: preferred name first, newest non-deleted row wins."""
    from CRMSuperAdmin.models import Campaign, PartnerRecruitmentCampaign

    model = Campaign if key == "campaign_statuses" else PartnerRecruitmentCampaign
    # Preserve existing operational spelling without adding unconfigured options.
    spelling = {value.casefold(): value for value, _ in model.STATUS_CHOICES}
    if rows is None:
        rows = Userlookup.objects.filter(Is_Deleted=False).only("Lookupname", "Values", "Defaultvalue")
    by_name = {}
    for row in rows:
        name = _normalize_name(row.Lookupname or "")
        if name not in by_name or row.pk > by_name[name].pk:
            by_name[name] = row
    for alias in GROUP_NAMES[key]:
        row = by_name.get(_normalize_name(alias))
        if row is None:
            continue
        values = row.Values if isinstance(row.Values, list) else []
        options = [spelling.get(v.casefold(), v) for v in _unique_strings(values)
                   if len(v) <= CAMPAIGN_STATUS_LIMITS[key]]
        default = (row.Defaultvalue or "").strip().casefold()
        return options, next((v for v in options if v.casefold() == default), None)
    return [], None


def growth_lookup_values(rows, database="default"):
    rows = list(rows)
    defaults = _defaults(database)
    groups = {}
    keys = _key_by_name()
    for row in rows:
        key = keys.get(_normalize_name(row.Lookupname))
        if key and isinstance(row.Values, list):
            groups.setdefault(key, []).extend(row.Values)

    result = {}
    for key, fallback in defaults.items():
        if key in CAMPAIGN_STATUS_LIMITS:
            result[key] = campaign_status_options(key, rows)[0]
            continue
        values = _unique_strings(groups.get(key, ()))
        if key in FIXED_GROUPS:
            canonical = {value.casefold(): value for value in fallback}
            values = [canonical[value.casefold()] for value in values if value.casefold() in canonical]
            if key not in ("conversion_dimensions", "conversion_periods"):
                values = _unique_strings([*values, *fallback])
        if key == "pipeline_stages":
            canonical = {value.casefold(): value for value in fallback}
            values = _unique_strings([*(canonical.get(value.casefold(), value) for value in values), *fallback])
        result[key] = values or fallback
    return result


def seed_growth_lookups(actor, database="default"):
    """Create missing active groups and preserve existing rows and their values."""
    connection = connections[database]
    with transaction.atomic(using=database):
        if connection.vendor == "postgresql":
            table = connection.ops.quote_name(Userlookup._meta.db_table)
            with connection.cursor() as cursor:
                cursor.execute(f"LOCK TABLE {table} IN SHARE ROW EXCLUSIVE MODE")
        rows = Userlookup.objects.using(database)
        keys = _key_by_name()
        existing = {
            keys.get(_normalize_name(name))
            for name in rows.filter(Is_Deleted=False).values_list("Lookupname", flat=True)
        }
        identifiers = rows.values_list("Lookupid", flat=True)
        maximum = max((int(value[3:]) for value in identifiers if value.startswith("LOO") and value[3:].isdigit()), default=0)
        defaults = _defaults(database)
        created, skipped = [], []
        for key, aliases in GROUP_NAMES.items():
            name = aliases[0]
            if key in existing:
                skipped.append(name)
                continue
            maximum += 1
            values = defaults[key]
            rows.create(
                Lookupid=f"LOO{maximum:09d}",
                Lookupname=name,
                Values=values,
                Defaultvalue=values[0] if values else "",
                Purpose="Growth workspace lookup",
                Created_By_id=actor.pk,
                Updated_By_id=actor.pk,
            )
            created.append(name)
        return {"created": created, "skipped": skipped}
