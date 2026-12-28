import json
from .tenant_settings import open_tenant_conn

_MODULE_SCHEMA_CACHE = set()

CREATE_MODULE_TABLES_SQL = [
    """
    CREATE TABLE IF NOT EXISTS "tenant_security_settings" (
        "id" SERIAL PRIMARY KEY,
        "Setting_Type" VARCHAR(50) NOT NULL,
        "Security_Level" VARCHAR(50) NULL,
        "Config_JSON" JSONB NULL DEFAULT '{}'::jsonb,
        "Is_Deleted" BOOLEAN NOT NULL DEFAULT FALSE,
        "Created_At" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        "Updated_At" TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS "tenant_system_parameters" (
        "id" SERIAL PRIMARY KEY,
        "Parameter_Group" VARCHAR(50) NOT NULL DEFAULT 'general',
        "Config_JSON" JSONB NULL DEFAULT '{}'::jsonb,
        "Is_Deleted" BOOLEAN NOT NULL DEFAULT FALSE,
        "Created_At" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        "Updated_At" TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS "tenant_retention_policies" (
        "id" SERIAL PRIMARY KEY,
        "Data_Retention" VARCHAR(50) NULL,
        "Post_Retention_Action" VARCHAR(50) NULL,
        "Status" VARCHAR(30) NOT NULL DEFAULT 'Active',
        "Config_JSON" JSONB NULL DEFAULT '{}'::jsonb,
        "Is_Deleted" BOOLEAN NOT NULL DEFAULT FALSE,
        "Created_At" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        "Updated_At" TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS "tenant_scheduler_jobs" (
        "id" SERIAL PRIMARY KEY,
        "Job_Type" VARCHAR(40) NOT NULL DEFAULT 'scheduled_job',
        "Job_Name" VARCHAR(150) NULL,
        "Status" VARCHAR(40) NOT NULL DEFAULT 'Enabled',
        "Schedule" VARCHAR(100) NULL,
        "Config_JSON" JSONB NULL DEFAULT '{}'::jsonb,
        "Is_Deleted" BOOLEAN NOT NULL DEFAULT FALSE,
        "Created_At" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        "Updated_At" TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS "tenant_notification_settings" (
        "id" SERIAL PRIMARY KEY,
        "Item_Type" VARCHAR(40) NOT NULL DEFAULT 'event',
        "Name" VARCHAR(150) NULL,
        "Channel" VARCHAR(50) NULL,
        "Is_Active" BOOLEAN NOT NULL DEFAULT TRUE,
        "Config_JSON" JSONB NULL DEFAULT '{}'::jsonb,
        "Is_Deleted" BOOLEAN NOT NULL DEFAULT FALSE,
        "Created_At" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        "Updated_At" TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS "tenant_integration_settings" (
        "id" SERIAL PRIMARY KEY,
        "Item_Type" VARCHAR(40) NOT NULL DEFAULT 'provider',
        "Provider_Name" VARCHAR(150) NULL,
        "Category" VARCHAR(100) NULL,
        "Status" VARCHAR(40) NOT NULL DEFAULT 'Disconnected',
        "Config_JSON" JSONB NULL DEFAULT '{}'::jsonb,
        "Is_Deleted" BOOLEAN NOT NULL DEFAULT FALSE,
        "Created_At" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        "Updated_At" TIMESTAMPTZ NOT NULL DEFAULT NOW()
    );
    """,
]


def open_tenant_module_conn(tenant_key):
    profile, conn = open_tenant_conn(tenant_key)
    db_key = (profile.database_name or "").strip().lower()
    if db_key not in _MODULE_SCHEMA_CACHE:
        with conn.cursor() as cur:
            for stmt in CREATE_MODULE_TABLES_SQL:
                cur.execute(stmt)
        _MODULE_SCHEMA_CACHE.add(db_key)
    return profile, conn


def _parse_json(val):
    if isinstance(val, dict):
        return dict(val)
    if isinstance(val, str) and val.strip():
        try:
            parsed = json.loads(val)
            return parsed if isinstance(parsed, dict) else {}
        except Exception:
            return {}
    return {}


