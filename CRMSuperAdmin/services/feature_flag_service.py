"""Service layer for Global Feature Flags (tenant-wise targeting, overrides, rules, and evaluation)."""

import hashlib
import logging

from django.db.models import Q
from django.utils import timezone

from CRMSuperAdmin.models import (
    GlobalFeatureFlag,
    GlobalFeatureFlagAuditLog,
    GlobalFeatureFlagTenantOverride,
)

logger = logging.getLogger(__name__)

DEFAULT_CATEGORIES = [
    "AI / Analytics",
    "CRM",
    "Billing & Subscriptions",
    "Security & Compliance",
    "Workflow & Automation",
    "Integrations",
    "UI & Experience",
    "General",
]

DEFAULT_ENVIRONMENTS = ["Production", "UAT", "Staging", "Development"]


def resolve_tenant_from_params(params):
    """Resolve TenantLifecycleProfile from Tenant_Id, tenant_id, tenant_code, tenant, Tenant_Name, or domain."""
    from tenant_management.models import TenantLifecycleProfile

    if not params:
        return None, None

    raw_id = params.get("Tenant_Id") if params.get("Tenant_Id") not in (None, "") else params.get("tenant_id")
    raw_code = (
        params.get("tenant_code")
        or params.get("Tenant_Code")
        or params.get("tenant")
        or params.get("Tenant_Name")
        or params.get("domain")
        or ""
    )
    raw_code = str(raw_code).strip()

    qs = TenantLifecycleProfile.objects.all()
    if raw_id not in (None, ""):
        raw_str = str(raw_id).strip()
        if raw_str.lower() in ("all", "global"):
            return None, None
        if raw_str.isdigit():
            t = qs.filter(id=int(raw_str)).first()
            return t, (t.id if t else int(raw_str))
        raw_code = raw_str

    if raw_code and raw_code.lower() not in ("all", "global"):
        t = (
            qs.filter(tenant_code__iexact=raw_code).first()
            or qs.filter(subdomain__iexact=raw_code).first()
            or qs.filter(tenant_name__iexact=raw_code).first()
        )
        if t:
            return t, t.id
    return None, None


def snapshot_feature_flag(flag):
    """Return a JSON-safe snapshot of a GlobalFeatureFlag for audit logging."""
    return {
        "id": flag.id,
        "Flag_Id": flag.Flag_Id,
        "Tenant_Id": flag.Tenant_Id,
        "Flag_Name": flag.Flag_Name,
        "Display_Name": flag.Display_Name,
        "Flag_Key": flag.Flag_Key,
        "Category": flag.Category,
        "Flag_Type": flag.Flag_Type,
        "Default_Status": bool(flag.Default_Status),
        "Default_Value": flag.Default_Value,
        "Environments": flag.Environments or [],
        "Rollout_Strategy": flag.Rollout_Strategy,
        "Rollout_Percentage": flag.Rollout_Percentage,
        "Allow_Tenant_Override": bool(flag.Allow_Tenant_Override),
        "Is_Time_Bound": bool(flag.Is_Time_Bound),
        "Status": flag.Status,
        "Is_Draft": bool(flag.Is_Draft),
        "Is_Active": bool(flag.Is_Active),
    }


def record_feature_flag_audit(flag, action, old_data, new_data, user=None, tenant_id=None, remarks=""):
    """Write an audit entry when Audit_Log_Changes is enabled."""
    if not getattr(flag, "Audit_Log_Changes", True):
        return None
    return GlobalFeatureFlagAuditLog.objects.create(
        Feature_Flag=flag,
        Tenant_Id=tenant_id if tenant_id is not None else flag.Tenant_Id,
        Action=action,
        Old_Data=old_data or {},
        New_Data=new_data or {},
        Remarks=remarks or "",
        Changed_By=user if getattr(user, "is_authenticated", False) else None,
        Changed_At=timezone.now(),
    )


