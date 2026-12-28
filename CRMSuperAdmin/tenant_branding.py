from django.core.files.storage import default_storage
from .models import BrandingSetting
from .serializer import BrandingSettingSerializers
from .tenant_settings import open_tenant_conn

BRANDING_ASSET_FIELDS = {
    "Branding_Platform_Logo",
    "Branding_Favicon",
    "Email_Header_Logo",
    "Login_Portal_Background_Image",
    "Login_Portal_Logo",
    "White_Label_Logo_Light",
    "White_Label_Logo_Dark",
    "White_Label_Favicon",
}

BRANDING_FIELDS = [
    f.name for f in BrandingSetting._meta.fields
    if f.name.startswith(("Branding_", "Email_", "Login_Portal_", "White_Label_"))
]

BOOL_FIELDS = {
    f.name for f in BrandingSetting._meta.fields
    if f.name in BRANDING_FIELDS and f.get_internal_type() == "BooleanField"
}

CREATE_BRANDING_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS "tenant_branding_settings" (
    "id" SERIAL PRIMARY KEY,
    "Branding_Platform_Name" VARCHAR(150) NULL,
    "Branding_Tagline" VARCHAR(255) NULL,
    "Branding_Company_Name" VARCHAR(200) NULL,
    "Branding_Support_Email" VARCHAR(255) NULL,
    "Branding_Platform_Logo" TEXT NULL,
    "Branding_Favicon" TEXT NULL,
    "Branding_Primary_Color" VARCHAR(20) NULL,
    "Branding_Secondary_Color" VARCHAR(20) NULL,
    "Branding_Accent_Color" VARCHAR(20) NULL,
    "Branding_Background_Color" VARCHAR(20) NULL,
    "Branding_Application_Theme" VARCHAR(20) NULL,
    "Branding_Font_Family" VARCHAR(100) NULL,
    "Branding_Show_Platform_Tagline_On_Login" BOOLEAN NULL,
    "Branding_Compact_Sidebar" BOOLEAN NULL,
    "Branding_Rounded_Corners" BOOLEAN NULL,
    "Branding_Enable_Animations_And_Transitions" BOOLEAN NULL,
    "Branding_Custom_CSS" TEXT NULL,
    "Email_Enable_Branded_Emails" BOOLEAN NULL,
    "Email_From_Name" VARCHAR(150) NULL,
    "Email_From_Email" VARCHAR(255) NULL,
    "Email_Reply_To_Email" VARCHAR(255) NULL,
    "Email_Enable_Delivery_And_Open_Tracking" BOOLEAN NULL,
    "Email_Header_Logo" TEXT NULL,
    "Email_Header_Color" VARCHAR(20) NULL,
    "Email_Background_Color" VARCHAR(20) NULL,
    "Email_Footer_Content" TEXT NULL,
    "Email_Show_Company_Address" BOOLEAN NULL,
    "Email_Show_Social_Media_Links" BOOLEAN NULL,
    "Email_LinkedIn_URL" VARCHAR(255) NULL,
    "Email_Facebook_URL" VARCHAR(255) NULL,
    "Email_Instagram_URL" VARCHAR(255) NULL,
    "Email_YouTube_URL" VARCHAR(255) NULL,
    "Email_Font_Family" VARCHAR(100) NULL,
    "Email_Font_Size" VARCHAR(10) NULL,
    "Email_Primary_Button_Color" VARCHAR(20) NULL,
    "Email_Button_Text_Color" VARCHAR(20) NULL,
    "Email_Button_Style" VARCHAR(30) NULL,
    "Login_Portal_Enable_Custom_Branding" BOOLEAN NULL,
    "Login_Portal_Title" VARCHAR(150) NULL,
    "Login_Portal_Tagline" VARCHAR(255) NULL,
    "Login_Portal_Welcome_Message" TEXT NULL,
    "Login_Portal_Background_Type" VARCHAR(30) NULL,
    "Login_Portal_Background_Image" TEXT NULL,
    "Login_Portal_Logo" TEXT NULL,
    "Login_Portal_Card_Position" VARCHAR(20) NULL,
    "Login_Portal_Card_Style" VARCHAR(50) NULL,
    "Login_Portal_Show_Forgot_Password" BOOLEAN NULL,
    "Login_Portal_Show_Sign_Up_Trial" BOOLEAN NULL,
    "Login_Portal_Show_Help_Support" BOOLEAN NULL,
    "Login_Portal_Display_Social_Login_SSO" BOOLEAN NULL,
    "Login_Portal_SSO_Microsoft" BOOLEAN NULL,
    "Login_Portal_SSO_Google" BOOLEAN NULL,
    "Login_Portal_SSO_LinkedIn" BOOLEAN NULL,
    "Login_Portal_Primary_Color" VARCHAR(20) NULL,
    "Login_Portal_Secondary_Color" VARCHAR(20) NULL,
    "Login_Portal_Accent_Color" VARCHAR(20) NULL,
    "White_Label_Enable" BOOLEAN NULL,
    "White_Label_Brand_Name" VARCHAR(150) NULL,
    "White_Label_Brand_Tagline" VARCHAR(255) NULL,
    "White_Label_Support_Email" VARCHAR(255) NULL,
    "White_Label_Support_Phone" VARCHAR(20) NULL,
    "White_Label_Website_URL" VARCHAR(255) NULL,
    "White_Label_Logo_Light" TEXT NULL,
    "White_Label_Logo_Dark" TEXT NULL,
    "White_Label_Favicon" TEXT NULL,
    "White_Label_Platform_Name" VARCHAR(150) NULL,
    "White_Label_Product_Name" VARCHAR(150) NULL,
    "White_Label_Hide_Pegatto_References" BOOLEAN NULL,
    "White_Label_Help_And_Docs_URL" VARCHAR(255) NULL,
    "White_Label_Custom_Footer_Text" VARCHAR(255) NULL,
    "White_Label_Apply_To_Login_Page" BOOLEAN NULL,
    "White_Label_Apply_To_Admin_Portal" BOOLEAN NULL,
    "White_Label_Apply_To_Emails_And_Notifications" BOOLEAN NULL,
    "White_Label_Apply_To_User_Portals" BOOLEAN NULL,
    "White_Label_Apply_To_Partner_Portal" BOOLEAN NULL,
    "White_Label_Apply_To_Help_Center" BOOLEAN NULL,
    "White_Label_Use_Custom_Domain" BOOLEAN NULL,
    "White_Label_Custom_Domain_Name" VARCHAR(255) NULL,
    "White_Label_Hide_Powered_By_Text" BOOLEAN NULL,
    "White_Label_Use_Custom_Terms_And_Privacy_Links" BOOLEAN NULL,
    "White_Label_Terms_URL" VARCHAR(255) NULL,
    "White_Label_Privacy_URL" VARCHAR(255) NULL,
    "Is_Deleted" BOOLEAN NOT NULL DEFAULT FALSE,
    "Created_At" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "Updated_At" TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
"""

CREATE_CUSTOM_ASSETS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS "tenant_custom_assets" (
    "id" SERIAL PRIMARY KEY,
    "Asset_Category" VARCHAR(50) NULL DEFAULT 'Other Assets',
    "Asset_Name" VARCHAR(255) NULL,
    "Asset_File_Url" TEXT NULL,
    "Asset_File_Type" VARCHAR(20) NULL,
    "Asset_Mime_Type" VARCHAR(100) NULL,
    "Asset_File_Size_In_Bytes" BIGINT NULL,
    "Asset_Width_In_Px" INTEGER NULL,
    "Asset_Height_In_Px" INTEGER NULL,
    "Asset_Usage" VARCHAR(50) NULL DEFAULT 'Other',
    "Asset_Tags" TEXT NULL,
    "Asset_Alt_Text" VARCHAR(255) NULL,
    "Asset_Description" TEXT NULL,
    "Asset_Status" VARCHAR(20) NULL DEFAULT 'Active',
    "Is_Default_Asset" BOOLEAN NOT NULL DEFAULT FALSE,
    "Is_Deleted" BOOLEAN NOT NULL DEFAULT FALSE,
    "Created_At" TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    "Updated_At" TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
"""


def _branding_col_pg_type(field):
    itype = field.get_internal_type()
    if itype == "BooleanField":
        return "BOOLEAN NULL"
    if itype in ("TextField", "ForeignKey"):
        return "TEXT NULL"
    if itype == "CharField":
        max_len = getattr(field, "max_length", 255) or 255
        return f"VARCHAR({max_len}) NULL"
    return "TEXT NULL"


def _ensure_branding_schema(conn):
    cols = []
    alters = []
    for f in BrandingSetting._meta.fields:
        if f.name.startswith(("Branding_", "Email_", "Login_Portal_", "White_Label_")):
            pg_t = _branding_col_pg_type(f)
            cols.append(f'"{f.name}" {pg_t}')
            alters.append(f'ALTER TABLE "tenant_branding_settings" ADD COLUMN IF NOT EXISTS "{f.name}" {pg_t}')
    create_sql = (
        'CREATE TABLE IF NOT EXISTS "tenant_branding_settings" ('
        '"id" SERIAL PRIMARY KEY, '
        + ", ".join(cols)
        + ', "Is_Deleted" BOOLEAN NOT NULL DEFAULT FALSE, '
        + '"Created_At" TIMESTAMPTZ NOT NULL DEFAULT NOW(), '
        + '"Updated_At" TIMESTAMPTZ NOT NULL DEFAULT NOW()'
        + ');'
    )
    with conn.cursor() as cur:
        cur.execute(create_sql)
        for stmt in alters:
            cur.execute(stmt)
        cur.execute(CREATE_CUSTOM_ASSETS_TABLE_SQL)


_BRANDING_SCHEMA_CACHE = set()


def open_tenant_branding_conn(tenant_key):
    profile, conn = open_tenant_conn(tenant_key)
    db_key = (profile.database_name or "").strip().lower()
    if db_key not in _BRANDING_SCHEMA_CACHE:
        with conn.cursor() as cur:
            cur.execute("SELECT to_regclass('public.tenant_branding_settings'), to_regclass('public.tenant_custom_assets')")
            row = cur.fetchone()
        if not row or not row[0] or not row[1]:
            _ensure_branding_schema(conn)
        _BRANDING_SCHEMA_CACHE.add(db_key)
    return profile, conn


def _get_global_branding_defaults():
    obj = BrandingSetting.objects.filter(Tenant_Id__isnull=True, Is_Deleted=False).order_by("-id").first()
    if not obj:
        obj = BrandingSetting.objects.create(Tenant_Id=None)
    return BrandingSettingSerializers(obj).data


def _get_own_branding_row(conn):
    cols = ", ".join(f'"{f}"' for f in BRANDING_FIELDS)
    with conn.cursor() as cur:
        cur.execute(
            f'SELECT "id", {cols}, "Created_At", "Updated_At" FROM "tenant_branding_settings" WHERE "Is_Deleted" = FALSE ORDER BY "id" DESC LIMIT 1'
        )
        row = cur.fetchone()
    if not row:
        return None
    res = {"id": row[0]}
    for idx, f in enumerate(BRANDING_FIELDS):
        res[f] = row[idx + 1]
    res["Created_Date"] = row[len(BRANDING_FIELDS) + 1]
    res["Updated_Date"] = row[len(BRANDING_FIELDS) + 2]
    return res


def get_effective_tenant_branding(tenant_key):
    profile, conn = open_tenant_branding_conn(tenant_key)
    try:
        defaults = _get_global_branding_defaults()
        own = _get_own_branding_row(conn)
        data = {
            "id": own["id"] if own else None,
            "Tenant_Id": profile.id,
            "Tenant": profile.tenant_name,
            "Own_Values": [],
            "Updated_Date": own.get("Updated_Date") if own else defaults.get("Updated_Date"),
        }
        for f in BRANDING_FIELDS:
            val = own.get(f) if own is not None else None
            if val is None:
                data[f] = defaults.get(f)
            else:
                if f in BRANDING_ASSET_FIELDS and isinstance(val, str) and val.startswith("/"):
                    data[f] = {"Asset_File": val, "Asset_Name": val.split("/")[-1]}
                else:
                    data[f] = val
                data["Own_Values"].append(f)
        return data
    finally:
        conn.close()


def _coerce_branding_value(field, val):
    if val is None or val == "null":
        return None
    if field in BOOL_FIELDS:
        if isinstance(val, bool):
            return val
        if isinstance(val, str):
            return val.strip().lower() in ("true", "1", "yes")
        return bool(val)
    if isinstance(val, dict):
        return val.get("Asset_File") or val.get("id")
    return str(val)


def save_tenant_branding(tenant_key, data, files=None):
    profile, conn = open_tenant_branding_conn(tenant_key)
    try:
        payload = {}
        for f in BRANDING_FIELDS:
            if f in data:
                payload[f] = _coerce_branding_value(f, data[f])
        if files:
            for f in BRANDING_ASSET_FIELDS:
                if f in files:
                    file_obj = files[f]
                    saved_path = default_storage.save(f"tenant_branding/{profile.id}/{file_obj.name}", file_obj)
                    payload[f] = default_storage.url(saved_path)

        own = _get_own_branding_row(conn)
        if own is None:
            cols = ['"Is_Deleted"'] + [f'"{k}"' for k in payload.keys()]
            placeholders = ["FALSE"] + ["%s"] * len(payload)
            with conn.cursor() as cur:
                cur.execute(
                    f'INSERT INTO "tenant_branding_settings" ({", ".join(cols)}) VALUES ({", ".join(placeholders)}) RETURNING "id"',
                    list(payload.values()),
                )
        elif payload:
            sets = [f'"{k}" = %s' for k in payload.keys()] + ['"Updated_At" = NOW()']
            with conn.cursor() as cur:
                cur.execute(
                    f'UPDATE "tenant_branding_settings" SET {", ".join(sets)} WHERE "id" = %s',
                    list(payload.values()) + [own["id"]],
                )
        defaults = _get_global_branding_defaults()
        own = _get_own_branding_row(conn)
        res = {
            "id": own["id"] if own else None,
            "Tenant_Id": profile.id,
            "Tenant": profile.tenant_name,
            "Own_Values": [],
            "Updated_Date": own.get("Updated_Date") if own else defaults.get("Updated_Date"),
        }
        for f in BRANDING_FIELDS:
            val = own.get(f) if own is not None else None
            if val is None:
                res[f] = defaults.get(f)
            else:
                res[f] = {"Asset_File": val, "Asset_Name": val.split("/")[-1]} if (f in BRANDING_ASSET_FIELDS and isinstance(val, str) and val.startswith("/")) else val
                res["Own_Values"].append(f)
        return res
    finally:
        conn.close()


def reset_tenant_branding(tenant_key, prefixes):
    profile, conn = open_tenant_branding_conn(tenant_key)
    try:
        own = _get_own_branding_row(conn)
        if own is not None:
            target_fields = [f for f in BRANDING_FIELDS if f.startswith(prefixes)]
            if target_fields:
                sets = [f'"{f}" = NULL' for f in target_fields] + ['"Updated_At" = NOW()']
                with conn.cursor() as cur:
                    cur.execute(
                        f'UPDATE "tenant_branding_settings" SET {", ".join(sets)} WHERE "id" = %s',
                        [own["id"]],
                    )
        defaults = _get_global_branding_defaults()
        own = _get_own_branding_row(conn)
        res = {
            "id": own["id"] if own else None,
            "Tenant_Id": profile.id,
            "Tenant": profile.tenant_name,
            "Own_Values": [],
            "Updated_Date": own.get("Updated_Date") if own else defaults.get("Updated_Date"),
        }
        for f in BRANDING_FIELDS:
            val = own.get(f) if own is not None else None
            if val is None:
                res[f] = defaults.get(f)
            else:
                res[f] = {"Asset_File": val, "Asset_Name": val.split("/")[-1]} if (f in BRANDING_ASSET_FIELDS and isinstance(val, str) and val.startswith("/")) else val
                res["Own_Values"].append(f)
        return res
    finally:
        conn.close()


def list_tenant_custom_assets(tenant_key, search="", category=""):
    profile, conn = open_tenant_branding_conn(tenant_key)
    try:
        where = ['"Is_Deleted" = FALSE']
        params = []
        if search:
            where.append('("Asset_Name" ILIKE %s OR "Asset_Tags" ILIKE %s)')
            params.extend([f"%{search}%", f"%{search}%"])
        if category and category.lower() != "all":
            where.append('"Asset_Category" = %s')
            params.append(category)
        sql = f'SELECT "id", "Asset_Category", "Asset_Name", "Asset_File_Url", "Asset_File_Type", "Asset_Mime_Type", "Asset_File_Size_In_Bytes", "Asset_Usage", "Asset_Tags", "Asset_Alt_Text", "Asset_Description", "Asset_Status", "Is_Default_Asset", "Created_At" FROM "tenant_custom_assets" WHERE {" AND ".join(where)} ORDER BY "id" DESC'
        with conn.cursor() as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()
        return [
            {
                "id": r[0],
                "Tenant_Id": profile.id,
                "Asset_Category": r[1],
                "Asset_Name": r[2],
                "Asset_File": r[3],
                "Asset_File_Type": r[4],
                "Asset_Mime_Type": r[5],
                "Asset_File_Size_In_Bytes": r[6],
                "Asset_Usage": r[7],
                "Asset_Tags": r[8],
                "Asset_Alt_Text": r[9],
                "Asset_Description": r[10],
                "Asset_Status": r[11],
                "Is_Default_Asset": r[12],
                "Created_Date": r[13],
            }
            for r in rows
        ]
    finally:
        conn.close()


def create_tenant_custom_asset(tenant_key, data, file_obj=None):
    profile, conn = open_tenant_branding_conn(tenant_key)
    try:
        file_url = data.get("Asset_File") or data.get("Asset_File_Url") or ""
        file_name = data.get("Asset_Name") or (file_obj.name if file_obj else "Asset")
        mime_type = data.get("Asset_Mime_Type") or (getattr(file_obj, "content_type", "") if file_obj else "")
        file_size = data.get("Asset_File_Size_In_Bytes") or (getattr(file_obj, "size", None) if file_obj else None)
        file_type = data.get("Asset_File_Type") or (file_name.split(".")[-1].upper() if "." in file_name else "PNG")
        if file_obj:
            saved_path = default_storage.save(f"tenant_assets/{profile.id}/{file_obj.name}", file_obj)
            file_url = default_storage.url(saved_path)
        with conn.cursor() as cur:
            cur.execute(
                'INSERT INTO "tenant_custom_assets" ("Asset_Category", "Asset_Name", "Asset_File_Url", "Asset_File_Type", "Asset_Mime_Type", "Asset_File_Size_In_Bytes", "Asset_Usage", "Asset_Tags", "Asset_Alt_Text", "Asset_Description", "Asset_Status", "Is_Default_Asset") VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING "id"',
                [
                    data.get("Asset_Category") or "Other Assets",
                    file_name,
                    file_url,
                    file_type,
                    mime_type,
                    file_size,
                    data.get("Asset_Usage") or "Other",
                    data.get("Asset_Tags") or "",
                    data.get("Asset_Alt_Text") or "",
                    data.get("Asset_Description") or "",
                    data.get("Asset_Status") or "Active",
                    str(data.get("Is_Default_Asset", False)).lower() in ("true", "1"),
                ],
            )
            new_id = cur.fetchone()[0]
        return {"id": new_id, "Tenant_Id": profile.id, "Asset_Name": file_name, "Asset_File": file_url}
    finally:
        conn.close()


def delete_tenant_custom_asset(tenant_key, asset_id):
    profile, conn = open_tenant_branding_conn(tenant_key)
    try:
        with conn.cursor() as cur:
            cur.execute(
                'UPDATE "tenant_custom_assets" SET "Is_Deleted" = TRUE, "Updated_At" = NOW() WHERE "id" = %s',
                [int(asset_id)],
            )
        return True
    finally:
        conn.close()
