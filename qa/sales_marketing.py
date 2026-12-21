"""Run with python -m qa.sales_marketing from the repository root. No configured DB is used."""
import csv
import io
import json
import os
from unittest.mock import patch


def main(test_database=None):
    os.environ["DJANGO_SETTINGS_MODULE"] = "CRM.settings"
    import django
    from django.conf import settings

    settings.DATABASES = {"default": test_database or {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
    settings.CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
    settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
    settings.ALLOWED_HOSTS = ["testserver"]
    django.setup()

    from django.apps import apps
    from django.contrib.auth import get_user_model
    from django.contrib.auth.models import Group, Permission
    from django.db import connection, transaction
    from django.urls import resolve
    from rest_framework.test import APIRequestFactory, force_authenticate
    from CRMSuperAdmin.models import (
        Campaign, Deal, DemoRequest, Leads, PartnerRecruitmentApplication,
        PartnerRecruitmentCampaign, ReferralTracking,
    )
    from partneracademy.models import Certificate

    # Create only the schema needed for the view tests, including FK dependencies.
    models = [Leads, DemoRequest, Campaign, ReferralTracking, Deal, PartnerRecruitmentCampaign]
    roots = [Permission, Group, get_user_model(), Certificate, *models, PartnerRecruitmentApplication]
    roots.extend(m for m in apps.get_models() if m._meta.db_table in {"Userlookup", "Account"})
    seen = set()
    with connection.schema_editor() as editor:
        def create(model):
            if model in seen:
                return
            seen.add(model)
            for field in [*model._meta.local_fields, *model._meta.local_many_to_many]:
                if field.is_relation:
                    create(field.related_model)
            editor.create_model(model)

        for model in roots:
            create(model)

    mail = patch("CRMSuperAdmin.views.send_deal_created_mail")
    mail.start()
    org = Campaign._meta.get_field("Organization_Id").related_model
    for pk in (1, 2):
        org.objects.create(pk=pk, Organization_Name=f"QA {pk}", DateFormat="YYYY-MM-DD", Currencies="INR")
    admin = get_user_model().objects.create(username="qa", UserType="SuperAdmin", is_superuser=True, Organization_Id=1)
    admin.password = "synthetic-qa-marker"
    admin.save(update_fields=["password"])
    other = get_user_model().objects.create(username="other", UserType="User", Organization_Id=2)
    factory = APIRequestFactory()
    failures = []
    checks = 0

    def check(label, actual, expected):
        nonlocal checks
        checks += 1
        if actual not in expected:
            failures.append(label)
            print(f"FAIL {label} | expected {expected}, received {actual!r}")

    def call(route, method="get", data=None, user=admin):
        path = route if route.startswith("/demo/") else f"/demo/superadmin/{route}/"
        match = resolve(path)
        if method == "delete":
            request = factory.delete(path + "?id=" + str(data["id"]))
        else:
            request = getattr(factory, method)(path, data or {}, format="json")
        if user:
            force_authenticate(request, user=user)
        response = match.func(request, **match.kwargs)
        if response.streaming:
            result = b"".join(response.streaming_content)
        elif hasattr(response, "data"):
            result = response.data
        elif "json" in response["Content-Type"]:
            result = json.loads(response.content)
        else:
            result = response.content
        return response.status_code, result

    from CRMSuperAdmin.models import ProductMaster
    product = ProductMaster.objects.create(Product_Name="QA Product", Status="Active", Organization_Id_id=1)
    payloads = {
        "Leads": dict(LeadFirstName="QA", LeadLastName="Sample", CompanyName="Sample Ltd"),
        "DemoRequest": dict(
            Company_Name="Sample Ltd", Contact_Name="QA", Contact_Email="qa@example.org",
            Phone_Number="1234567890", Request_Source="Website", Demo_Mode="Online",
            Preferred_Demo_Date="2030-02-10", Preferred_Time_Slot="10:00",
        ),
        "Campaign": dict(
            Campaign_Name="Sample", Objective="Sales", Target_Audience="SMB",
            Start_Date="2026-01-01", End_Date="2030-02-20", Channels=["Email"],
        ),
        "ReferralTracking": dict(
            Referrer_Type="Other", Referrer_Name="Sample", Referred_Name="QA",
            Referred_Company="Sample Ltd", Referred_Email="qa@example.org", Referred_Phone="1234567890",
            Product_Id=product.pk, Referred_Date="2026-01-01", Status="Submitted",
        ),
        "Deal": dict(Deal_Name="Sample", Account_Name="Sample Ltd", Amount=100, Deal_Stage="Open"),
        "PartnerRecruitmentCampaign": dict(Campaign_Name="Sample", Status="Running"),
    }
    ids = {}
    for name, payload in payloads.items():
        if name != "PartnerRecruitmentCampaign":
            payload["Organization_Id"] = 1
        code, result = call(name + "CRUD", "post", payload)
        check(name + " create", code, [201])
        if code != 201:
            raise RuntimeError(f"Fixture creation failed for {name}: {result}")
        ids[name] = result["id"]

    def smoke(route, method="get", data=None):
        code, result = call(route, method, data)
        check(route, code, [200])
        check(route + " anonymous", call(route, method, data, None)[0], [401, 403])
        if route.endswith("Export"):
            check(route + " content", isinstance(result, bytes) and len(result) > 0, [True])
        return result

    totals = {
        "Leads": ("total_leads", 1), "DemoRequest": ("total_requests", 1),
        "Campaign": ("total_campaigns", 1), "ReferralTracking": ("total_referrals", 1),
        "Deal": ("total_pipeline_value", 100), "PartnerRecruitmentCampaign": ("total_signups", 0),
    }
    for name, pk in ids.items():
        route = name + "CRUD"
        key = {"id": pk}
        listing = name + ("ListWithPagination" if name == "Deal" else "ListwithPagination")
        page = smoke(listing)
        check(name + " page count", page.get("count"), [1])
        all_rows = smoke(name + "ListWithoutPagination")
        for label, response in [("page", page), ("all", all_rows), ("detail", call(route, data=key)[1])]:
            check(name + " " + label + " excludes account credential fields",
                  "synthetic-qa-marker" in str(response), [False])
        check(name + " search", smoke(name + "Search", data={"search": "ZZZnomatch"}).get("count"), [0])
        smoke(name + "Filter", "post")
        dashboard = smoke(name + "KPI")
        metric, expected = totals[name]
        check(name + " KPI reconciliation", dashboard.get("kpis", dashboard).get(metric), [expected])
        exported = smoke(name + "Export")
        rows = list(csv.reader(io.StringIO(exported.decode("utf-8-sig"))))
        check(name + " CSV record count", len(rows) - 1, [1])
        check(name + " CSV column alignment", len(rows[-1]), [len(rows[0])])
        check(name + " CSV fixture", any("Sample" in v for v in rows[-1]), [True])
        check(name + " detail", call(route, data=key)[0], [200])
        check(name + " anonymous detail", call(route, data=key, user=None)[0], [401, 403])
        check(name + " invalid id", call(route, data={"id": "bad"})[0], [400, 404])
        if name in ("Leads", "DemoRequest", "Campaign", "ReferralTracking"):
            empty = call(name + "KPI", data={"search": "ZZZnomatch"})[1]
            check(name + " unmatched search total", empty.get(metric), [0])
            check(name + " other organization KPI", call(name + "KPI", user=other)[1].get(metric), [0])
            check(name + " other organization search",
                  call(name + "Search", data={"search": "Sample"}, user=other)[1].get("count"), [0])
            check(name + " other organization filter",
                  call(name + "Filter", "post", {"Organization_Id": 1}, other)[1].get("count"), [0])
            check(name + " other organization export",
                  len(list(csv.reader(io.StringIO(call(name + "Export", user=other)[1].decode("utf-8-sig"))))), [1])
            with transaction.atomic():
                check(name + " other organization edit", call(route, "patch", key, other)[0], [403, 404])
                check(name + " other organization delete", call(route, "delete", key, other)[0], [403, 404])
                if name == "ReferralTracking":
                    check(name + " foreign product", call(route, "post", payloads[name], other)[0], [400])
                    transaction.set_rollback(True)
                else:
                    code, created = call(route, "post", payloads[name], other)
                    check(name + " server sets organization", (code, created.get("Organization_Id")), [(201, 2)])
                transaction.set_rollback(True)
        code, result = call(listing, user=other)
        check(name + " other organization list", code in (403, 404) or
              (code == 200 and result.get("count") == 0), [True])
        check(name + " other organization detail", call(route, data=key, user=other)[0], [403, 404])
        with transaction.atomic():
            check(name + " empty create", call(route, "post")[0], [400])
            field = "Referrer_Name" if name == "ReferralTracking" else next(iter(payloads[name]))
            check(name + " update", call(route, "patch", {**key, field: "Edited"})[0], [200])
            check(name + " persistence", call(route, data=key)[1].get(field), ["Edited"])
            check(name + " delete", call(route, "delete", key)[0], [200, 204])
            check(name + " deleted hidden", call(route, data=key)[0], [400, 404])
            transaction.set_rollback(True)

    with transaction.atomic():
        referral = payloads["ReferralTracking"]
        from partner.models import Partner
        from CRMSuperAdmin.models import Account
        partner = Partner.objects.create(Trade_Name="QA Partner", Organization_Id_id=1)
        account = Account.objects.create(Organization_Name="QA Customer", Organization_Id_id=1)
        lists = {
            "Partner": "/demo/partner/PartnerWithoutPagination/",
            "Customer": "/demo/superadmin/CustomerAccountListWithoutPagination/",
            "Employee": "/demo/useradmin/UsersList/",
            "Product": "/demo/superadmin/ProductMasterListWithoutPagination/",
        }
        def choices(source, user=admin):
            return call(lists[source], data={"purpose": "referral"}, user=user)

        for source, obj in (("Partner", partner), ("Customer", account), ("Employee", admin), ("Product", product)):
            check("ReferralTracking anonymous " + source, choices(source, None)[0], [401, 403])
            code, opts = choices(source)
            check("ReferralTracking " + source + " list", code, [200])
            check("ReferralTracking " + source + " minimal fields", all(set(o) == {"id", "label"} for o in opts), [True])
            check("ReferralTracking " + source + " visible", obj.pk in [o["id"] for o in opts], [True])
            foreign = choices(source, other)[1]
            check("ReferralTracking " + source + " hidden", obj.pk in [o["id"] for o in foreign], [False])
            if source == "Product":
                continue
            body = dict(referral, Referrer_Type=source, Referrer_Id=obj.pk, Organization_Id=2)
            code, created = call("ReferralTrackingCRUD", "post", body)
            check("ReferralTracking " + source + " linked", code, [201])
            if code == 201:
                detail = call("ReferralTrackingCRUD", data={"id":created["id"]})[1]
                check("ReferralTracking " + source + " stored ID", detail["Referrer_Id"], [obj.pk])
                check("ReferralTracking " + source + " canonical name", detail["Referrer_Name"], [next(o["label"] for o in opts if o["id"]==obj.pk)])
                check("ReferralTracking " + source + " owner", detail["Organization_Id"], [1])
                check("ReferralTracking " + source + " no nested credentials", "synthetic-qa-marker" in str(detail), [False])
        draft = ProductMaster.objects.create(Product_Name="Draft", Status="Draft", Organization_Id_id=1)
        shared = ProductMaster.objects.create(Product_Name="Shared", Status=None, Is_Active=True)
        products = choices("Product")[1]
        check("ReferralTracking product flags", {p["id"] for p in products}, [{product.pk, shared.pk}])
        check("ReferralTracking reject draft", call("ReferralTrackingCRUD","post",dict(referral, Product_Id=draft.pk))[0], [400])
        invalid = dict(referral, Referrer_Type="Employee", Referrer_Id=other.pk)
        check("ReferralTracking foreign employee rejected", call("ReferralTrackingCRUD", "post", invalid)[0], [400])
        check("ReferralTracking changed source requires selection", call("ReferralTrackingCRUD","patch",dict(id=ids["ReferralTracking"], Referrer_Type="Partner"))[0], [400])
        route = "ReferralTrackingCRUD"
        for field in ("Referred_Company", "Referred_Name", "Referrer_Name", "Referrer_Type",
                      "Product_Id", "Referred_Date", "Status", "Referred_Email", "Referred_Phone"):
            missing = {k: v for k, v in referral.items() if k != field}
            check("ReferralTracking missing " + field, call(route, "post", missing)[0], [400])
        key = {"id": ids["ReferralTracking"]}
        for field in ("Referred_Email", "Referred_Phone"):
            check("ReferralTracking clear " + field, call(route, "patch", {**key, field: None})[0], [400])
        check("ReferralTracking blank company", call(route, "patch", dict(key, Referred_Company="  "))[0], [400])
        paid = dict(key, Status="Converted", Reward_Amount=500, Payout_Date="2026-01-02")
        check("ReferralTracking valid payout", call(route, "patch", paid)[0], [200])
        transaction.set_rollback(True)

    for route in ["DealPipeline", "LeadsCharts", "ReferralTrackingDashboard"]:
        smoke(route)
    smoke("PartnerRecruitmentCampaignApplicants", data={"id": ids["PartnerRecruitmentCampaign"]})
    analytics = {suffix: smoke("ConversionAnalytics" + suffix)
                 for suffix in ["Overview", "Comparison", "Trend", "Breakdown", "Export"]}
    cards = {c["key"]: c["value"] for c in analytics["Overview"]["cards"]}
    for key in ("leads", "demos"):
        check(key + " overview", cards.get(key), [1])
        check(key + " comparison current", analytics["Comparison"]["metrics"][key]["current"], [1])
        check(key + " comparison prior", analytics["Comparison"]["metrics"][key]["previous"], [0])
        check(key + " breakdown sum", sum(r[key] for r in analytics["Breakdown"]["results"]), [1])
    check("monthly lead total", sum(r["leads"] for r in analytics["Trend"]["series"]), [1])
    check("customer conversion count", cards.get("converted_customers"), [0])

    for name, invalid in [
        ("Leads", {"EmailId": "invalid"}), ("Deal", {"Amount": -100}),
        ("Deal", {"Deal_Probablity": "150%"}), ("Campaign", {"Budget": -1}),
        ("ReferralTracking", {"Payout_Date": "2026-12-01"}), ("Campaign", {"End_Date": "2025-01-01"}),
        ("DemoRequest", {"Contact_Email": "invalid"}), ("PartnerRecruitmentCampaign", {"Reach": -1}),
    ]:
        with transaction.atomic():
            code, _ = call(name + "CRUD", "post", {**payloads[name], **invalid})
            check(f"{name} invalid {invalid}", code, [400])
            transaction.set_rollback(True)

    lead = "Leads/" + str(ids["Leads"]) + "/"
    for action, body, repeat in [
        ("ScheduleDemo", payloads["DemoRequest"], 200),
        ("ConvertDeal", {"Deal_Name": "Converted", "Deal_Stage": "Qualified"}, 409),
    ]:
        check(action, call(lead + action, "post", body)[0], [201])
        check(action + " repeat", call(lead + action, "post", body)[0], [repeat])

    for resource, name in [("leads", "Leads"), ("demo-requests", "DemoRequest"), ("deals", "Deal")]:
        route = "GrowthBulkAssign/" + resource
        body = {"ids": [ids[name]], "assignee_id": admin.pk}
        check(resource + " unprivileged assignment", call(route, "post", body, other)[0], [403])
        mixed = {**body, "ids": [ids[name], 999999]}
        model, field = {"Leads": (Leads, "Lead_Owner_Id_id"), "DemoRequest": (DemoRequest, "Assigned_Specialist_id"),
                        "Deal": (Deal, "Deal_Owner_Id_id")}[name]
        obj = model.objects.get(pk=ids[name])
        before = getattr(obj, field)
        check(resource + " missing selection", call(route, "post", mixed)[0], [409])
        obj.refresh_from_db()
        check(resource + " rejected assignment unchanged", getattr(obj, field), [before])
        check(resource + " assignment", call(route, "post", body)[1].get("updated_count"), [1])
        obj.refresh_from_db()
        check(resource + " persisted assignment", getattr(obj, field), [admin.pk])

    print(f"{checks} checks, {checks - len(failures)} passed, {len(failures)} failed")
    mail.stop()
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