def filter_feature_flags_qs(params):
    """Build tenant-aware, filtered GlobalFeatureFlag queryset."""
    params = params or {}
    qs = (
        GlobalFeatureFlag.objects.filter(Is_Deleted=False)
        .prefetch_related("Products", "Modules", "Target_Plans", "Dependent_Flags", "tenant_overrides")
        .order_by("-id")
    )

    tenant_obj, tenant_id = resolve_tenant_from_params(params)
    scope = str(params.get("scope") or params.get("Scope") or "").strip().lower()
    tenant_only = str(params.get("tenant_only") or "").strip().lower() in ("true", "1", "yes")

    if scope == "global":
        qs = qs.filter(Tenant_Id__isnull=True)
    elif scope == "tenant" or tenant_only:
        if tenant_id is not None:
            qs = qs.filter(Tenant_Id=tenant_id)
        else:
            qs = qs.filter(Tenant_Id__isnull=False)
    elif tenant_id is not None:
        qs = qs.filter(Q(Tenant_Id=tenant_id) | Q(Tenant_Id__isnull=True))

    if params.get("Flag_Name"):
        qs = qs.filter(Flag_Name__icontains=str(params.get("Flag_Name")).strip())
    if params.get("Display_Name"):
        qs = qs.filter(Display_Name__icontains=str(params.get("Display_Name")).strip())
    if params.get("Flag_Key") or params.get("Key_Code"):
        key_val = params.get("Flag_Key") or params.get("Key_Code")
        qs = qs.filter(Flag_Key__icontains=str(key_val).strip())
    if params.get("Flag_Id"):
        qs = qs.filter(Flag_Id__icontains=str(params.get("Flag_Id")).strip())

    cat = str(params.get("Category") or "").strip()
    if cat and cat.lower() not in ("all", "all categories"):
        qs = qs.filter(Category__iexact=cat)

    ftype = str(params.get("Flag_Type") or "").strip().lower()
    if ftype and ftype not in ("all", "all types"):
        qs = qs.filter(Flag_Type__iexact=ftype)

    strategy = str(params.get("Rollout_Strategy") or "").strip().lower()
    if strategy and strategy not in ("all", "all strategies"):
        qs = qs.filter(Rollout_Strategy__iexact=strategy)

    st = str(params.get("Status") or "").strip()
    if st and st.lower() not in ("all", "all status"):
        qs = qs.filter(Status__iexact=st)

    if "Is_Active" in params and params.get("Is_Active") is not None and params.get("Is_Active") != "":
        raw_act = params.get("Is_Active")
        act_bool = raw_act if isinstance(raw_act, bool) else str(raw_act).strip().lower() in ("true", "1", "yes")
        qs = qs.filter(Is_Active=act_bool)

    if "Is_Draft" in params and params.get("Is_Draft") is not None and params.get("Is_Draft") != "":
        raw_dr = params.get("Is_Draft")
        dr_bool = raw_dr if isinstance(raw_dr, bool) else str(raw_dr).strip().lower() in ("true", "1", "yes")
        qs = qs.filter(Is_Draft=dr_bool)

    if params.get("Organization_Id"):
        qs = qs.filter(Organization_Id_id=params.get("Organization_Id"))
    if params.get("Created_By"):
        qs = qs.filter(Created_By_id=params.get("Created_By"))

    prod = params.get("Product") or params.get("Product_Id")
    if prod and str(prod).lower() not in ("all", "all products"):
        if str(prod).isdigit():
            qs = qs.filter(Products__id=int(prod)).distinct()
        else:
            qs = qs.filter(
                Q(Products__Product_Name__icontains=str(prod).strip())
                | Q(Products__Product_Code__icontains=str(prod).strip())
            ).distinct()

    mod = params.get("Module") or params.get("Module_Id")
    if mod and str(mod).lower() not in ("all", "all modules"):
        if str(mod).isdigit():
            qs = qs.filter(Modules__id=int(mod)).distinct()
        else:
            qs = qs.filter(
                Q(Modules__Module_name__icontains=str(mod).strip())
                | Q(Modules__Module_Code__icontains=str(mod).strip())
            ).distinct()

    if params.get("fromdate") and params.get("todate"):
        qs = qs.filter(Created_Date__date__range=[params.get("fromdate"), params.get("todate")])

    search = str(params.get("search") or "").strip()
    if search:
        qs = qs.filter(
            Q(Flag_Name__icontains=search)
            | Q(Display_Name__icontains=search)
            | Q(Flag_Key__icontains=search)
            | Q(Flag_Id__icontains=search)
            | Q(Description__icontains=search)
            | Q(Category__icontains=search)
        )

    env = str(params.get("Environment") or "").strip()
    if env and env.lower() not in ("all", "all environments"):
        matching_ids = [
            f.id for f in qs if not f.Environments or any(str(e).lower() == env.lower() for e in f.Environments)
        ]
        qs = qs.filter(id__in=matching_ids)

    return qs, tenant_obj, tenant_id


