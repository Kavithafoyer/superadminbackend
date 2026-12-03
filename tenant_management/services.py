import re
import logging
from django.db import connections
from django.db.models import Q
from django.conf import settings
from psycopg2 import sql

logger = logging.getLogger(__name__)

BASE_DOMAIN = "pegatto.com"

# Standard product code to subdomain slug mapping
PRODUCT_SUBDOMAIN_MAP = {
    'CRM': 'crm',
    'PEGATTOCRM': 'crm',
    'HRM': 'hrm',
    'FELIX': 'hrm',
    'BOLTMM': 'bolt',
    'BOLT': 'bolt',
    'QINTRASA': 'qintrasa',
    'QINTRA': 'qintrasa',
    'RETAIL': 'retail',
    'EDUCATION': 'education',
    'IT': 'it',
    'REALESTATE': 'realestate',
}

# Standard product code to DATABASES connection alias mapping
PRODUCT_DB_ALIAS_MAP = {
    'CRM': 'Product_CRM',
    'PEGATTOCRM': 'Product_CRM',
    'HRM': 'Product_FelixHR',
    'FELIX': 'Product_FelixHR',
    'BOLTMM': 'Product_Bolt',
    'BOLT': 'Product_Bolt',
    'QINTRASA': 'Product_Qintra',
    'QINTRA': 'Product_Qintra',
}


def normalize_product_code(product) -> str:
    """
    Extracts and normalizes product code from:
    - ProductMaster instance
    - Integer ID (looks up ProductMaster)
    - String code/name (e.g. 'CRM', 'HRM', 'boltMM')
    """
    if not product:
        return 'CRM'

    if hasattr(product, 'Product_Code') and product.Product_Code:
        return str(product.Product_Code).strip().upper()

    if isinstance(product, int):
        try:
            from CRMSuperAdmin.models import ProductMaster
            p = ProductMaster.objects.filter(id=product).first()
            if p and p.Product_Code:
                return str(p.Product_Code).strip().upper()
        except Exception as e:
            logger.warning(f"Failed to lookup ProductMaster by ID {product}: {e}")

    code_str = str(product).strip()
    if code_str.isdigit():
        try:
            from CRMSuperAdmin.models import ProductMaster
            p = ProductMaster.objects.filter(id=int(code_str)).first()
            if p and p.Product_Code:
                return str(p.Product_Code).strip().upper()
        except Exception:
            pass

    return code_str.upper()


def resolve_product_subdomain(tenant_slug: str, product=None, base_domain: str = BASE_DOMAIN) -> str:
    """
    Generates standard product-specific subdomain:
    - CRM    -> <tenant_slug>.crm.pegatto.com
    - HRM    -> <tenant_slug>.hrm.pegatto.com
    - boltMM -> <tenant_slug>.bolt.pegatto.com
    """
    if not tenant_slug:
        return ""

    tenant_slug = str(tenant_slug).strip().lower()

    if tenant_slug.endswith(f".{base_domain}"):
        return tenant_slug

    prod_code = normalize_product_code(product)
    subdomain_slug = PRODUCT_SUBDOMAIN_MAP.get(prod_code, prod_code.lower())

    cleaned_slug = re.sub(r'^(https?://)', '', tenant_slug)
    cleaned_slug = re.sub(r'[^a-z0-9\-]', '', cleaned_slug)
    cleaned_slug = cleaned_slug.strip('-')

    if cleaned_slug.endswith(f".{subdomain_slug}"):
        cleaned_slug = cleaned_slug[:-len(f".{subdomain_slug}")]
    elif cleaned_slug.endswith(f"-{subdomain_slug}"):
        cleaned_slug = cleaned_slug[:-len(f"-{subdomain_slug}")]

    return f"{cleaned_slug}.{subdomain_slug}.{base_domain}"


def get_product_db_alias(product) -> str:
    """
    Returns the Django settings.DATABASES alias for the product:
    - CRM (Education, Realestate, Retails, IT) -> Product_CRM (69.30.247.77)
    - HRM                                      -> Product_FelixHR (69.197.176.205)
    - BoltMM                                   -> Product_Bolt (209.209.40.238)
    - Qintra                                   -> Product_Qintra (163.123.181.180)
    Defaults to 'default' if the product is unspecified or alias is not configured.
    """
    if not product:
        return 'default'

    raw = str(getattr(product, 'Product_Name', None) or getattr(product, 'Product_Code', None) or product).strip().lower()
    if 'hrm' in raw or 'people' in raw or 'felix' in raw:
        alias = 'Product_FelixHR'
    elif 'bolt' in raw or raw == 'mm':
        alias = 'Product_Bolt'
    elif 'qintra' in raw or 'quality' in raw or 'qualiy' in raw:
        alias = 'Product_Qintra'
    elif any(k in raw for k in ('crm', 'education', 'realestate', 'real estate', 'retail', 'it')):
        alias = 'Product_CRM'
    else:
        code = normalize_product_code(product)
        alias = PRODUCT_DB_ALIAS_MAP.get(code, 'Product_CRM')

    if alias in settings.DATABASES:
        return alias
    return 'default'


def sanitize_database_name(raw_name: str) -> str:
    """
    Sanitizes string to a valid PostgreSQL identifier.
    """
    cleaned = re.sub(r'[^a-zA-Z0-9_]', '_', str(raw_name).strip().lower())
    if cleaned and cleaned[0].isdigit():
        cleaned = f"t_{cleaned}"
    return cleaned[:63]


def create_tenant_database_on_server(db_name: str, product=None, template_alias: str = None) -> tuple[bool, dict]:
    """
    Idempotently creates a new PostgreSQL database on the product's designated DB server.
    Returns (success: bool, info: dict).
    """
    safe_db_name = sanitize_database_name(db_name)
    alias = template_alias or (get_product_db_alias(product) if product else 'default')
    if alias not in settings.DATABASES:
        alias = 'default'

    conn = connections[alias]
    db_host = conn.settings_dict.get('HOST', '')
    info = {
        'database_name': safe_db_name,
        'db_alias': alias,
        'db_host': db_host,
        'already_exists': False,
        'error': None,
    }

    try:
        conn.ensure_connection()
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT 1 FROM pg_catalog.pg_database WHERE datname = %s",
                [safe_db_name]
            )
            if cursor.fetchone():
                logger.info(f"Database '{safe_db_name}' already exists on {alias} ({db_host}), skipping creation.")
                info['already_exists'] = True
                return True, info

        old_autocommit = conn.connection.autocommit
        try:
            conn.connection.autocommit = True
            with conn.connection.cursor() as cursor:
                cursor.execute(f'CREATE DATABASE "{safe_db_name}"')
                logger.info(f"Successfully created database '{safe_db_name}' on {alias} ({db_host}).")
            return True, info
        finally:
            conn.connection.autocommit = old_autocommit
    except Exception as e:
        logger.error(f"Failed to create database '{safe_db_name}' on {alias} ({db_host}): {e}")
        info['error'] = str(e)
        return False, info


