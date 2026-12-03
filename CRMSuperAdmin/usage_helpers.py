from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from django.db import connection
from django.db.models import Q

from .models import Account, Instance_Creation, ProductMaster, Subscriptions


@dataclass
class UsageTenantRecord:
    """Normalized tenant record shared across SuperAdmin usage views."""

    id: int
    tenant_id: Optional[str]
    tenant_name: Optional[str]
    domain_name: Optional[str]
    customer_id: Optional[str]
    status: str
    product_id_pk: Optional[int]
    product_code: Optional[str]
    product_name: Optional[str]
    subscription: Optional[Subscriptions]
    fallback_plan_name: Optional[str] = None


def normalize_tenant_status(raw_status: Optional[str]) -> str:
    """Normalizes legacy and TenantLifecycleProfile statuses into active/inactive/suspended."""
    value = (raw_status or "").strip().lower()
    if value in ("active", "trial", "onboarding"):
        return "active"
    if value == "suspended":
        return "suspended"
    if value in ("inactive", "terminated"):
        return "inactive"
    return value or "inactive"


def has_legacy_instance_table() -> bool:
    """Returns True when the legacy Instance_CreationUserAdmin table exists."""
    return "Instance_CreationUserAdmin" in connection.introspection.table_names()


def _select_best_subscription(
    subs_by_customer: Dict[int, List[Subscriptions]],
    customer_pk: Optional[int],
    product_pk: Optional[int],
) -> Optional[Subscriptions]:
    if not customer_pk:
        return None
    candidates = subs_by_customer.get(customer_pk, [])
    if not candidates:
        return None

    if product_pk:
        exact_active = [
            s for s in candidates if s.Product_Id_id == product_pk and (s.status or "").lower() == "active"
        ]
        if exact_active:
            return exact_active[0]
        exact_any = [s for s in candidates if s.Product_Id_id == product_pk]
        return exact_any[0] if exact_any else None

    any_active = [s for s in candidates if (s.status or "").lower() == "active"]
    return any_active[0] if any_active else candidates[0]


def _usage_subscriptions():
    return Subscriptions.objects.filter(Is_Deleted=False).select_related("Product_Id", "Plan_Id").only(
        "Customer_Id", "Product_Id", "Product_Id__Product_Code", "Product_Id__Product_Name",
        "Plan_Id", "Plan_Id__Plan_Id", "Plan_Id__Plan_Name", "Plan_Name", "Subscription_Id",
        "status", "Base_Users", "Additional_users", "Basestorage_Size", "Additional_storage",
    )