def get_effective_config_doc(tenant_key, setting_type, global_model, global_serializer):
    global_obj = global_model.objects.filter(Tenant_Id__isnull=True, Is_Deleted=False).order_by("-id").first()
    if not global_obj:
        global_obj = global_model.objects.create(Tenant_Id=None)
    global_data = global_serializer(global_obj).data
    global_cfg = _parse_json(global_data.get("Config_JSON"))

    profile, conn = open_tenant_module_conn(tenant_key)
    try:
        table = "tenant_system_parameters" if setting_type == "system_parameters" else "tenant_security_settings"
        with conn.cursor() as cur:
            if table == "tenant_system_parameters":
                cur.execute(
                    'SELECT "id", "Config_JSON", "Updated_At" FROM "tenant_system_parameters" WHERE "Is_Deleted" = FALSE ORDER BY "id" DESC LIMIT 1'
                )
            else:
                cur.execute(
                    'SELECT "id", "Config_JSON", "Updated_At", "Security_Level" FROM "tenant_security_settings" WHERE "Is_Deleted" = FALSE AND "Setting_Type" = %s ORDER BY "id" DESC LIMIT 1',
                    [setting_type],
                )
            row = cur.fetchone()
        own_id = row[0] if row else None
        own_cfg = _parse_json(row[1]) if row else {}
        merged_cfg = {**global_cfg, **own_cfg}
        res = {
            **global_data,
            "id": own_id,
            "Tenant_Id": profile.id,
            "Tenant": profile.tenant_name,
            "Config_JSON": merged_cfg,
            "Own_Keys": list(own_cfg.keys()),
            "Updated_Date": row[2] if row else global_data.get("Updated_Date"),
        }
        if table == "tenant_security_settings" and row and row[3] is not None:
            res["Security_Level"] = row[3]
        return res
    finally:
        conn.close()


def save_config_doc(tenant_key, setting_type, data, global_model, global_serializer):
    profile, conn = open_tenant_module_conn(tenant_key)
    try:
        table = "tenant_system_parameters" if setting_type == "system_parameters" else "tenant_security_settings"
        cfg_json = data.get("Config_JSON")
        if not isinstance(cfg_json, dict):
            cfg_json = {}
        sec_level = data.get("Security_Level")
        with conn.cursor() as cur:
            if table == "tenant_system_parameters":
                cur.execute(
                    'SELECT "id", "Config_JSON" FROM "tenant_system_parameters" WHERE "Is_Deleted" = FALSE ORDER BY "id" DESC LIMIT 1'
                )
            else:
                cur.execute(
                    'SELECT "id", "Config_JSON" FROM "tenant_security_settings" WHERE "Is_Deleted" = FALSE AND "Setting_Type" = %s ORDER BY "id" DESC LIMIT 1',
                    [setting_type],
                )
            row = cur.fetchone()
            if row:
                merged = {**_parse_json(row[1]), **cfg_json}
                if table == "tenant_system_parameters":
                    cur.execute(
                        'UPDATE "tenant_system_parameters" SET "Config_JSON" = %s::jsonb, "Updated_At" = NOW() WHERE "id" = %s',
                        [json.dumps(merged), row[0]],
                    )
                else:
                    cur.execute(
                        'UPDATE "tenant_security_settings" SET "Config_JSON" = %s::jsonb, "Security_Level" = COALESCE(%s, "Security_Level"), "Updated_At" = NOW() WHERE "id" = %s',
                        [json.dumps(merged), sec_level, row[0]],
                    )
            else:
                if table == "tenant_system_parameters":
                    cur.execute(
                        'INSERT INTO "tenant_system_parameters" ("Parameter_Group", "Config_JSON") VALUES (%s, %s::jsonb)',
                        ["general", json.dumps(cfg_json)],
                    )
                else:
                    cur.execute(
                        'INSERT INTO "tenant_security_settings" ("Setting_Type", "Security_Level", "Config_JSON") VALUES (%s, %s, %s::jsonb)',
                        [setting_type, sec_level, json.dumps(cfg_json)],
                    )
    finally:
        conn.close()
    return get_effective_config_doc(tenant_key, setting_type, global_model, global_serializer)