def create_tenant_database(db_name: str, product=None, template_alias: str = None) -> bool:
    """
    Idempotently creates a new PostgreSQL database for a tenant on the appropriate product server.
    """
    ok, _ = create_tenant_database_on_server(db_name, product=product, template_alias=template_alias)
    return ok


def _find_pg_bin(tool_name: str):
    """Locate the newest PostgreSQL CLI binary (`psql`, `pg_restore`, etc.) on PATH or Windows install dirs."""
    import glob
    import os
    import re
    import shutil
    import subprocess

    candidates = []
    on_path = shutil.which(tool_name)
    if on_path:
        candidates.append(on_path)

    if os.name == 'nt':
        patterns = [
            rf"C:\Program Files\pgAdmin 4\runtime\{tool_name}.exe",
            rf"C:\Program Files\pgAdmin 4\*\runtime\{tool_name}.exe",
            rf"C:\Program Files\PostgreSQL\*\bin\{tool_name}.exe",
        ]
        for pattern in patterns:
            for path in glob.glob(pattern):
                if os.path.isfile(path) and path not in candidates:
                    candidates.append(path)

    def _version_key(bin_path: str) -> tuple:
        try:
            out = subprocess.check_output([bin_path, '--version'], text=True, timeout=5, stderr=subprocess.STDOUT)
            m = re.search(r'(\d+)(?:\.(\d+))?', out)
            if m:
                return (int(m.group(1)), int(m.group(2) or 0))
        except Exception:
            pass
        return (0, 0)

    if not candidates:
        return None
    candidates.sort(key=_version_key, reverse=True)
    return candidates[0]


def _connect_pg(dbname: str, user: str, password: str, host: str, port: str):
    """Open an autocommit PostgreSQL connection using psycopg2 (or psycopg v3 as fallback)."""
    try:
        import psycopg2
        conn = psycopg2.connect(
            dbname=dbname,
            user=user,
            password=password,
            host=host,
            port=port,
            connect_timeout=15,
        )
        conn.autocommit = True
        return conn, 'psycopg2'
    except ImportError:
        import psycopg
        conn = psycopg.connect(
            dbname=dbname,
            user=user,
            password=password,
            host=host,
            port=port,
            autocommit=True,
            connect_timeout=15,
        )
        return conn, 'psycopg'


def restore_tenant_sql_backup(
    db_name: str,
    sql_content: str = None,
    sql_file_path: str = None,
    product=None,
    template_alias: str = None,
) -> tuple[bool, dict]:
    """
    Executes a backup .sql (plain SQL or PostgreSQL custom-format PGDMP) against the tenant database.
    Uses `pg_restore` for PGDMP dumps, `psql` CLI for plain SQL scripts, falling back to `psycopg2`/`psycopg`.
    """
    import os
    import subprocess
    import tempfile

    safe_db_name = sanitize_database_name(db_name)
    alias = template_alias or (get_product_db_alias(product) if product else 'default')
    if alias not in settings.DATABASES:
        alias = 'default'

    db_cfg = settings.DATABASES[alias]
    db_host = db_cfg.get('HOST', 'localhost')
    db_port = str(db_cfg.get('PORT', '5432'))
    db_user = db_cfg.get('USER', 'postgres')
    db_password = db_cfg.get('PASSWORD', '')

    info = {
        'database_name': safe_db_name,
        'db_alias': alias,
        'db_host': db_host,
        'method': None,
        'error': None,
    }

    if sql_content is None and sql_file_path:
        if not os.path.isfile(sql_file_path):
            info['error'] = f"Backup SQL file not found: {sql_file_path}"
            return False, info

        with open(sql_file_path, 'rb') as fh:
            header = fh.read(5)

        if header == b'PGDMP':
            pg_restore_bin = _find_pg_bin('pg_restore')
            info['method'] = 'pg_restore'
            if not pg_restore_bin:
                info['error'] = "Backup is a PostgreSQL custom-format dump (PGDMP), but `pg_restore` was not found."
                return False, info
            try:
                from contextlib import closing
                conn, _ = _connect_pg(safe_db_name, db_user, db_password, db_host, db_port)
                with closing(conn):
                    with conn.cursor() as cur:
                        cur.execute('DROP SCHEMA IF EXISTS public CASCADE; CREATE SCHEMA public;')

                env = os.environ.copy()
                env['PGPASSWORD'] = str(db_password)
                proc = subprocess.run(
                    [
                        pg_restore_bin,
                        '--clean',
                        '--if-exists',
                        '--no-owner',
                        '--no-acl',
                        '-j', '4',
                        '-h', str(db_host),
                        '-p', db_port,
                        '-U', str(db_user),
                        '-d', safe_db_name,
                        sql_file_path,
                    ],
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=900,
                    check=False,
                )
                if proc.returncode != 0:
                    info['error'] = (proc.stderr or proc.stdout or f"pg_restore exited with code {proc.returncode}")[-1500:]
                    return False, info
                return True, info
            except Exception as e:
                info['error'] = str(e)
                return False, info

        with open(sql_file_path, 'r', encoding='utf-8', errors='replace') as fh:
            sql_content = fh.read()

    if not sql_content or not sql_content.strip():
        info['error'] = "Backup SQL file is empty."
        return False, info

    # Strip pg_dump database-level meta commands so restore runs strictly inside safe_db_name
    cleaned_lines = []
    for line in sql_content.splitlines():
        stripped = line.strip()
        upper = stripped.upper()
        if (
            stripped.startswith('\\connect')
            or stripped.startswith('\\c ')
            or upper.startswith('CREATE DATABASE ')
            or upper.startswith('DROP DATABASE ')
        ):
            continue
        cleaned_lines.append(line)
    cleaned_sql = '\n'.join(cleaned_lines)

    psql_bin = _find_pg_bin('psql')
    if psql_bin:
        tmp_path = None
        try:
            with tempfile.NamedTemporaryFile('w', suffix='.sql', delete=False, encoding='utf-8') as tmp:
                tmp.write(cleaned_sql)
                tmp_path = tmp.name

            env = os.environ.copy()
            env['PGPASSWORD'] = str(db_password)
            proc = subprocess.run(
                [
                    psql_bin,
                    '-h', str(db_host),
                    '-p', db_port,
                    '-U', str(db_user),
                    '-d', safe_db_name,
                    '-v', 'ON_ERROR_STOP=1',
                    '-f', tmp_path,
                ],
                env=env,
                capture_output=True,
                text=True,
                timeout=900,
                check=False,
            )
            info['method'] = 'psql'
            if proc.returncode != 0:
                info['error'] = (proc.stderr or proc.stdout or f"psql exited with code {proc.returncode}")[-1500:]
                return False, info
            return True, info
        except Exception as e:
            info['method'] = 'psql'
            info['error'] = str(e)
            return False, info
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass

    # Fallback: execute SQL directly with psycopg2/psycopg
    from contextlib import closing
    try:
        conn, driver_name = _connect_pg(safe_db_name, db_user, db_password, db_host, db_port)
        info['method'] = driver_name
        with closing(conn):
            with conn.cursor() as cur:
                cur.execute(cleaned_sql)
        return True, info
    except Exception as e:
        info['method'] = info['method'] or 'psycopg2'
        info['error'] = str(e)
        return False, info


