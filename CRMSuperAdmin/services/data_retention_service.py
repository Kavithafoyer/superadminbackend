"""Service layer for Data Retention Policies (tenant-wise scoping, overrides, lifecycle, and evaluation)."""

from django.db.models import Q
from django.utils import timezone

from CRMSuperAdmin.models import DataRetentionPolicy, DataRetentionPolicyAuditLog
from CRMSuperAdmin.services.feature_flag_service import resolve_tenant_from_params

DEFAULT_MODULES = ["Platform", "Education", "People (HRMS)", "CRM", "IT"]
DEFAULT_DATA_TYPES = ["General", "Student", "Documents", "Employee", "Payroll", "Leads & Activities", "Projects", "Logs"]
DEFAULT_SCOPE_ITEMS = [
    {"key": "student_master", "label": "Student Master (Profile, Enrollment, Status)"},
    {"key": "academic_records", "label": "Academic Records (Marks, Results, Grade)"},
    {"key": "attendance_records", "label": "Attendance Records"},
    {"key": "fees_payments", "label": "Fees & Payments"},
    {"key": "communication_activity_logs", "label": "Communication & Activity Logs"},
]


def snapshot_retention_policy(policy):
    """Return JSON-safe snapshot of DataRetentionPolicy for audit logging."""
    return {
        "id": policy.id,
        "Policy_Id": policy.Policy_Id,
        "Tenant_Id": policy.Tenant_Id,
        "Parent_Policy_Id": policy.Parent_Policy_id,
        "Policy_Name": policy.Policy_Name,
        "Module_Name": policy.Module_Name,
        "Data_Type": policy.Data_Type,
        "Scope_Items": policy.Scope_Items or [],
        "Retention_Period": policy.Retention_Period,
        "Retention_Unit": policy.Retention_Unit,
        "Retention_Days": policy.Retention_Days,
        "Keep_Backup_After_Deletion": bool(policy.Keep_Backup_After_Deletion),
        "Backup_Period_Days": policy.Backup_Period_Days,
        "Post_Action": policy.Post_Action,
        "Allow_Tenant_Override": bool(policy.Allow_Tenant_Override),
        "Status": policy.Status,
        "Is_Draft": bool(policy.Is_Draft),
        "Is_Active": bool(policy.Is_Active),
    }


def record_retention_audit(policy, action, old_data, new_data, user=None, tenant_id=None, remarks=""):
    """Persist an audit log entry for a retention policy change."""
    return DataRetentionPolicyAuditLog.objects.create(
        Retention_Policy=policy,
        Tenant_Id=tenant_id if tenant_id is not None else policy.Tenant_Id,
        Action=action,
        Old_Data=old_data or {},
        New_Data=new_data or {},
        Remarks=remarks or "",
        Changed_By=user if getattr(user, "is_authenticated", False) else None,
        Changed_At=timezone.now(),
    )


def filter_retention_policies_qs(params):
    """Build tenant-aware, filtered DataRetentionPolicy queryset."""
    params = params or {}
    qs = DataRetentionPolicy.objects.filter(Is_Deleted=False).order_by("-id")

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

    if params.get("Policy_Name"):
        qs = qs.filter(Policy_Name__icontains=str(params.get("Policy_Name")).strip())
    if params.get("Policy_Id"):
        qs = qs.filter(Policy_Id__icontains=str(params.get("Policy_Id")).strip())

    mod = str(params.get("Module") or params.get("Module_Name") or "").strip()
    if mod and mod.lower() not in ("all", "all modules"):
        qs = qs.filter(Module_Name__iexact=mod)

    dtype = str(params.get("Data_Type") or "").strip()
    if dtype and dtype.lower() not in ("all", "all types"):
        qs = qs.filter(Data_Type__iexact=dtype)

    post_action = str(params.get("Post_Action") or "").strip()
    if post_action and post_action.lower() not in ("all", "all actions"):
        qs = qs.filter(Post_Action__iexact=post_action)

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

    if params.get("fromdate") and params.get("todate"):
        qs = qs.filter(Created_Date__date__range=[params.get("fromdate"), params.get("todate")])

    search = str(params.get("search") or "").strip()
    if search:
        qs = qs.filter(
            Q(Policy_Name__icontains=search)
            | Q(Module_Name__icontains=search)
            | Q(Data_Type__icontains=search)
            | Q(Policy_Id__icontains=search)
            | Q(Description__icontains=search)
        )

    return qs, tenant_obj, tenant_id


def resolve_effective_policies_for_tenant(tenant=None, *, tenant_id=None, module_name=None, active_only=True):
    """Merge Global defaults (Tenant_Id=None) with Tenant overrides (Tenant_Id=tenant.id)."""
    resolved_tid = tenant.id if tenant else tenant_id
    qs = DataRetentionPolicy.objects.filter(Is_Deleted=False)
    if active_only:
        qs = qs.filter(Is_Active=True, Is_Draft=False, Status="Active")
    if module_name and str(module_name).lower() not in ("all", "all modules"):
        qs = qs.filter(Module_Name__iexact=str(module_name).strip())

    if resolved_tid is None:
        return list(qs.filter(Tenant_Id__isnull=True).order_by("-id"))

    rows = list(qs.filter(Q(Tenant_Id=resolved_tid) | Q(Tenant_Id__isnull=True)).order_by("-id"))
    global_rows = [r for r in rows if r.Tenant_Id is None]
    tenant_rows = [r for r in rows if r.Tenant_Id == resolved_tid]

    overridden_parent_ids = {r.Parent_Policy_id for r in tenant_rows if r.Parent_Policy_id}
    overridden_keys = {(str(r.Module_Name or "").lower(), str(r.Data_Type or "").lower()) for r in tenant_rows}

    merged = list(tenant_rows)
    for g in global_rows:
        g_key = (str(g.Module_Name or "").lower(), str(g.Data_Type or "").lower())
        if g.id in overridden_parent_ids or g_key in overridden_keys:
            continue
        merged.append(g)
    return merged
