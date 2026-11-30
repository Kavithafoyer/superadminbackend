"""
CRMSuperAdmin Provisioning Service
Re-exported from the dedicated tenant_management app services.
"""

from tenant_management.services import (
    BASE_DOMAIN,
    PRODUCT_SUBDOMAIN_MAP,
    PRODUCT_DB_ALIAS_MAP,
    normalize_product_code,
    resolve_product_subdomain,
    get_product_db_alias,
    sanitize_database_name,
    create_tenant_database,
    get_request_product_id,
    filter_by_product,
)

__all__ = [
    'BASE_DOMAIN',
    'PRODUCT_SUBDOMAIN_MAP',
    'PRODUCT_DB_ALIAS_MAP',
    'normalize_product_code',
    'resolve_product_subdomain',
    'get_product_db_alias',
    'sanitize_database_name',
    'create_tenant_database',
    'get_request_product_id',
    'filter_by_product',
]