def get_effective_auth_setting(tenant_key, auth_model, auth_serializer):
    global_obj = auth_model.objects.filter(Tenant_Id__isnull=True, Is_Deleted=False).order_by("-id").first()
    if not global_obj:
        global_obj = auth_model.objects.create(Tenant_Id=None)
    global_data = auth_serializer(global_obj).data

    profile, conn = open_tenant_module_conn(tenant_key)
    try:
        with conn.cursor() as cur:
            cur.execute(
                'SELECT "id", "Config_JSON", "Updated_At" FROM "tenant_security_settings" WHERE "Is_Deleted" = FALSE AND "Setting_Type" = %s ORDER BY "id" DESC LIMIT 1',
                ["authentication"],
            )
            row = cur.fetchone()
        own_cfg = _parse_json(row[1]) if row else {}
        return {
            **global_data,
            **own_cfg,
            "id": row[0] if row else None,
            "Tenant_Id": profile.id,
            "Tenant": profile.tenant_name,
            "Own_Keys": list(own_cfg.keys()),
            "Updated_Date": row[2] if row else global_data.get("Updated_Date"),
        }
    finally:
        conn.close()


def save_auth_setting(tenant_key, data, auth_model, auth_serializer):
    profile, conn = open_tenant_module_conn(tenant_key)
    try:
        clean = {k: v for k, v in data.items() if k not in ("id", "Tenant_Id", "tenant", "Created_By", "Updated_By")}
        with conn.cursor() as cur:
            cur.execute(
                'SELECT "id", "Config_JSON" FROM "tenant_security_settings" WHERE "Is_Deleted" = FALSE AND "Setting_Type" = %s ORDER BY "id" DESC LIMIT 1',
                ["authentication"],
            )
            row = cur.fetchone()
            if row:
                merged = {**_parse_json(row[1]), **clean}
                cur.execute(
                    'UPDATE "tenant_security_settings" SET "Config_JSON" = %s::jsonb, "Updated_At" = NOW() WHERE "id" = %s',
                    [json.dumps(merged), row[0]],
                )
            else:
                cur.execute(
                    'INSERT INTO "tenant_security_settings" ("Setting_Type", "Config_JSON") VALUES (%s, %s::jsonb)',
                    ["authentication", json.dumps(clean)],
                )
    finally:
        conn.close()
    return get_effective_auth_setting(tenant_key, auth_model, auth_serializer)


def reset_auth_setting(tenant_key, prefixes, auth_model, auth_serializer):
    profile, conn = open_tenant_module_conn(tenant_key)
    try:
        with conn.cursor() as cur:
            cur.execute(
                'SELECT "id", "Config_JSON" FROM "tenant_security_settings" WHERE "Is_Deleted" = FALSE AND "Setting_Type" = %s ORDER BY "id" DESC LIMIT 1',
                ["authentication"],
            )
            row = cur.fetchone()
            if row:
                cfg = {k: v for k, v in _parse_json(row[1]).items() if not k.startswith(prefixes)}
                cur.execute(
                    'UPDATE "tenant_security_settings" SET "Config_JSON" = %s::jsonb, "Updated_At" = NOW() WHERE "id" = %s',
                    [json.dumps(cfg), row[0]],
                )
    finally:
        conn.close()
    return get_effective_auth_setting(tenant_key, auth_model, auth_serializer)