def _percentage_bucket(flag_key, tenant_identifier):
    digest = hashlib.sha256(f"{flag_key}:{tenant_identifier}".encode("utf-8")).hexdigest()
    return int(digest[:8], 16) % 100


def _match_rule(rule, context):
    if not isinstance(rule, dict) or rule.get("active") is False:
        return False
    attr = rule.get("attribute")
    op = str(rule.get("operator") or "eq").strip().lower()
    expected = rule.get("value")
    actual = context.get(attr) if attr else None
    if op in ("eq", "equals", "=="):
        return str(actual).lower() == str(expected).lower()
    if op in ("neq", "not_equals", "!="):
        return str(actual).lower() != str(expected).lower()
    if op == "in" and isinstance(expected, (list, tuple)):
        return str(actual).lower() in [str(v).lower() for v in expected]
    if op == "contains":
        return str(expected).lower() in str(actual or "").lower()
    try:
        if op in ("gt", ">"):
            return float(actual) > float(expected)
        if op in ("gte", ">="):
            return float(actual) >= float(expected)
        if op in ("lt", "<"):
            return float(actual) < float(expected)
        if op in ("lte", "<="):
            return float(actual) <= float(expected)
    except (TypeError, ValueError):
        return False
    return False


def evaluate_flag_for_tenant(flag, *, tenant=None, tenant_id=None, environment="Production", plan_id=None, context=None, _visited=None):
    """Evaluate effective enabled state and value for a flag under a specific tenant and environment."""
    _visited = set(_visited or set())
    context = dict(context or {})
    resolved_tid = tenant.id if tenant else tenant_id
    if tenant and "plan" not in context:
        context["plan"] = tenant.plan_name
    if tenant and "tenant_code" not in context:
        context["tenant_code"] = tenant.tenant_code

    base_out = {
        "id": flag.id,
        "Flag_Id": flag.Flag_Id,
        "Flag_Key": flag.Flag_Key,
        "Flag_Name": flag.Flag_Name,
        "Display_Name": flag.Display_Name,
        "Flag_Type": flag.Flag_Type,
        "Category": flag.Category,
        "Can_Override": bool(flag.Allow_Tenant_Override and flag.Tenant_Id is None),
        "Has_Tenant_Override": False,
        "Tenant_Override": None,
    }

    if flag.Is_Deleted or flag.Is_Draft or flag.Status != "Active" or not flag.Is_Active:
        return {**base_out, "Effective_Enabled": False, "Effective_Value": "Off", "Config_Value": flag.Config_Value or {}, "Source": "inactive_or_draft"}

    # Time-bound window check
    now = timezone.now()
    if flag.Is_Time_Bound:
        if flag.Start_Date and now < flag.Start_Date:
            return {**base_out, "Effective_Enabled": False, "Effective_Value": "Off", "Config_Value": flag.Config_Value or {}, "Source": "before_start_window"}
        if flag.End_Date and now > flag.End_Date:
            return {**base_out, "Effective_Enabled": False, "Effective_Value": "Off", "Config_Value": flag.Config_Value or {}, "Source": "expired_window"}

    # Check tenant override first (if Allow_Tenant_Override is enabled)
    override = None
    if resolved_tid is not None and flag.Allow_Tenant_Override:
        override = flag.tenant_overrides.filter(Tenant_Id=resolved_tid, Is_Deleted=False, Is_Active=True).first()

    # Environment check
    active_envs = (override.Environments if (override and override.Environments) else flag.Environments) or []
    if active_envs and environment:
        if not any(str(e).strip().lower() == str(environment).strip().lower() for e in active_envs):
            return {**base_out, "Effective_Enabled": False, "Effective_Value": "Off", "Config_Value": flag.Config_Value or {}, "Source": "environment_excluded"}

    # Dependencies check
    if flag.id not in _visited:
        _visited.add(flag.id)
        for dep in flag.Dependent_Flags.filter(Is_Deleted=False):
            dep_eval = evaluate_flag_for_tenant(
                dep,
                tenant=tenant,
                tenant_id=resolved_tid,
                environment=environment,
                plan_id=plan_id,
                context=context,
                _visited=_visited,
            )
            if not dep_eval["Effective_Enabled"]:
                return {**base_out, "Effective_Enabled": False, "Effective_Value": "Off", "Config_Value": flag.Config_Value or {}, "Source": f"blocked_by_dependency:{dep.Flag_Key}"}

    if override:
        eff_enabled = bool(override.Is_Enabled)
        eff_val = override.Override_Value or ("On" if eff_enabled else "Off")
        eff_cfg = override.Config_Value if override.Config_Value else (flag.Config_Value or {})
        return {
            **base_out,
            "Effective_Enabled": eff_enabled,
            "Effective_Value": eff_val,
            "Config_Value": eff_cfg,
            "Has_Tenant_Override": True,
            "Tenant_Override": {
                "id": override.id,
                "Tenant_Id": override.Tenant_Id,
                "Is_Enabled": override.Is_Enabled,
                "Override_Value": override.Override_Value,
                "Reason": override.Reason,
            },
            "Source": "tenant_override",
        }

    # Base enabled check
    if not flag.Default_Status:
        return {**base_out, "Effective_Enabled": False, "Effective_Value": "Off", "Config_Value": flag.Config_Value or {}, "Source": "default_disabled"}

    # Targeting & rollout evaluation (only when evaluating for a specific tenant)
    if resolved_tid is not None and flag.Tenant_Id is None:
        strategy = str(flag.Rollout_Strategy or "all_tenants").lower()
        if strategy == "selected_tenants":
            targets = [str(t).strip().lower() for t in (flag.Target_Tenants or [])]
            candidates = {str(resolved_tid).lower()}
            if tenant:
                if tenant.tenant_code:
                    candidates.add(tenant.tenant_code.strip().lower())
                if tenant.tenant_name:
                    candidates.add(tenant.tenant_name.strip().lower())
                if tenant.subdomain:
                    candidates.add(tenant.subdomain.strip().lower())
            if not (candidates & set(targets)):
                return {**base_out, "Effective_Enabled": False, "Effective_Value": "Off", "Config_Value": flag.Config_Value or {}, "Source": "not_in_selected_tenants"}
        elif strategy == "by_plan":
            plan_ids = set(flag.Target_Plans.values_list("id", flat=True))
            plan_names = {str(p).strip().lower() for p in (flag.Target_Plan_Names or [])}
            matched_plan = bool(plan_id and int(plan_id) in plan_ids)
            if not matched_plan and tenant and tenant.plan_name:
                matched_plan = tenant.plan_name.strip().lower() in plan_names or flag.Target_Plans.filter(Plan_Name__iexact=tenant.plan_name).exists()
            if not matched_plan:
                return {**base_out, "Effective_Enabled": False, "Effective_Value": "Off", "Config_Value": flag.Config_Value or {}, "Source": "plan_not_targeted"}
        elif strategy == "percentage":
            pct = int(flag.Rollout_Percentage or 0)
            if pct <= 0 or _percentage_bucket(flag.Flag_Key, resolved_tid) >= pct:
                return {**base_out, "Effective_Enabled": False, "Effective_Value": "Off", "Config_Value": flag.Config_Value or {}, "Source": "percentage_rollout_excluded"}

    # Rules & conditions evaluation
    for rule in (flag.Rules_Config or []):
        if _match_rule(rule, context):
            serve_val = rule.get("serve_value")
            if serve_val is not None:
                enabled_rule = str(serve_val).strip().lower() not in ("off", "false", "0", "disabled")
                return {
                    **base_out,
                    "Effective_Enabled": enabled_rule,
                    "Effective_Value": str(serve_val),
                    "Config_Value": flag.Config_Value or {},
                    "Source": f"rule:{rule.get('name') or 'matched'}",
                }

    return {
        **base_out,
        "Effective_Enabled": True,
        "Effective_Value": flag.Default_Value or "On",
        "Config_Value": flag.Config_Value or {},
        "Source": "tenant_flag" if flag.Tenant_Id is not None else "global",
    }


def evaluate_all_flags_for_tenant(tenant, *, tenant_id=None, environment="Production", plan_id=None, context=None):
    """Evaluate all non-deleted flags applicable to a tenant."""
    resolved_tid = tenant.id if tenant else tenant_id
    qs = GlobalFeatureFlag.objects.filter(Is_Deleted=False).prefetch_related(
        "Target_Plans", "Dependent_Flags", "tenant_overrides"
    )
    if resolved_tid is not None:
        qs = qs.filter(Q(Tenant_Id=resolved_tid) | Q(Tenant_Id__isnull=True))
    else:
        qs = qs.filter(Tenant_Id__isnull=True)

    return [
        evaluate_flag_for_tenant(
            flag,
            tenant=tenant,
            tenant_id=resolved_tid,
            environment=environment,
            plan_id=plan_id,
            context=context,
        )
        for flag in qs.order_by("-id")
    ]