import threading
import time as _time

_MIGRATION_JOBS: dict[int, dict] = {}
_MIGRATION_PROCS: dict[int, object] = {}
_MIGRATION_LOCK = threading.RLock()


def cancel_tenant_sql_migration_job(pipeline_id: int) -> dict:
    """Cancels an active or stuck migration job, kills its subprocess, and persists cancelled state."""
    from django.utils import timezone

    now_iso = timezone.now().isoformat()
    proc_to_kill = None
    db_state = None
    with _MIGRATION_LOCK:
        has_mem = pipeline_id in _MIGRATION_JOBS
    if not has_mem:
        db_state = get_migration_job_state(pipeline_id) or {}

    with _MIGRATION_LOCK:
        proc_to_kill = _MIGRATION_PROCS.pop(pipeline_id, None)
        job = _MIGRATION_JOBS.get(pipeline_id)
        if not job:
            job = dict(db_state or {})
            job.setdefault('pipeline_id', pipeline_id)
            job.setdefault('logs', [])
            _MIGRATION_JOBS[pipeline_id] = job
        job['status'] = 'cancelled'
        job['current_object'] = 'Migration cancelled by user.'
        job['finished_at'] = now_iso
        job['updated_at'] = now_iso
        job['error'] = 'Cancelled by user.'
        job['logs'].append(f"[{now_iso}] Migration cancelled by user.")
        if len(job['logs']) > 200:
            del job['logs'][:len(job['logs']) - 200]
        job['seq'] = int(job.get('seq') or 0) + 1
        snap = dict(job, logs=list(job['logs']))

    if proc_to_kill is not None:
        try:
            proc_to_kill.terminate()
            try:
                proc_to_kill.wait(timeout=3)
            except Exception:
                proc_to_kill.kill()
        except Exception:
            pass

    _persist_migration_job_to_db(pipeline_id, snap, cancelled=True)
    return snap


def get_migration_job_state(pipeline_id: int) -> dict | None:
    """Returns the latest live migration job state from memory or DB checklist_data."""
    with _MIGRATION_LOCK:
        job = _MIGRATION_JOBS.get(pipeline_id)
        if job:
            return dict(job, logs=list(job.get('logs', [])))

    from tenant_management.models import TenantOnboardingPipeline
    pipeline = TenantOnboardingPipeline.objects.filter(id=pipeline_id).first()
    if not pipeline:
        return None
    job = (pipeline.checklist_data or {}).get('migration_job')
    return dict(job) if isinstance(job, dict) else None


def _persist_migration_job_to_db(
    pipeline_id: int,
    snapshot: dict,
    completed: bool = False,
    failed: bool = False,
    cancelled: bool = False,
):
    """Persists migration job progress (and final completion/failure state) to TenantOnboardingPipeline."""
    from django.db import close_old_connections
    from django.utils import timezone
    from tenant_management.models import TenantOnboardingPipeline

    close_old_connections()
    try:
        pipeline = TenantOnboardingPipeline.objects.filter(id=pipeline_id).first()
        if not pipeline:
            return
        checklist = dict(pipeline.checklist_data or {})
        step_timestamps = dict(checklist.get('step_timestamps') or {})
        # Keep DB checklist compact (last 60 log lines)
        db_job = dict(snapshot)
        db_job['logs'] = list(snapshot.get('logs', []))[-60:]
        checklist['migration_job'] = db_job

        update_fields = ['checklist_data', 'updated_at']
        if completed:
            checklist['migrations_completed'] = True
            checklist['sample_data_seeded'] = True
            checklist['backup_sql_filename'] = snapshot.get('backup_filename')
            checklist['migration_method'] = snapshot.get('method')
            checklist['migration_db_host'] = snapshot.get('db_host')
            step_timestamps['step_3'] = timezone.now().isoformat()
            checklist['step_timestamps'] = step_timestamps
            checklist['last_completed_step'] = max(int(checklist.get('last_completed_step') or 0), 3)
            pipeline.migration_status = 'Completed'
            update_fields.append('migration_status')
            if pipeline.step_progress < 80:
                pipeline.current_step = 'Admin Setup'
                pipeline.step_progress = 80
                update_fields.extend(['current_step', 'step_progress'])
            if pipeline.provisioning_status not in ['Ready to Activate', 'Activated']:
                pipeline.provisioning_status = 'Configuring'
                update_fields.append('provisioning_status')
        elif failed:
            pipeline.migration_status = 'Failed'
            update_fields.append('migration_status')
        elif cancelled:
            checklist['migrations_completed'] = False
            pipeline.migration_status = 'Cancelled'
            update_fields.append('migration_status')

        pipeline.checklist_data = checklist
        pipeline.save(update_fields=update_fields)
    finally:
        close_old_connections()