def list_tenant_scheduler_items(tenant_key, job_type):
    profile, conn = open_tenant_module_conn(tenant_key)
    try:
        with conn.cursor() as cur:
            cur.execute(
                'SELECT "id", "Job_Name", "Status", "Schedule", "Config_JSON", "Updated_At" FROM "tenant_scheduler_jobs" WHERE "Is_Deleted" = FALSE AND "Job_Type" = %s ORDER BY "id" DESC',
                [job_type],
            )
            rows = cur.fetchall()
        out = []
        for r in rows:
            cfg = _parse_json(r[4])
            out.append({**cfg, "id": r[0], "Tenant_Id": profile.id, "Job_Name": r[1], "Status": r[2], "Schedule": r[3], "Updated_Date": r[5]})
        return out
    finally:
        conn.close()


def save_tenant_scheduler_item(tenant_key, job_type, data):
    profile, conn = open_tenant_module_conn(tenant_key)
    try:
        rec_id = data.get("id")
        job_name = data.get("Job_Name") or data.get("Worker_Name") or data.get("Queue_Name") or data.get("Alert_Title") or "Task"
        status_val = data.get("Status") or "Enabled"
        schedule_val = data.get("Schedule") or data.get("Cron_Expression") or ""
        cfg = {k: v for k, v in data.items() if k not in ("id", "Tenant_Id", "Created_By", "Updated_By")}
        with conn.cursor() as cur:
            if rec_id:
                cur.execute(
                    'UPDATE "tenant_scheduler_jobs" SET "Job_Name" = %s, "Status" = %s, "Schedule" = %s, "Config_JSON" = %s::jsonb, "Updated_At" = NOW() WHERE "id" = %s RETURNING "id"',
                    [job_name, status_val, schedule_val, json.dumps(cfg), int(rec_id)],
                )
            else:
                cur.execute(
                    'INSERT INTO "tenant_scheduler_jobs" ("Job_Type", "Job_Name", "Status", "Schedule", "Config_JSON") VALUES (%s, %s, %s, %s, %s::jsonb) RETURNING "id"',
                    [job_type, job_name, status_val, schedule_val, json.dumps(cfg)],
                )
            new_id = cur.fetchone()[0]
        return {**cfg, "id": new_id, "Tenant_Id": profile.id, "Job_Name": job_name, "Status": status_val, "Schedule": schedule_val}
    finally:
        conn.close()


def delete_tenant_scheduler_item(tenant_key, rec_id):
    _, conn = open_tenant_module_conn(tenant_key)
    try:
        with conn.cursor() as cur:
            cur.execute('UPDATE "tenant_scheduler_jobs" SET "Is_Deleted" = TRUE, "Updated_At" = NOW() WHERE "id" = %s', [int(rec_id)])
        return True
    finally:
        conn.close()


def sync_tenant_retention_policy(tenant_key, data_retention, post_action, status_val="Active", extra=None):
    profile, conn = open_tenant_module_conn(tenant_key)
    try:
        with conn.cursor() as cur:
            cur.execute('SELECT "id" FROM "tenant_retention_policies" WHERE "Is_Deleted" = FALSE ORDER BY "id" DESC LIMIT 1')
            row = cur.fetchone()
            cfg = extra if isinstance(extra, dict) else {}
            if row:
                cur.execute(
                    'UPDATE "tenant_retention_policies" SET "Data_Retention" = %s, "Post_Retention_Action" = %s, "Status" = %s, "Config_JSON" = %s::jsonb, "Updated_At" = NOW() WHERE "id" = %s',
                    [data_retention, post_action, status_val, json.dumps(cfg), row[0]],
                )
            else:
                cur.execute(
                    'INSERT INTO "tenant_retention_policies" ("Data_Retention", "Post_Retention_Action", "Status", "Config_JSON") VALUES (%s, %s, %s, %s::jsonb)',
                    [data_retention, post_action, status_val, json.dumps(cfg)],
                )
        return True
    finally:
        conn.close()


def list_tenant_integrations(tenant_key, item_type="provider"):
    profile, conn = open_tenant_module_conn(tenant_key)
    try:
        with conn.cursor() as cur:
            cur.execute(
                'SELECT "id", "Provider_Name", "Category", "Status", "Config_JSON", "Updated_At" FROM "tenant_integration_settings" WHERE "Is_Deleted" = FALSE AND "Item_Type" = %s ORDER BY "id" DESC',
                [item_type],
            )
            rows = cur.fetchall()
        return [
            {**_parse_json(r[4]), "id": r[0], "Tenant_Id": profile.id, "Provider_Name": r[1], "Category": r[2], "Status": r[3], "Updated_Date": r[5]}
            for r in rows
        ]
    finally:
        conn.close()


