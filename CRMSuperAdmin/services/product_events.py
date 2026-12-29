"""Accept server-side product events only for a verified tenant binding."""
import json
import os
from pathlib import Path
from secrets import compare_digest

from rest_framework.exceptions import PermissionDenied, ValidationError

from tenant_management.models import TenantLifecycleProfile
from ..models import UserActivity


PRODUCTS = {
    "crm": ("Pegatto CRM", "Pegatto Education", "Pegatto IT", "Pegatto Retail", "Pegatto Realestate"),
    "people": ("Pegatto People",),
    "qintra": ("Pegatto Qintra",),
}


def configured_key(source):
    key = os.environ.get("PEGATTO_USAGE_" + source.upper() + "_KEY")
    if key is not None:
        return key
    path = Path.home() / ".pegatto-usage" / "receiver.json"
    try:
        return json.loads(path.read_text(encoding="utf8")).get(source, "")
    except (OSError, ValueError):
        return ""


def record_product_event(request):
    source = request.headers.get("X-Pegatto-Source", "")
    supplied = request.headers.get("X-Pegatto-Key", "")
    key = configured_key(source) if source in PRODUCTS else ""
    if not key or not compare_digest(key.encode(), supplied.encode()):
        raise PermissionDenied("Invalid product credentials.")
    data = request.data
    if not isinstance(data, dict):
        raise ValidationError("Expected a product event.")
    for field in ("tenant", "database", "user_id", "action"):
        value = data.get(field)
        if not isinstance(value, str) or not value.strip() or len(value) > 150:
            raise ValidationError("Invalid " + field)
    action = data["action"]
    module = data.get("module")
    if action not in ("login", "api_call") or (
        action == "api_call" and (not isinstance(module, str) or not module.strip() or len(module) > 80)
    ):
        raise ValidationError("Invalid action or module.")
    matches = list(TenantLifecycleProfile.objects.filter(
        subdomain=data["tenant"], database_name=data["database"],
        product__Product_Name__in=PRODUCTS[source], account__Is_Deleted=False,
        status__in=("Active", "Trial"),
    ).values_list("pk", flat=True)[:2])
    if len(matches) != 1:
        raise ValidationError("Expected one linked tenant matching the source and database.")
    identity = f"{matches[0]}:{data['user_id']}"
    if len(identity) > 100:
        raise ValidationError("Invalid user identifier.")
    UserActivity.objects.create(
        instance_id=matches[0], external_user_id=identity, action=action,
        metadata={"module": module.strip()} if action == "api_call" else {},
    )