def load_usage_tenant_records(
    *,
    product_code: Optional[str] = None,
    search: Optional[str] = None,
    instance_id: Optional[int] = None,
) -> List[UsageTenantRecord]:
    """
    Loads tenant records from Instance_Creation when present, or falls back cleanly to
    tenant_lifecycle_profile after migration 0006_remove_instance_creation.
    """
    table_names = set(connection.introspection.table_names())

    if "Instance_CreationUserAdmin" in table_names:
        queryset = Instance_Creation.objects.filter(Is_Deleted=False).select_related(
            "Customer_Id",
            "Product_Id",
        ).only(
            "Tenent_Id", "Customer_Name", "Domain_Name", "status", "Subscription_Id",
            "Customer_Id", "Customer_Id__Account_Id",
            "Product_Id", "Product_Id__Product_Code", "Product_Id__Product_Name",
        )
        if instance_id is not None:
            queryset = queryset.filter(id=instance_id)
        if product_code:
            queryset = queryset.filter(
                Q(Product_Id__Product_Code=product_code)
                | Q(
                    Product_Id__isnull=True,
                    Subscription_Id__Product_Id__Product_Code=product_code,
                )
            )
        if search:
            queryset = queryset.filter(
                Q(Customer_Name__icontains=search) | Q(Domain_Name__icontains=search)
            )

        instances = list(queryset)
        sub_ids = [inst.Subscription_Id_id for inst in instances if inst.Subscription_Id_id]
        subs = _usage_subscriptions().filter(id__in=sub_ids)
        sub_map = {sub.id: sub for sub in subs}

        records: List[UsageTenantRecord] = []
        for inst in instances:
            sub = sub_map.get(inst.Subscription_Id_id)
            prod = inst.Product_Id or (sub.Product_Id if sub else None)
            records.append(
                UsageTenantRecord(
                    id=inst.id,
                    tenant_id=inst.Tenent_Id,
                    tenant_name=inst.Customer_Name,
                    domain_name=inst.Domain_Name,
                    customer_id=inst.Customer_Id.Account_Id if inst.Customer_Id else None,
                    status=normalize_tenant_status(inst.status),
                    product_id_pk=prod.id if prod else None,
                    product_code=prod.Product_Code if prod else None,
                    product_name=prod.Product_Name if prod else None,
                    subscription=sub,
                )
            )
        return records

    if "tenant_lifecycle_profile" not in table_names:
        return []

    with connection.cursor() as cursor:
        cols = {
            col.name
            for col in connection.introspection.get_table_description(
                cursor, "tenant_lifecycle_profile"
            )
        }
        has_account_col = "account_id" in cols
        has_product_col = "product_id" in cols

        select_cols = [
            "id",
            "tenant_code",
            "tenant_name",
            "product_name",
            "plan_name",
            "status",
            "subdomain",
            "account_id" if has_account_col else "NULL",
            "product_id" if has_product_col else "NULL",
        ]
        sql = f"SELECT {', '.join(select_cols)} FROM tenant_lifecycle_profile"
        params: List[Any] = []
        if instance_id is not None:
            sql += " WHERE id = %s"
            params.append(instance_id)
        sql += " ORDER BY id"
        cursor.execute(sql, params)
        rows = cursor.fetchall()

    products = list(
        ProductMaster.objects.filter(Is_Deleted=False).only("Product_Code", "Product_Name")
    )
    prod_by_id = {p.id: p for p in products}
    prod_by_code = {(p.Product_Code or "").strip().lower(): p for p in products if p.Product_Code}
    prod_by_name = {(p.Product_Name or "").strip().lower(): p for p in products if p.Product_Name}

    account_ids = [row[7] for row in rows if row[7] is not None]
    account_map: Dict[int, str] = {}
    if account_ids:
        for acc in Account.objects.filter(id__in=account_ids).only("id", "Account_Id"):
            account_map[acc.id] = acc.Account_Id

    subs_by_customer: Dict[int, List[Subscriptions]] = {}
    if account_ids:
        subs = (
            _usage_subscriptions()
            .filter(Customer_Id_id__in=account_ids)
            .order_by("-id")
        )
        for sub in subs:
            if sub.Customer_Id_id:
                subs_by_customer.setdefault(sub.Customer_Id_id, []).append(sub)

    records = []
    search_lower = search.strip().lower() if search else None

    for row in rows:
        (
            row_id,
            tenant_code,
            tenant_name,
            raw_product_name,
            raw_plan_name,
            raw_status,
            subdomain,
            account_pk,
            product_pk,
        ) = row

        prod = prod_by_id.get(product_pk) if product_pk else None
        if not prod and raw_product_name:
            key = raw_product_name.strip().lower()
            prod = prod_by_code.get(key) or prod_by_name.get(key)

        sub = _select_best_subscription(
            subs_by_customer,
            account_pk,
            prod.id if prod else None,
        )
        if not prod and sub and sub.Product_Id:
            prod = sub.Product_Id

        resolved_code = prod.Product_Code if prod else None
        resolved_name = prod.Product_Name if prod else raw_product_name

        if product_code and resolved_code != product_code:
            continue

        if search_lower:
            haystack = " ".join(
                filter(
                    None,
                    [
                        str(tenant_code or ""),
                        str(tenant_name or ""),
                        str(subdomain or ""),
                        str(resolved_name or ""),
                        str(raw_plan_name or ""),
                    ],
                )
            ).lower()
            if search_lower not in haystack:
                continue

        records.append(
            UsageTenantRecord(
                id=row_id,
                tenant_id=tenant_code,
                tenant_name=tenant_name,
                domain_name=subdomain,
                customer_id=account_map.get(account_pk) if account_pk else None,
                status=normalize_tenant_status(raw_status),
                product_id_pk=prod.id if prod else None,
                product_code=resolved_code,
                product_name=resolved_name,
                subscription=sub,
                fallback_plan_name=raw_plan_name,
            )
        )

    return records