def save_tenant_integration(tenant_key, item_type, data):
    profile, conn = open_tenant_module_conn(tenant_key)
    try:
        rec_id = data.get("id")
        name = data.get("Provider_Name") or data.get("Credential_Name") or "Integration"
        cat = str(data.get("Category_Name") or data.get("Category_Id") or data.get("Category") or "")
        status_val = data.get("Status") or "Disconnected"
        cfg = {k: v for k, v in data.items() if k not in ("id", "Tenant_Id", "Created_By", "Updated_By")}
        with conn.cursor() as cur:
            if rec_id:
                cur.execute(
                    'UPDATE "tenant_integration_settings" SET "Provider_Name" = %s, "Category" = %s, "Status" = %s, "Config_JSON" = %s::jsonb, "Updated_At" = NOW() WHERE "id" = %s RETURNING "id"',
                    [name, cat, status_val, json.dumps(cfg), int(rec_id)],
                )
            else:
                cur.execute(
                    'INSERT INTO "tenant_integration_settings" ("Item_Type", "Provider_Name", "Category", "Status", "Config_JSON") VALUES (%s, %s, %s, %s, %s::jsonb) RETURNING "id"',
                    [item_type, name, cat, status_val, json.dumps(cfg)],
                )
            new_id = cur.fetchone()[0]
        return {**cfg, "id": new_id, "Tenant_Id": profile.id, "Provider_Name": name, "Category": cat, "Status": status_val}
    finally:
        conn.close()


def list_tenant_notifications(tenant_key, item_type="event"):
    profile, conn = open_tenant_module_conn(tenant_key)
    try:
        with conn.cursor() as cur:
            cur.execute(
                'SELECT "id", "Name", "Channel", "Is_Active", "Config_JSON", "Updated_At" FROM "tenant_notification_settings" WHERE "Is_Deleted" = FALSE AND "Item_Type" = %s ORDER BY "id" DESC',
                [item_type],
            )
            rows = cur.fetchall()
        return [
            {**_parse_json(r[4]), "id": r[0], "Tenant_Id": profile.id, "name": r[1], "channel": r[2], "is_active": r[3], "updated_at": r[5]}
            for r in rows
        ]
    finally:
        conn.close()


def save_tenant_notification(tenant_key, item_type, data):
    profile, conn = open_tenant_module_conn(tenant_key)
    try:
        rec_id = data.get("id")
        name = data.get("name") or data.get("event_name") or data.get("template_name") or "Notification"
        channel = data.get("channel") or data.get("default_channel") or "email"
        is_active = str(data.get("is_active", True)).lower() in ("true", "1", "yes")
        cfg = {k: v for k, v in data.items() if k not in ("id", "Tenant_Id", "tenant_id")}
        with conn.cursor() as cur:
            if rec_id:
                cur.execute(
                    'UPDATE "tenant_notification_settings" SET "Name" = %s, "Channel" = %s, "Is_Active" = %s, "Config_JSON" = %s::jsonb, "Updated_At" = NOW() WHERE "id" = %s RETURNING "id"',
                    [name, channel, is_active, json.dumps(cfg), int(rec_id)],
                )
            else:
                cur.execute(
                    'INSERT INTO "tenant_notification_settings" ("Item_Type", "Name", "Channel", "Is_Active", "Config_JSON") VALUES (%s, %s, %s, %s, %s::jsonb) RETURNING "id"',
                    [item_type, name, channel, is_active, json.dumps(cfg)],
                )
            new_id = cur.fetchone()[0]
        return {**cfg, "id": new_id, "Tenant_Id": profile.id, "name": name, "channel": channel, "is_active": is_active}
    finally:
        conn.close()
