import json
from .tenant_settings import open_tenant_conn

_PLATFORM_SCHEMA_CACHE = set()

PLATFORM_TABLES_SQL = """
CREATE TABLE IF NOT EXISTS "tenant_notification_settings" (
    "id" SERIAL PRIMARY KEY,
    "Config_Key" VARCHAR(100) NOT NULL DEFAULT 'default',
    "Config_JSON" JSONB NULL,
    "Is_Deleted" BOOLEAN NOT NULL DEFAULT FALSE,
    "Created_At" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "Updated_At" TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS "tenant_integration_settings" (
    "id" SERIAL PRIMARY KEY,
    "Config_Key" VARCHAR(100) NOT NULL DEFAULT 'default',
    "Provider_Name" VARCHAR(150) NULL,
    "Config_JSON" JSONB NULL,
    "Is_Active" BOOLEAN NOT NULL DEFAULT TRUE,
    "Is_Deleted" BOOLEAN NOT NULL DEFAULT FALSE,
    "Created_At" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "Updated_At" TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS "tenant_data_retention_settings" (
    "id" SERIAL PRIMARY KEY,
    "Config_Key" VARCHAR(100) NOT NULL DEFAULT 'default',
    "Config_JSON" JSONB NULL,
    "Is_Deleted" BOOLEAN NOT NULL DEFAULT FALSE,
    "Created_At" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "Updated_At" TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS "tenant_security_settings" (
    "id" SERIAL PRIMARY KEY,
    "Config_Key" VARCHAR(100) NOT NULL DEFAULT 'general_security',
    "Security_Level" VARCHAR(50) NULL,
    "Config_JSON" JSONB NULL,
    "Is_Deleted" BOOLEAN NOT NULL DEFAULT FALSE,
    "Created_At" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "Updated_At" TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS "tenant_system_parameters" (
    "id" SERIAL PRIMARY KEY,
    "Config_Key" VARCHAR(100) NOT NULL DEFAULT 'default',
    "Config_JSON" JSONB NULL,
    "Is_Deleted" BOOLEAN NOT NULL DEFAULT FALSE,
    "Created_At" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "Updated_At" TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS "tenant_scheduler_jobs" (
    "id" SERIAL PRIMARY KEY,
    "Config_Key" VARCHAR(100) NOT NULL DEFAULT 'scheduled_job',
    "Job_Name" VARCHAR(150) NULL,
    "Status" VARCHAR(40) NOT NULL DEFAULT 'Active',
    "Config_JSON" JSONB NULL,
    "Is_Deleted" BOOLEAN NOT NULL DEFAULT FALSE,
    "Created_At" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "Updated_At" TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
"""

MODEL_TABLE_MAP = {
    "GeneralSecuritySetting": ("tenant_security_settings", "general_security"),
    "SessionAccessSetting": ("tenant_security_settings", "session_access"),
    "ComplianceSetting": ("tenant_security_settings", "compliance"),
    "AuthenticationSetting": ("tenant_security_settings", "authentication"),
    "DataProtectionSetting": ("tenant_data_retention_settings", "data_protection"),
    "SystemParameterSetting": ("tenant_system_parameters", "default"),
    "ScheduledJob": ("tenant_scheduler_jobs", "scheduled_job"),
    "JobExecutionHistory": ("tenant_scheduler_jobs", "job_history"),
    "JobAlert": ("tenant_scheduler_jobs", "job_alert"),
}


def open_tenant_platform_conn(tenant_key):
    profile, conn = open_tenant_conn(tenant_key)
    db_key = (profile.database_name or "").strip().lower()
    if db_key not in _PLATFORM_SCHEMA_CACHE:
        with conn.cursor() as cur:
            cur.execute("SELECT to_regclass('public.tenant_security_settings'), to_regclass('public.tenant_scheduler_jobs')")
            row = cur.fetchone()
            if not row or not row[0] or not row[1]:
                cur.execute(PLATFORM_TABLES_SQL)
        _PLATFORM_SCHEMA_CACHE.add(db_key)
    return profile, conn


def _parse_json(val):
    if isinstance(val, dict):
        return val
    if isinstance(val, str) and val.strip():
        try:
            return json.loads(val)
        except Exception:
            return {}
    return {}


def get_effective_tenant_config(tenant_key, model_cls, serializer_cls):
    table_name, config_key = MODEL_TABLE_MAP[model_cls.__name__]
    global_obj = model_cls.objects.filter(Tenant_Id__isnull=True, Is_Deleted=False).order_by("-id").first()
    if not global_obj:
        global_obj = model_cls.objects.create(Tenant_Id=None)
    base_data = serializer_cls(global_obj).data

    profile, conn = open_tenant_platform_conn(tenant_key)
    try:
        with conn.cursor() as cur:
            cur.execute(
                f'SELECT "id", "Config_JSON", "Updated_At" FROM "{table_name}" WHERE "Is_Deleted" = FALSE AND "Config_Key" = %s ORDER BY "id" DESC LIMIT 1',
                [config_key],
            )
            row = cur.fetchone()
        merged = dict(base_data)
        merged["Tenant_Id"] = profile.id
        merged["Tenant"] = profile.tenant_name
        if row:
            own_id, own_json_raw, updated_at = row
            own_json = _parse_json(own_json_raw)
            merged["id"] = own_id
            merged["Updated_Date"] = updated_at
            base_cfg = merged.get("Config_JSON") if isinstance(merged.get("Config_JSON"), dict) else {}
            merged["Config_JSON"] = {**base_cfg, **own_json}
            for k, v in own_json.items():
                if k in merged and v is not None:
                    merged[k] = v
        else:
            merged["id"] = None
        return merged
    finally:
        conn.close()


