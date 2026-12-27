from django.conf import settings
from django.db.models import Q
from tenant_management.models import TenantLifecycleProfile
from tenant_management.services import get_product_db_alias, _connect_pg
from .models import GeneralSetting

TENANT_FIELDS = [
    "Platform_Name",
    "Default_Language",
    "Default_Time_Zone",
    "Date_Format",
    "Time_Format",
    "Currency",
    "Week_Start_Day",
    "Enable_Localization",
    "Allow_User_Profile_Customization",
    "Enable_Themes",
    "Session_Timeout",
    "Idle_Timeout",
    "Remember_Me",
    "Allow_Concurrent_Sessions",
    "Force_Password_Change",
    "Password_Change_Days",
]

INT_FIELDS = {"Session_Timeout", "Idle_Timeout", "Password_Change_Days"}
BOOL_FIELDS = {
    "Enable_Localization",
    "Allow_User_Profile_Customization",
    "Enable_Themes",
    "Remember_Me",
    "Allow_Concurrent_Sessions",
    "Force_Password_Change",
}

TENANT_DEFAULTS_FALLBACK = {
    "Platform_Name": "Pegatto",
    "Default_Language": "English (India)",
    "Default_Time_Zone": "Asia/Kolkata (IST)",
    "Date_Format": "DD MMM YYYY (02 Dec 2026)",
    "Time_Format": "12 Hour (AM/PM)",
    "Currency": "INR (₹)",
    "Week_Start_Day": "Monday",
    "Enable_Localization": True,
    "Allow_User_Profile_Customization": True,
    "Enable_Themes": True,
    "Session_Timeout": 30,
    "Idle_Timeout": 15,
    "Remember_Me": True,
    "Allow_Concurrent_Sessions": True,
    "Force_Password_Change": False,
    "Password_Change_Days": 90,
}

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS "tenant_general_settings" (
    "id" SERIAL PRIMARY KEY,
    "Platform_Name" VARCHAR(150) NULL,
    "Default_Language" VARCHAR(100) NULL,
    "Default_Time_Zone" VARCHAR(100) NULL,
    "Date_Format" VARCHAR(100) NULL,
    "Time_Format" VARCHAR(50) NULL,
    "Currency" VARCHAR(50) NULL,
    "Week_Start_Day" VARCHAR(30) NULL,
    "Enable_Localization" BOOLEAN NULL,
    "Allow_User_Profile_Customization" BOOLEAN NULL,
    "Enable_Themes" BOOLEAN NULL,
    "Session_Timeout" INTEGER NULL,
    "Idle_Timeout" INTEGER NULL,
    "Remember_Me" BOOLEAN NULL,
    "Allow_Concurrent_Sessions" BOOLEAN NULL,
    "Force_Password_Change" BOOLEAN NULL,
    "Password_Change_Days" INTEGER NULL,
    "Own_Values" JSONB NULL DEFAULT '[]'::jsonb,
    "Is_Deleted" BOOLEAN NOT NULL DEFAULT FALSE,
    "Created_At" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "Updated_At" TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
"""


def resolve_tenant(tenant_key):
    key = str(tenant_key or "").strip()
    if not key:
        raise ValueError("Tenant is required")
    q = (
        Q(tenant_name__iexact=key)
        | Q(tenant_code__iexact=key)
        | Q(database_name__iexact=key)
    )
    if key.isdigit():
        q = q | Q(id=int(key))
    profile = TenantLifecycleProfile.objects.filter(q).first()
    if not profile:
        raise ValueError("Tenant not found")
    db_name = (profile.database_name or "").strip()
    if not db_name:
        raise ValueError("Tenant database is not provisioned")
    alias = get_product_db_alias(profile.product)
    db_cfg = settings.DATABASES.get(alias) or settings.DATABASES["default"]
    return profile, db_name, db_cfg


_TENANT_SETTINGS_SCHEMA_CACHE = set()


def open_tenant_conn(tenant_key):
    profile, db_name, db_cfg = resolve_tenant(tenant_key)
    conn, _ = _connect_pg(
        dbname=db_name,
        user=db_cfg["USER"],
        password=db_cfg["PASSWORD"],
        host=db_cfg["HOST"],
        port=str(db_cfg.get("PORT", "5432")),
    )
    db_key = db_name.lower()
    if db_key not in _TENANT_SETTINGS_SCHEMA_CACHE:
        with conn.cursor() as cur:
            cur.execute("SELECT to_regclass('public.tenant_general_settings')")
            row = cur.fetchone()
            if not row or not row[0]:
                cur.execute(CREATE_TABLE_SQL)
            cur.execute('ALTER TABLE "tenant_general_settings" ADD COLUMN IF NOT EXISTS "Own_Values" JSONB NULL DEFAULT \'[]\'::jsonb')
        _TENANT_SETTINGS_SCHEMA_CACHE.add(db_key)
    return profile, conn


def get_global_defaults():
    obj = GeneralSetting.objects.filter(Tenant_Id__isnull=True, Is_Deleted=False).order_by("-id").first()
    defaults = dict(TENANT_DEFAULTS_FALLBACK)
    if not obj:
        return defaults, None
    cfg = obj.Config_JSON if isinstance(obj.Config_JSON, dict) else {}
    json_map = {
        "platformName": "Platform_Name",
        "defaultLanguage": "Default_Language",
        "defaultTimeZone": "Default_Time_Zone",
        "dateFormat": "Date_Format",
        "timeFormat": "Time_Format",
        "currency": "Currency",
        "weekStartDay": "Week_Start_Day",
        "enableLocalization": "Enable_Localization",
        "allowUserProfileCustomization": "Allow_User_Profile_Customization",
        "enableThemes": "Enable_Themes",
        "sessionTimeout": "Session_Timeout",
        "idleTimeout": "Idle_Timeout",
        "rememberMe": "Remember_Me",
        "allowConcurrentSessions": "Allow_Concurrent_Sessions",
        "forcePasswordChange": "Force_Password_Change",
        "forcePasswordDays": "Password_Change_Days",
    }
    for field in TENANT_FIELDS:
        val = getattr(obj, field, None)
        if val is not None:
            defaults[field] = val
    for j_key, f_name in json_map.items():
        if j_key in cfg and cfg[j_key] is not None:
            defaults[f_name] = cfg[j_key]
    return defaults, obj


def get_own_tenant_row(conn, record_id=None):
    import json as _json
    cols = ", ".join(f'"{f}"' for f in TENANT_FIELDS)
    with conn.cursor() as cur:
        if record_id:
            cur.execute(
                f'SELECT "id", {cols}, "Own_Values", "Created_At", "Updated_At" FROM "tenant_general_settings" WHERE "Is_Deleted" = FALSE AND "id" = %s LIMIT 1',
                [int(record_id)],
            )
        else:
            cur.execute(
                f'SELECT "id", {cols}, "Own_Values", "Created_At", "Updated_At" FROM "tenant_general_settings" WHERE "Is_Deleted" = FALSE ORDER BY "id" DESC LIMIT 1'
            )
        row = cur.fetchone()
    if not row:
        return None
    result = {"id": row[0]}
    for idx, field in enumerate(TENANT_FIELDS):
        result[field] = row[idx + 1]
    raw_own = row[len(TENANT_FIELDS) + 1]
    if isinstance(raw_own, list):
        result["Own_Values"] = raw_own
    elif isinstance(raw_own, str) and raw_own.strip():
        try:
            result["Own_Values"] = _json.loads(raw_own)
        except Exception:
            result["Own_Values"] = []
    else:
        result["Own_Values"] = [f for f in TENANT_FIELDS if result.get(f) is not None]
    result["Created_At"] = row[len(TENANT_FIELDS) + 2]
    result["Updated_At"] = row[len(TENANT_FIELDS) + 3]
    return result


def get_effective_tenant_settings(tenant_key):
    profile, conn = open_tenant_conn(tenant_key)
    try:
        defaults, _ = get_global_defaults()
        own = get_own_tenant_row(conn)
        data = {
            "id": own["id"] if own else None,
            "Tenant": profile.tenant_name,
            "Own_Values": [],
            "Updated_Date": own.get("Updated_At") if own else None,
        }
        own_list = own.get("Own_Values", []) if own is not None else []
        for field in TENANT_FIELDS:
            val = own.get(field) if own is not None else None
            if val is None:
                data[field] = defaults[field]
            else:
                data[field] = val
                if field in own_list:
                    data["Own_Values"].append(field)
        return data
    finally:
        conn.close()


def validate_tenant_payload(payload):
    errors = {}
    cleaned = {}
    for field in TENANT_FIELDS:
        if field not in payload:
            continue
        val = payload[field]
        if val is None:
            cleaned[field] = None
            continue
        if field in INT_FIELDS:
            try:
                num = int(val)
            except (TypeError, ValueError):
                errors[field] = ["A valid integer is required."]
                continue
            if num < 1:
                errors[field] = ["Ensure this value is greater than or equal to 1."]
                continue
            cleaned[field] = num
        elif field in BOOL_FIELDS:
            if isinstance(val, bool):
                cleaned[field] = val
            elif isinstance(val, str):
                cleaned[field] = val.strip().lower() in ("true", "1", "yes")
            else:
                cleaned[field] = bool(val)
        else:
            cleaned[field] = str(val)
    return cleaned, errors


def save_tenant_settings(tenant_key, payload, force_create=False):
    cleaned, errors = validate_tenant_payload(payload)
    if errors:
        return None, errors
    profile, conn = open_tenant_conn(tenant_key)
    try:
        record_id = payload.get("id")
        existing = None if force_create else get_own_tenant_row(conn, record_id=record_id)
        import json as _json
        if existing is None:
            own_vals = [k for k, v in cleaned.items() if v is not None]
            cols = ['"Is_Deleted"', '"Own_Values"'] + [f'"{k}"' for k in cleaned.keys()]
            placeholders = ["FALSE", "%s::jsonb"] + ["%s"] * len(cleaned)
            vals = [_json.dumps(own_vals)] + list(cleaned.values())
            with conn.cursor() as cur:
                cur.execute(
                    f'INSERT INTO "tenant_general_settings" ({", ".join(cols)}) VALUES ({", ".join(placeholders)}) RETURNING "id"',
                    vals,
                )
                new_id = cur.fetchone()[0]
            return get_own_tenant_row(conn, record_id=new_id), None
        else:
            own_set = set(existing.get("Own_Values") or [])
            for k, v in cleaned.items():
                if v is None:
                    own_set.discard(k)
                else:
                    own_set.add(k)
            if cleaned:
                sets = ['"Own_Values" = %s::jsonb'] + [f'"{k}" = %s' for k in cleaned.keys()] + ['"Updated_At" = NOW()']
                vals = [_json.dumps(list(own_set))] + list(cleaned.values()) + [existing["id"]]
                with conn.cursor() as cur:
                    cur.execute(
                        f'UPDATE "tenant_general_settings" SET {", ".join(sets)} WHERE "id" = %s',
                        vals,
                    )
            return get_own_tenant_row(conn, record_id=existing["id"]), None
    finally:
        conn.close()


def reset_tenant_settings(tenant_key, record_id=None):
    profile, conn = open_tenant_conn(tenant_key)
    try:
        with conn.cursor() as cur:
            if record_id:
                cur.execute(
                    'UPDATE "tenant_general_settings" SET "Is_Deleted" = TRUE, "Updated_At" = NOW() WHERE "id" = %s',
                    [int(record_id)],
                )
            else:
                cur.execute(
                    'UPDATE "tenant_general_settings" SET "Is_Deleted" = TRUE, "Updated_At" = NOW() WHERE "Is_Deleted" = FALSE'
                )
        return True
    finally:
        conn.close()


def propagate_global_to_all_tenants():
    import json as _json
    defaults, _ = get_global_defaults()
    for p in TenantLifecycleProfile.objects.all():
        db_name = (p.database_name or "").strip()
        if not db_name:
            continue
        try:
            _, conn = open_tenant_conn(p.id)
            try:
                existing = get_own_tenant_row(conn)
                if existing is None:
                    cols = ['"Is_Deleted"', '"Own_Values"'] + [f'"{f}"' for f in TENANT_FIELDS]
                    placeholders = ["FALSE", "'[]'::jsonb"] + ["%s"] * len(TENANT_FIELDS)
                    vals = [defaults[f] for f in TENANT_FIELDS]
                    with conn.cursor() as cur:
                        cur.execute(
                            f'INSERT INTO "tenant_general_settings" ({", ".join(cols)}) VALUES ({", ".join(placeholders)})',
                            vals,
                        )
                else:
                    own_set = set(existing.get("Own_Values") or [])
                    to_update = [f for f in TENANT_FIELDS if f not in own_set]
                    if to_update:
                        sets = [f'"{f}" = %s' for f in to_update] + ['"Updated_At" = NOW()']
                        vals = [defaults[f] for f in to_update] + [existing["id"]]
                        with conn.cursor() as cur:
                            cur.execute(
                                f'UPDATE "tenant_general_settings" SET {", ".join(sets)} WHERE "id" = %s',
                                vals,
                            )
            finally:
                conn.close()
        except Exception:
            pass