def _count_pgdmp_objects(pg_restore_bin: str, sql_file_path: str) -> int:
    import subprocess
    try:
        proc = subprocess.run(
            [pg_restore_bin, '--list', sql_file_path],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout:
            return sum(
                1 for line in proc.stdout.splitlines()
                if line.strip() and not line.lstrip().startswith(';')
            )
    except Exception:
        pass
    return 0


def start_tenant_sql_migration_job(
    pipeline,
    sql_content: str = None,
    sql_file_path: str = None,
    backup_filename: str = None,
) -> dict:
    """
    Launches SQL migration in a background daemon thread so it continues even if
    the user navigates away, while streaming live progress & logs.
    """
    import os
    import subprocess
    import tempfile
    from contextlib import closing
    from django.utils import timezone

    pipeline_id = pipeline.id
    with _MIGRATION_LOCK:
        existing = _MIGRATION_JOBS.get(pipeline_id)
        if existing and existing.get('status') == 'running':
            return dict(existing, logs=list(existing.get('logs', [])))

    safe_db_name = sanitize_database_name(pipeline.database_name)
    alias = get_product_db_alias(pipeline.product_name) if pipeline.product_name else 'default'
    if alias not in settings.DATABASES:
        alias = 'default'

    db_cfg = settings.DATABASES[alias]
    db_host = db_cfg.get('HOST', 'localhost')
    db_port = str(db_cfg.get('PORT', '5432'))
    db_user = db_cfg.get('USER', 'postgres')
    db_password = db_cfg.get('PASSWORD', '')

    temp_override_path = None
    if sql_content is not None and not sql_file_path:
        with tempfile.NamedTemporaryFile('w', suffix='.sql', delete=False, encoding='utf-8') as tmp:
            tmp.write(sql_content)
            temp_override_path = tmp.name
        sql_file_path = temp_override_path

    is_pgdmp = False
    total_objects = 0
    if sql_file_path and os.path.isfile(sql_file_path):
        with open(sql_file_path, 'rb') as fh:
            is_pgdmp = fh.read(5) == b'PGDMP'
        if is_pgdmp:
            pg_restore_bin = _find_pg_bin('pg_restore')
            if pg_restore_bin:
                total_objects = _count_pgdmp_objects(pg_restore_bin, sql_file_path)

    now_iso = timezone.now().isoformat()
    initial_job = {
        'status': 'running',
        'pipeline_id': pipeline_id,
        'database_name': safe_db_name,
        'db_alias': alias,
        'db_host': db_host,
        'method': 'pg_restore' if is_pgdmp else 'psql',
        'backup_filename': backup_filename or (os.path.basename(sql_file_path) if sql_file_path else ''),
        'total_objects': total_objects,
        'restored_count': 0,
        'progress_pct': 2 if total_objects else 5,
        'current_object': 'Initializing migration...',
        'started_at': now_iso,
        'updated_at': now_iso,
        'finished_at': None,
        'error': None,
        'seq': 1,
        'logs': [f"[{now_iso}] Starting migration for {safe_db_name} on {alias} ({db_host})..."],
    }

    with _MIGRATION_LOCK:
        _MIGRATION_JOBS[pipeline_id] = initial_job

    _persist_migration_job_to_db(pipeline_id, initial_job)

    def _append_log(line: str, is_progress_line: bool = False):
        ts = timezone.now().isoformat()
        with _MIGRATION_LOCK:
            job = _MIGRATION_JOBS[pipeline_id]
            logs = job['logs']
            logs.append(line)
            if len(logs) > 200:
                del logs[:len(logs) - 200]
            if is_progress_line:
                job['restored_count'] += 1
                if job['total_objects'] > 0:
                    pct = int((job['restored_count'] / job['total_objects']) * 95)
                    job['progress_pct'] = max(job['progress_pct'], min(98, pct))
            job['current_object'] = line[:160]
            job['updated_at'] = ts
            job['seq'] += 1
            return dict(job, logs=list(logs))

    def _worker():
        last_db_sync = _time.monotonic()
        temp_clean_sql = None
        temp_toc_list = None
        try:
            if is_pgdmp:
                pg_restore_bin = _find_pg_bin('pg_restore')
                if not pg_restore_bin:
                    raise RuntimeError("Backup is a PostgreSQL custom-format dump (PGDMP), but `pg_restore` was not found.")

                _append_log("Resetting public schema before pg_restore...")
                conn, _ = _connect_pg(safe_db_name, db_user, db_password, db_host, db_port)
                with closing(conn):
                    with conn.cursor() as cur:
                        cur.execute('DROP SCHEMA IF EXISTS public CASCADE; CREATE SCHEMA public;')

                # Build a filtered TOC list excluding `SCHEMA - public` so we don't need `--clean --if-exists`
                # (which otherwise doubles network round-trips with 2,000+ unnecessary DROP statements).
                toc_proc = subprocess.run(
                    [pg_restore_bin, '--list', sql_file_path],
                    capture_output=True,
                    text=True,
                    timeout=30,
                    check=False,
                )
                use_list_args = []
                if toc_proc.returncode == 0 and toc_proc.stdout:
                    filtered_toc = [
                        line for line in toc_proc.stdout.splitlines()
                        if not (' SCHEMA - public ' in f' {line} ' or ' COMMENT - SCHEMA public ' in f' {line} ')
                    ]
                    with tempfile.NamedTemporaryFile('w', suffix='.toc', delete=False, encoding='utf-8') as toc_f:
                        toc_f.write('\n'.join(filtered_toc) + '\n')
                        temp_toc_list = toc_f.name
                    use_list_args = ['--use-list', temp_toc_list]

                env = os.environ.copy()
                env['PGPASSWORD'] = str(db_password)
                cmd = [
                    pg_restore_bin,
                    '--verbose',
                    '--no-owner',
                    '--no-acl',
                    '-j', '16',
                    *use_list_args,
                    '-h', str(db_host),
                    '-p', db_port,
                    '-U', str(db_user),
                    '-d', safe_db_name,
                    sql_file_path,
                ]
                _append_log(f"Running pg_restore (-j 16) on {safe_db_name}...")
                proc = subprocess.Popen(
                    cmd,
                    env=env,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    errors='replace',
                    bufsize=1,
                )
                with _MIGRATION_LOCK:
                    _MIGRATION_PROCS[pipeline_id] = proc
                recent_err = []
                for raw_line in proc.stdout:
                    line = raw_line.rstrip()
                    if not line:
                        continue
                    is_obj = any(k in line for k in ('creating ', 'processing data for ', 'executing ', 'setting ', 'dropping '))
                    snap = _append_log(line, is_progress_line=is_obj)
                    recent_err.append(line)
                    if len(recent_err) > 25:
                        recent_err.pop(0)
                    now_m = _time.monotonic()
                    if now_m - last_db_sync >= 1.5:
                        _persist_migration_job_to_db(pipeline_id, snap)
                        last_db_sync = now_m
                rc = proc.wait(timeout=900)
                if rc != 0:
                    err_lines = [l for l in recent_err if 'error:' in l.lower()]
                    only_tx_timeout = (
                        len(err_lines) > 0
                        and all('transaction_timeout' in l for l in err_lines)
                    )
                    if not only_tx_timeout:
                        raise RuntimeError('\n'.join(recent_err[-10:]) or f"pg_restore exited with code {rc}")
            else:
                with open(sql_file_path, 'r', encoding='utf-8', errors='replace') as fh:
                    raw_sql = fh.read()
                cleaned_lines = []
                for line in raw_sql.splitlines():
                    stripped = line.strip()
                    upper = stripped.upper()
                    if (
                        stripped.startswith('\\connect')
                        or stripped.startswith('\\c ')
                        or upper.startswith('CREATE DATABASE ')
                        or upper.startswith('DROP DATABASE ')
                    ):
                        continue
                    cleaned_lines.append(line)
                cleaned_sql = '\n'.join(cleaned_lines)

                psql_bin = _find_pg_bin('psql')
                if psql_bin:
                    with tempfile.NamedTemporaryFile('w', suffix='.sql', delete=False, encoding='utf-8') as tmp:
                        tmp.write(cleaned_sql)
                        temp_clean_sql = tmp.name
                    env = os.environ.copy()
                    env['PGPASSWORD'] = str(db_password)
                    proc = subprocess.Popen(
                        [
                            psql_bin,
                            '-h', str(db_host),
                            '-p', db_port,
                            '-U', str(db_user),
                            '-d', safe_db_name,
                            '-v', 'ON_ERROR_STOP=1',
                            '-f', temp_clean_sql,
                        ],
                        env=env,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT,
                        text=True,
                        errors='replace',
                        bufsize=1,
                    )
                    with _MIGRATION_LOCK:
                        _MIGRATION_PROCS[pipeline_id] = proc
                    recent_err = []
                    for raw_line in proc.stdout:
                        line = raw_line.rstrip()
                        if not line:
                            continue
                        snap = _append_log(line, is_progress_line=True)
                        recent_err.append(line)
                        if len(recent_err) > 25:
                            recent_err.pop(0)
                        now_m = _time.monotonic()
                        if now_m - last_db_sync >= 1.5:
                            _persist_migration_job_to_db(pipeline_id, snap)
                            last_db_sync = now_m
                    rc = proc.wait(timeout=900)
                    if rc != 0:
                        raise RuntimeError('\n'.join(recent_err[-10:]) or f"psql exited with code {rc}")
                else:
                    conn, driver_name = _connect_pg(safe_db_name, db_user, db_password, db_host, db_port)
                    with _MIGRATION_LOCK:
                        _MIGRATION_JOBS[pipeline_id]['method'] = driver_name
                    _append_log(f"Executing SQL via {driver_name}...")
                    with closing(conn):
                        with conn.cursor() as cur:
                            cur.execute(cleaned_sql)

            done_ts = timezone.now().isoformat()
            with _MIGRATION_LOCK:
                job = _MIGRATION_JOBS[pipeline_id]
                if job.get('status') == 'cancelled':
                    return
                job['status'] = 'completed'
                job['progress_pct'] = 100
                job['current_object'] = 'Migration completed successfully.'
                job['finished_at'] = done_ts
                job['updated_at'] = done_ts
                job['logs'].append(f"[{done_ts}] Migration completed successfully.")
                job['seq'] += 1
                final_snap = dict(job, logs=list(job['logs']))
            _persist_migration_job_to_db(pipeline_id, final_snap, completed=True)
        except Exception as exc:
            err_ts = timezone.now().isoformat()
            with _MIGRATION_LOCK:
                job = _MIGRATION_JOBS[pipeline_id]
                if job.get('status') == 'cancelled':
                    return
                job['status'] = 'failed'
                job['error'] = str(exc)[-1500:]
                job['current_object'] = 'Migration failed.'
                job['finished_at'] = err_ts
                job['updated_at'] = err_ts
                job['logs'].append(f"[{err_ts}] ERROR: {job['error']}")
                job['seq'] += 1
                fail_snap = dict(job, logs=list(job['logs']))
            _persist_migration_job_to_db(pipeline_id, fail_snap, failed=True)
        finally:
            with _MIGRATION_LOCK:
                _MIGRATION_PROCS.pop(pipeline_id, None)
            for path in (temp_override_path, temp_clean_sql, temp_toc_list):
                if path and os.path.exists(path):
                    try:
                        os.remove(path)
                    except OSError:
                        pass

    thread = threading.Thread(target=_worker, name=f"tenant-mig-{pipeline_id}", daemon=True)
    thread.start()
    return dict(initial_job)


def _get_sql_backups_dir() -> str:
    import os
    from django.conf import settings as dj_settings
    backups_dir = os.path.join(dj_settings.BASE_DIR, 'tenant_management', 'sql_backups')
    os.makedirs(backups_dir, exist_ok=True)
    return backups_dir


def _product_sql_slug(product_name: str) -> str:
    cleaned = re.sub(r'[^a-z0-9]+', '_', str(product_name or '').strip().lower()).strip('_')
    return cleaned or 'default_product'


def _load_sql_manifest() -> dict:
    import json
    import os
    manifest_path = os.path.join(_get_sql_backups_dir(), 'manifest.json')
    if not os.path.isfile(manifest_path):
        return {}
    try:
        with open(manifest_path, 'r', encoding='utf-8') as fh:
            data = json.load(fh)
            return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save_sql_manifest(manifest: dict) -> None:
    import json
    import os
    manifest_path = os.path.join(_get_sql_backups_dir(), 'manifest.json')
    with open(manifest_path, 'w', encoding='utf-8') as fh:
        json.dump(manifest, fh, indent=2)


def save_product_sql_backup(product_name: str, uploaded_file, product_id=None) -> dict:
    """
    Saves a product's backup .sql file into tenant_management/sql_backups/<slug>.sql
    and updates manifest.json.
    """
    import os
    from django.utils import timezone

    slug = _product_sql_slug(product_name)
    backups_dir = _get_sql_backups_dir()
    dest_path = os.path.join(backups_dir, f"{slug}.sql")

    content_bytes = uploaded_file.read()
    with open(dest_path, 'wb') as fh:
        fh.write(content_bytes)

    manifest = _load_sql_manifest()
    entry = {
        'slug': slug,
        'product_id': product_id,
        'product_name': product_name,
        'original_filename': getattr(uploaded_file, 'name', f"{slug}.sql"),
        'stored_filename': f"{slug}.sql",
        'file_path': dest_path,
        'size_bytes': len(content_bytes),
        'updated_at': timezone.now().isoformat(),
    }
    manifest[slug] = entry
    _save_sql_manifest(manifest)
    return entry


def get_product_sql_backup_info(product_name: str) -> dict | None:
    """
    Returns saved SQL backup metadata + file_path for a product, or None if not uploaded.
    """
    import os
    slug = _product_sql_slug(product_name)
    manifest = _load_sql_manifest()
    entry = manifest.get(slug)
    if entry and entry.get('file_path') and os.path.isfile(entry['file_path']):
        return entry

    fallback_path = os.path.join(_get_sql_backups_dir(), f"{slug}.sql")
    if os.path.isfile(fallback_path):
        return {
            'slug': slug,
            'product_name': product_name,
            'original_filename': f"{slug}.sql",
            'stored_filename': f"{slug}.sql",
            'file_path': fallback_path,
            'size_bytes': os.path.getsize(fallback_path),
            'updated_at': None,
        }
    return None


def create_tenant_admin_credentials(
    db_name: str,
    admin_email: str,
    admin_username: str,
    admin_password: str,
    product=None,
    template_alias: str = None,
) -> tuple[bool, dict]:
    """
    Creates or updates the initial admin user in the tenant's PostgreSQL database
    (checking `authapp_user` or `auth_user` if migrated) on the product's DB server.
    """
    from django.contrib.auth.hashers import make_password
    from django.utils import timezone

    safe_db_name = sanitize_database_name(db_name)
    alias = template_alias or (get_product_db_alias(product) if product else 'default')
    if alias not in settings.DATABASES:
        alias = 'default'

    db_cfg = settings.DATABASES[alias]
    db_host = db_cfg.get('HOST', 'localhost')
    db_port = str(db_cfg.get('PORT', '5432'))
    db_user = db_cfg.get('USER', 'postgres')
    db_password = db_cfg.get('PASSWORD', '')

    info = {
        'database_name': safe_db_name,
        'db_alias': alias,
        'db_host': db_host,
        'seeded_table': None,
        'error': None,
    }

    hashed_pw = make_password(admin_password)
    now_ts = timezone.now()

    from contextlib import closing
    try:
        conn, _ = _connect_pg(safe_db_name, db_user, db_password, db_host, db_port)
        with closing(conn):
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT table_name
                    FROM information_schema.tables
                    WHERE table_schema = 'public'
                      AND table_name IN ('authapp_user', 'auth_user')
                    ORDER BY CASE table_name WHEN 'authapp_user' THEN 1 ELSE 2 END
                    LIMIT 1
                    """
                )
                row = cur.fetchone()
                if not row:
                    return True, info

                table_name = row[0]
                info['seeded_table'] = table_name
                cur.execute(f'SELECT id FROM "{table_name}" WHERE username = %s LIMIT 1', [admin_username])
                existing = cur.fetchone()
                if existing:
                    cur.execute(
                        f'UPDATE "{table_name}" SET email = %s, password = %s, is_superuser = TRUE, is_staff = TRUE, is_active = TRUE WHERE id = %s',
                        [admin_email, hashed_pw, existing[0]],
                    )
                else:
                    cur.execute(
                        f"""
                        INSERT INTO "{table_name}"
                            (password, is_superuser, username, first_name, last_name, email, is_staff, is_active, date_joined)
                        VALUES (%s, TRUE, %s, '', '', %s, TRUE, TRUE, %s)
                        """,
                        [hashed_pw, admin_username, admin_email, now_ts],
                    )
        return True, info
    except Exception as e:
        logger.error(f"Failed to create admin credentials in '{safe_db_name}' ({db_host}): {e}")
        info['error'] = str(e)
        return False, info


def get_request_product_id(request):
    """
    Extracts product scope id from request headers, query params, or body.
    """
    raw_val = None
    if hasattr(request, 'query_params'):
        raw_val = (
            request.query_params.get('product_id') or
            request.query_params.get('Product_Id') or
            request.query_params.get('product') or
            request.query_params.get('product_code')
        )
    if not raw_val and hasattr(request, 'data') and isinstance(request.data, dict):
        raw_val = (
            request.data.get('product_id') or
            request.data.get('Product_Id') or
            request.data.get('product') or
            request.data.get('product_code')
        )
    if not raw_val and hasattr(request, 'headers'):
        headers = request.headers
        raw_val = (
            headers.get('X-Product-Id') or
            headers.get('X-Product-Code') or
            headers.get('x-product-id') or
            headers.get('x-product-code')
        )
    if not raw_val and hasattr(request, 'META'):
        raw_val = request.META.get('HTTP_X_PRODUCT_ID') or request.META.get('HTTP_X_PRODUCT_CODE')

    if not raw_val or str(raw_val).strip().lower() in ('', 'all', 'null', 'undefined', '0'):
        return None

    raw_val = str(raw_val).strip()
    if raw_val.isdigit():
        return int(raw_val)

    try:
        from CRMSuperAdmin.models import ProductMaster
        prod = ProductMaster.objects.filter(
            Q(Product_Code__iexact=raw_val) | Q(Product_Name__iexact=raw_val)
        ).first()
        if prod:
            return prod.id
    except Exception:
        pass

    return None


def filter_by_product(queryset, request, field_override=None):
    """
    Applies product scoping filter on a Django queryset if a specific product is selected in request.
    """
    prod_id = get_request_product_id(request)
    if not prod_id:
        return queryset

    model = getattr(queryset, 'model', None)
    model_name = model.__name__ if model else ''

    if field_override:
        return queryset.filter(**{field_override: prod_id}).distinct()

    if model_name == 'Plan':
        return queryset.filter(Product_id=prod_id)
    elif model_name == 'AddonMaster':
        return queryset.filter(Products__id=prod_id).distinct()
    elif model_name == 'Invoice':
        return queryset.filter(
            Q(Product_Id_id=prod_id) | Q(Products__id=prod_id) | Q(items__Product_Id_id=prod_id)
        ).distinct()
    else:
        if hasattr(model, 'Product_Id'):
            return queryset.filter(Product_Id_id=prod_id)
        elif hasattr(model, 'Product'):
            return queryset.filter(Product_id=prod_id)
        elif hasattr(model, 'Products'):
            return queryset.filter(Products__id=prod_id).distinct()
        return queryset


# ==============================================================================
# LIFECYCLE MANAGEMENT SERVICES
# ==============================================================================

def streamline_instance_provisioning(instance, request_user=None):
    """
    Seamlessly synchronizes all downstream lifecycle stages when an Instance_Creation is provisioned:
    1. Finds matching InstanceRequest and marks InstanceCreatedFlag = True
    2. Links and advances TenantOnboardingPipeline to 'Go-Live' (100% Activated)
    3. Creates or updates TenantLifecycleProfile with status 'Active'
    4. Seeds default TenantResourceQuota records for live telemetry
    """
    from tenant_management.models import (
        InstanceRequest,
        TenantApplication,
        TenantOnboardingPipeline,
        TenantLifecycleProfile,
        TenantResourceQuota,
    )
    from django.utils import timezone

    # 1. Update TenantApplication (Unified primary model)
    app = getattr(instance, 'application', None) or TenantApplication.objects.filter(
        Q(organization_name__iexact=instance.Customer_Name) |
        Q(subscription=instance.Subscription_Id) |
        Q(application_no=instance.Instance_Request_No)
    ).first()
    if app:
        app.is_instance_created = True
        app.instance_created_at = timezone.now()
        app.status = 'Approved'
        app.save(update_fields=['is_instance_created', 'instance_created_at', 'status'])
        if not instance.application:
            instance.application = app
            instance.save(update_fields=['application'])

    # 2. Update legacy InstanceRequest if present
    req = InstanceRequest.objects.filter(
        Q(CustomerName__iexact=instance.Customer_Name) |
        Q(Subscription_Id=instance.Subscription_Id) |
        Q(RequestId=instance.Instance_Request_No)
    ).first()
    if req:
        req.InstanceCreatedFlag = True
        req.InstCreatedDate = timezone.now().date()
        req.save(update_fields=['InstanceCreatedFlag', 'InstCreatedDate'])

    # 3. Advance TenantOnboardingPipeline
    pipeline = TenantOnboardingPipeline.objects.filter(
        Q(tenant_name__iexact=instance.Customer_Name) |
        (Q(application=app) if app else Q()) |
        (Q(instance_request=req) if req else Q())
    ).first()

    if not pipeline:
        pipeline = TenantOnboardingPipeline.objects.create(
            tenant_name=instance.Customer_Name,
            application=app,
            instance_request=req,
            instance_creation=instance,
            current_step='Go-Live',
            step_progress=100,
            provisioning_status='Activated',
            activated_at=timezone.now(),
            checklist_data={
                'domain_configured': True,
                'db_created': True,
                'admin_user_created': True,
                'sample_data_seeded': True,
                'training_completed': True,
            }
        )
    else:
        pipeline.instance_creation = instance
        pipeline.current_step = 'Go-Live'
        pipeline.step_progress = 100
        pipeline.provisioning_status = 'Activated'
        pipeline.activated_at = timezone.now()
        checklist = pipeline.checklist_data or {}
        checklist.update({
            'domain_configured': True,
            'db_created': True,
            'admin_user_created': True,
            'sample_data_seeded': True,
            'training_completed': True,
        })
        pipeline.checklist_data = checklist
        pipeline.save()

    # 3. Create or Update TenantLifecycleProfile
    code = f"TEN-{instance.id:04d}"
    prod_type = (instance.product_type or 'Education').capitalize()
    icon = (
        instance.product_type.lower()
        if instance.product_type and instance.product_type.lower() in ['education', 'it', 'retail', 'real-estate', 'people']
        else 'education'
    )
    profile, _ = TenantLifecycleProfile.objects.update_or_create(
        instance=instance,
        defaults={
            'tenant_code': code,
            'tenant_name': instance.Customer_Name,
            'product_name': prod_type,
            'product_icon': icon,
            'plan_name': 'Standard',
            'status': 'Active',
            'lifecycle_stage': 3,
            'primary_contact_email': instance.Customer_Email or "",
            'since_date': timezone.now().date(),
        }
    )

    # 4. Seed initial TenantResourceQuota records if none exist
    if profile.quotas.count() == 0:
        default_quotas = [
            {'resource': 'Users', 'icon_type': 'users', 'plan_limit': '150', 'current_usage': '1', 'percent_used': 1, 'status': 'Normal'},
            {'resource': 'Students' if icon == 'education' else 'Contacts', 'icon_type': 'students', 'plan_limit': '3,000', 'current_usage': '0', 'percent_used': 0, 'status': 'Normal'},
            {'resource': 'Storage', 'icon_type': 'storage', 'plan_limit': '200 GB', 'current_usage': '0.5 GB', 'percent_used': 1, 'status': 'Normal'},
            {'resource': 'API Calls', 'icon_type': 'api', 'plan_limit': '100,000', 'current_usage': '100', 'percent_used': 1, 'status': 'Normal'},
        ]
        for q in default_quotas:
            TenantResourceQuota.objects.create(tenant=profile, instance=instance, **q)

    return {
        'instance': instance,
        'request': req,
        'pipeline': pipeline,
        'profile': profile,
    }


def sync_existing_instances_to_profiles():
    """
    Ensures every provisioned Instance_Creation record has an associated TenantLifecycleProfile.
    """
    from tenant_management.models import Instance_Creation, TenantLifecycleProfile
    instances = Instance_Creation.objects.filter(Is_Deleted=False)
    created_count = 0
    for inst in instances:
        code = f"TEN-{inst.id:04d}"
        profile, created = TenantLifecycleProfile.objects.get_or_create(
            instance=inst,
            defaults={
                'tenant_code': code,
                'tenant_name': inst.Customer_Name,
                'product_name': inst.product_type.capitalize() if inst.product_type else "Education",
                'product_icon': inst.product_type.lower() if inst.product_type in ['education', 'it', 'retail'] else 'education',
                'plan_name': 'Standard',
                'status': 'Active' if inst.status == 'active' else ('Suspended' if inst.status == 'suspended' else 'Onboarding'),
                'lifecycle_stage': 3 if inst.status == 'active' else 2,
                'primary_contact_email': inst.Customer_Email or "",
            }
        )
        if created:
            created_count += 1
    return created_count


def seed_tenant_initial_data():
    """
    Seeds initial realistic demonstration data for all 5 stages if the tables are empty.
    """
    from tenant_management.models import (
        TenantApplication,
        TenantOnboardingPipeline,
        TenantLifecycleProfile,
        TenantResourceQuota,
        TenantSuspensionRecord,
        TenantExportDeletionJob,
        TenantRetentionSettingModel,
        TenantPolicyVersion,
    )
    from django.utils import timezone
    import datetime

    # 1. Sync Existing Instances
    sync_existing_instances_to_profiles()

    # 2. Seed Applications if empty
    if TenantApplication.objects.count() == 0:
        sample_apps = [
            {
                'application_no': 'pt-1',
                'organization_name': 'Bright Future School',
                'product_name': 'Education',
                'product_icon': 'education',
                'plan_name': 'Standard',
                'status': 'Pending',
                'contact_person': 'Mr. Ramesh Kumar',
                'email': 'ramesh@bfschool.edu.in',
                'mobile': '+91 98400 12345',
                'expected_users': 150,
            },
            {
                'application_no': 'pt-2',
                'organization_name': 'NextGen IT Solutions',
                'product_name': 'IT',
                'product_icon': 'it',
                'plan_name': 'Standard',
                'status': 'Pending',
                'contact_person': 'Ms. Anita Sharma',
                'email': 'anita@nextgenit.io',
                'mobile': '+91 98221 44556',
                'expected_users': 200,
            },
            {
                'application_no': 'pt-3',
                'organization_name': 'City Retail Mart',
                'product_name': 'Retail',
                'product_icon': 'retail',
                'plan_name': 'Professional',
                'status': 'Pending',
                'contact_person': 'Mr. Rajesh Gupta',
                'email': 'rajesh@cityretail.in',
                'mobile': '+91 97112 88990',
                'expected_users': 80,
            },
            {
                'application_no': 'pt-4',
                'organization_name': 'Shree Properties',
                'product_name': 'Real Estate',
                'product_icon': 'real-estate',
                'plan_name': 'Standard',
                'status': 'Pending',
                'contact_person': 'Mr. Vikram Reddy',
                'email': 'vikram@shreeproperties.com',
                'mobile': '+91 99440 33221',
                'expected_users': 90,
            },
            {
                'application_no': 'pt-5',
                'organization_name': 'PeopleFirst Services',
                'product_name': 'People (HRMS)',
                'product_icon': 'people',
                'plan_name': 'Standard',
                'status': 'Pending',
                'contact_person': 'Ms. Sunita Patil',
                'email': 'sunita@peoplefirst.org',
                'mobile': '+91 98555 12345',
                'expected_users': 120,
            },
        ]
        for item in sample_apps:
            TenantApplication.objects.create(**item)

    # 3. Seed Onboarding Pipelines if empty
    if TenantOnboardingPipeline.objects.count() == 0:
        TenantOnboardingPipeline.objects.create(
            tenant_name='NextGen IT Solutions',
            subdomain='nextgenit',
            database_name='tenant_nextgenit',
            admin_email='contact@nextgenit.com',
            admin_username='admin_nextgen',
            current_step='Database Creation',
            step_progress=50,
            provisioning_status='Configuring',
            assigned_lead='Sarah Jenkins',
            checklist_data={
                'subdomain_created': True,
                'database_created': False,
                'migrations_completed': False,
                'admin_created': False,
                'sample_data_seeded': False,
                'go_live_activated': False,
            }
        )
        TenantOnboardingPipeline.objects.create(
            tenant_name='Apex Logistics Global',
            subdomain='apexlogistics',
            database_name='tenant_apexlogistics',
            admin_email='admin@apexlogistics.com',
            admin_username='admin_apex',
            current_step='Migration & Setup',
            step_progress=75,
            provisioning_status='Configuring',
            assigned_lead='Michael Chang',
            checklist_data={
                'subdomain_created': True,
                'database_created': True,
                'migrations_completed': False,
                'admin_created': False,
                'sample_data_seeded': False,
                'go_live_activated': False,
            }
        )

    # 4. Seed Quotas if empty
    if TenantResourceQuota.objects.count() == 0:
        sample_quotas = [
            {'resource': 'Users', 'icon_type': 'users', 'plan_limit': '150', 'current_usage': '142', 'percent_used': 95, 'status': 'Near Limit'},
            {'resource': 'Students', 'icon_type': 'students', 'plan_limit': '3,000', 'current_usage': '2,436', 'percent_used': 81, 'status': 'Normal'},
            {'resource': 'Storage', 'icon_type': 'storage', 'plan_limit': '200 GB', 'current_usage': '180 GB', 'percent_used': 90, 'status': 'Near Limit'},
            {'resource': 'API Calls (Monthly)', 'icon_type': 'api', 'plan_limit': '100,000', 'current_usage': '48,500', 'percent_used': 49, 'status': 'Normal'},
            {'resource': 'Add-ons', 'icon_type': 'addons', 'plan_limit': '10', 'current_usage': '6', 'percent_used': 60, 'status': 'Normal'},
            {'resource': 'Custom Modules', 'icon_type': 'modules', 'plan_limit': '20', 'current_usage': '14', 'percent_used': 70, 'status': 'Normal'},
        ]
        for q in sample_quotas:
            TenantResourceQuota.objects.create(**q)

    # 5. Seed Suspensions if empty
    if TenantSuspensionRecord.objects.count() == 0:
        sample_suspensions = [
            {
                'tenant_name': 'NextGen IT Solutions',
                'status': 'Suspended',
                'suspension_reason': 'Non-payment of subscription',
                'suspended_on': timezone.now().date() - datetime.timedelta(days=10),
            },
            {
                'tenant_name': 'PeopleFirst Services',
                'status': 'Suspended',
                'suspension_reason': 'Subscription overdue for more than 30 days',
                'suspended_on': timezone.now().date() - datetime.timedelta(days=20),
            },
        ]
        for s in sample_suspensions:
            TenantSuspensionRecord.objects.create(**s)

    # 6. Seed Export & Deletion Jobs if empty
    if TenantExportDeletionJob.objects.count() == 0:
        sample_jobs = [
            {
                'job_id': 'exp-1',
                'tenant_name': 'Bright Future School',
                'action': 'Export',
                'data_scope': 'All Data (1.9 GB)',
                'initiated_by': 'N. R. Patnaik',
                'status': 'Completed',
                'file_size': '1.9 GB',
            },
            {
                'job_id': 'exp-2',
                'tenant_name': 'NextGen IT Solutions',
                'action': 'Deletion',
                'data_scope': 'All Tenant Data',
                'initiated_by': 'N. R. Patnaik',
                'status': 'Completed',
                'deletion_type': 'Permanent Purge',
            },
            {
                'job_id': 'exp-3',
                'tenant_name': 'City Retail Mart',
                'action': 'Export',
                'data_scope': 'Business Data (650 MB)',
                'initiated_by': 'Admin User',
                'status': 'Completed',
                'file_size': '650 MB',
            },
            {
                'job_id': 'exp-4',
                'tenant_name': 'Shree Properties',
                'action': 'Deletion',
                'data_scope': 'Users & Roles, Documents',
                'initiated_by': 'Admin User',
                'status': 'Completed',
                'deletion_type': 'Soft Delete',
            },
            {
                'job_id': 'exp-5',
                'tenant_name': 'PeopleFirst Services',
                'action': 'Export',
                'data_scope': 'All Data (2.4 GB)',
                'initiated_by': 'N. R. Patnaik',
                'status': 'Failed',
                'file_size': '2.4 GB',
            },
        ]
        for job in sample_jobs:
            TenantExportDeletionJob.objects.create(**job)

    # 7. Seed Retention Settings if empty
    if TenantRetentionSettingModel.objects.count() == 0:
        sample_retention = [
            {'tenant_name': 'Bright Future School', 'data_retention': '5 Years', 'post_retention_action': 'Permanent Deletion'},
            {'tenant_name': 'NextGen IT Solutions', 'data_retention': '7 Years', 'post_retention_action': 'Archive & Delete'},
            {'tenant_name': 'City Retail Mart', 'data_retention': '5 Years', 'post_retention_action': 'Permanent Deletion'},
            {'tenant_name': 'Shree Properties', 'data_retention': '3 Years', 'post_retention_action': 'Permanent Deletion'},
            {'tenant_name': 'PeopleFirst Services', 'data_retention': '5 Years', 'post_retention_action': 'Archive & Delete'},
        ]
        for r in sample_retention:
            TenantRetentionSettingModel.objects.create(**r)

    # 8. Seed Policy Versions if empty
    if TenantPolicyVersion.objects.count() == 0:
        sample_policies = [
            {'version': 'v2.1', 'description': 'Updated retention to 5 years and added GDPR/DPDP', 'updated_by': 'N. R. Patnaik', 'status': 'Current'},
            {'version': 'v2.0', 'description': 'Added audit log retention (7 years)', 'updated_by': 'Admin', 'status': 'Published'},
            {'version': 'v1.0', 'description': 'Initial retention policy setup', 'updated_by': 'Admin', 'status': 'Archived'},
        ]
        for p in sample_policies:
            TenantPolicyVersion.objects.create(**p)