def save_tenant_config(tenant_key, model_cls, serializer_cls, payload):
    table_name, config_key = MODEL_TABLE_MAP[model_cls.__name__]
    profile, conn = open_tenant_platform_conn(tenant_key)
    try:
        cfg_json = payload.get("Config_JSON") if isinstance(payload.get("Config_JSON"), dict) else {}
        extra_fields = {
            k: v for k, v in payload.items()
            if k not in ("id", "Tenant_Id", "tenant", "Config_JSON", "Updated_By", "Created_By")
        }
        to_store = {**extra_fields, **cfg_json}
        with conn.cursor() as cur:
            cur.execute(
                f'SELECT "id", "Config_JSON" FROM "{table_name}" WHERE "Is_Deleted" = FALSE AND "Config_Key" = %s ORDER BY "id" DESC LIMIT 1',
                [config_key],
            )
            row = cur.fetchone()
            if row:
                existing_id = row[0]
                existing_json = _parse_json(row[1])
                merged_json = {**existing_json, **to_store}
                cur.execute(
                    f'UPDATE "{table_name}" SET "Config_JSON" = %s::jsonb, "Updated_At" = NOW() WHERE "id" = %s',
                    [json.dumps(merged_json), existing_id],
                )
            else:
                cur.execute(
                    f'INSERT INTO "{table_name}" ("Config_Key", "Config_JSON", "Is_Deleted") VALUES (%s, %s::jsonb, FALSE)',
                    [config_key, json.dumps(to_store)],
                )
    finally:
        conn.close()
    return get_effective_tenant_config(tenant_key, model_cls, serializer_cls)


def list_tenant_items(tenant_key, model_cls):
    table_name, config_key = MODEL_TABLE_MAP[model_cls.__name__]
    profile, conn = open_tenant_platform_conn(tenant_key)
    try:
        with conn.cursor() as cur:
            cur.execute(
                f'SELECT "id", "Job_Name", "Status", "Config_JSON", "Created_At", "Updated_At" FROM "{table_name}" WHERE "Is_Deleted" = FALSE AND "Config_Key" = %s ORDER BY "id" DESC',
                [config_key],
            )
            rows = cur.fetchall()
        out = []
        for r in rows:
            item = _parse_json(r[3])
            item["id"] = r[0]
            item["Tenant_Id"] = profile.id
            if r[1] and "Job_Name" not in item:
                item["Job_Name"] = r[1]
            if r[2] and "Status" not in item:
                item["Status"] = r[2]
            out.append(item)
        return out
    finally:
        conn.close()


def save_tenant_item(tenant_key, model_cls, payload):
    table_name, config_key = MODEL_TABLE_MAP[model_cls.__name__]
    profile, conn = open_tenant_platform_conn(tenant_key)
    try:
        rec_id = payload.get("id")
        clean_payload = {k: v for k, v in payload.items() if k not in ("Tenant_Id", "tenant")}
        name = str(payload.get("Job_Name") or payload.get("Alert_Title") or payload.get("Title") or "")[:150]
        status = str(payload.get("Status") or "Active")[:40]
        with conn.cursor() as cur:
            if rec_id:
                cur.execute(
                    f'UPDATE "{table_name}" SET "Job_Name" = %s, "Status" = %s, "Config_JSON" = %s::jsonb, "Updated_At" = NOW() WHERE "id" = %s RETURNING "id"',
                    [name, status, json.dumps(clean_payload), int(rec_id)],
                )
                row = cur.fetchone()
                new_id = row[0] if row else int(rec_id)
            else:
                cur.execute(
                    f'INSERT INTO "{table_name}" ("Config_Key", "Job_Name", "Status", "Config_JSON", "Is_Deleted") VALUES (%s, %s, %s, %s::jsonb, FALSE) RETURNING "id"',
                    [config_key, name, status, json.dumps(clean_payload)],
                )
                new_id = cur.fetchone()[0]
        return {**clean_payload, "id": new_id, "Tenant_Id": profile.id}
    finally:
        conn.close()


def delete_tenant_item(tenant_key, model_cls, rec_id):
    table_name, _ = MODEL_TABLE_MAP[model_cls.__name__]
    profile, conn = open_tenant_platform_conn(tenant_key)
    try:
        with conn.cursor() as cur:
            cur.execute(
                f'UPDATE "{table_name}" SET "Is_Deleted" = TRUE, "Updated_At" = NOW() WHERE "id" = %s',
                [int(rec_id)],
            )
        return True
    finally:
        conn.close()
