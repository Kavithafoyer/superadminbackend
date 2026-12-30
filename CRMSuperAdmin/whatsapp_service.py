"""Meta WhatsApp Cloud API config & dispatch helpers."""

import json
import os
import re
import urllib.error
import urllib.request

from django.db import transaction
from django.utils import timezone

from .integration_access import require, resolve

from .models import CommunicationMessage, IntegrationCategory, IntegrationCredential, IntegrationLog, IntegrationProvider

WHATSAPP_PROVIDER_CODE = 'whatsapp_cloud'
DEFAULT_GRAPH_VERSION = 'v27.0'
_PHONE_RE = re.compile(r'^\+?[1-9]\d{6,14}$')


def normalize_whatsapp_phone(raw):
    text = str(raw or '').strip()
    digits = re.sub(r'[^\d+]', '', text)
    if digits.startswith('00'):
        digits = '+' + digits[2:]
    if not _PHONE_RE.match(digits):
        return ''
    return digits.lstrip('+')


def mask_token(token):
    value = str(token or '').strip()
    if len(value) <= 12:
        return '*' * len(value)
    return f'{value[:6]}...{value[-6:]}'


def _org_instance(user):
    from .models import Userorganizationmaster
    org_id = getattr(user, 'Organization_Id', None)
    if not org_id:
        return None
    return Userorganizationmaster.objects.filter(pk=org_id).first()


def get_whatsapp_provider_and_credential(user, action='execute'):
    return resolve(user, WHATSAPP_PROVIDER_CODE, action)


def get_whatsapp_config(user, action='execute'):
    provider, cred = get_whatsapp_provider_and_credential(user, action)
    legacy = {}.get if provider else os.environ.get
    phone_number_id = (cred.Phone_Instance_Id if cred else None) or legacy('WHATSAPP_PHONE_NUMBER_ID', '')
    graph_api_version = (cred.Extra_Config or {}).get('graph_version') if cred else None
    graph_api_version = graph_api_version or (provider.Version if provider else None) or legacy('WHATSAPP_GRAPH_API_VERSION', DEFAULT_GRAPH_VERSION)
    access_token = (cred.Access_Token if cred else None) or legacy('WHATSAPP_ACCESS_TOKEN', '')
    extra = (cred.Extra_Config if cred and isinstance(cred.Extra_Config, dict) else {}) or {}
    waba_id = (cred.Waba_Id if cred else None) or extra.get('waba_id') or legacy('WHATSAPP_WABA_ID', '')
    return {
        'phone_number_id': str(phone_number_id or '').strip(),
        'waba_id': str(waba_id or '').strip(),
        'graph_api_version': str(graph_api_version or DEFAULT_GRAPH_VERSION).strip(),
        'access_token': str(access_token or '').strip(),
        'status': provider.Status if provider else ('Connected' if access_token and phone_number_id else 'Disconnected'),
        'provider': provider,
    }


def serialize_whatsapp_config(user):
    cfg = get_whatsapp_config(user, 'view')
    token = cfg['access_token']
    return {
        'phone_number_id': cfg['phone_number_id'],
        'waba_id': cfg['waba_id'],
        'graph_api_version': cfg['graph_api_version'],
        'token_masked': mask_token(token) if token else '',
        'has_token': bool(token),
        'status': cfg['status'],
        'configured': bool(cfg['phone_number_id'] and cfg['graph_api_version'] and token),
    }


@transaction.atomic
def save_whatsapp_config(user, phone_number_id, graph_api_version, access_token=None, waba_id=None):
    provider, cred = get_whatsapp_provider_and_credential(user, 'view')
    require(user, 'change' if cred else 'add', IntegrationCredential)
    require(user, 'change' if provider else 'add', IntegrationProvider)
    org = _org_instance(user)
    if not org:
        raise ValueError('Organization is required.')
    version = str(graph_api_version or (provider.Version if provider else None) or DEFAULT_GRAPH_VERSION).strip() or DEFAULT_GRAPH_VERSION
    if not version.startswith('v'):
        version = 'v' + version
    phone_id = str(phone_number_id or '').strip()
    if not phone_id:
        raise ValueError('Phone Number ID is required.')

    existing_token = cred.Access_Token if cred else ''
    token = str(access_token or '').strip()
    if not token or token.startswith('*') or token == mask_token(existing_token):
        token = existing_token
    if not token:
        raise ValueError('Access Token is required.')

    extra = dict(cred.Extra_Config) if cred and isinstance(cred.Extra_Config, dict) else {}
    if graph_api_version and 'graph_version' in extra:
        extra['graph_version'] = version
    clean_waba_id = str(waba_id or '').strip() if waba_id is not None else ((cred.Waba_Id or '') if cred else '')
    if clean_waba_id:
        extra['waba_id'] = clean_waba_id

    if not provider:
        category = IntegrationCategory.objects.filter(Organization_Id=org, Is_Deleted=False).first()
        provider = IntegrationProvider.objects.create(
            Organization_Id=org,
            Category_Id=category,
            Provider_Name='WhatsApp Cloud API',
            Provider_Code=WHATSAPP_PROVIDER_CODE,
            Protocol='REST API',
            Version=version,
            Description='Meta WhatsApp Cloud API integration for campaign messaging.',
            Status='Connected',
            Is_Active=True,
            Created_By=user,
            Updated_By=user,
        )
    else:
        provider.Version = version
        provider.Updated_By = user
        provider.Updated_Date = timezone.now()
        provider.save(update_fields=['Version', 'Updated_By', 'Updated_Date'])

    if not cred:
        cred = IntegrationCredential.objects.create(
            Organization_Id=org,
            Integration_Id=provider,
            Phone_Instance_Id=phone_id,
            Waba_Id=clean_waba_id or None,
            Access_Token=token,
            Extra_Config=extra,
            Is_Active=True,
            Created_By=user,
            Updated_By=user,
        )
    else:
        cred.Phone_Instance_Id = phone_id
        if waba_id is not None:
            cred.Waba_Id = clean_waba_id or None
        cred.Access_Token = token
        cred.Extra_Config = extra
        cred.Updated_By = user
        cred.Updated_Date = timezone.now()
        cred.save(update_fields=['Phone_Instance_Id', 'Waba_Id', 'Access_Token', 'Extra_Config', 'Updated_By', 'Updated_Date'])

    return serialize_whatsapp_config(user)


def render_whatsapp_text(template_text, context):
    text = str(template_text or '')
    for key, val in (context or {}).items():
        text = re.sub(r'\{\{\s*' + re.escape(key) + r'\s*\}\}', str(val or ''), text)
    return text.strip()


def test_whatsapp_connection(user, config=None):
    cfg = get_whatsapp_config(user)
    phone_id = cfg['phone_number_id']
    version = cfg['graph_api_version'] or DEFAULT_GRAPH_VERSION
    token = cfg['access_token']
    if not phone_id or not token:
        return False, {'Error': 'WhatsApp credentials are not configured. Update Phone Number ID and Token.'}

    url = (
        f'https://graph.facebook.com/{version}/{phone_id}'
        '?fields=display_phone_number,verified_name,quality_rating,code_verification_status,name_status'
    )
    req = urllib.request.Request(url, headers={'Authorization': f'Bearer {token}'})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            parsed = json.loads(resp.read().decode('utf-8') or '{}')
            display = str(parsed.get('display_phone_number') or '')
            parsed['is_sandbox'] = display.startswith('+1 555') or display.startswith('1555')
            return True, parsed
    except urllib.error.HTTPError as err:
        detail = err.read().decode('utf-8', errors='replace')
        try:
            detail = (json.loads(detail).get('error') or {}).get('message') or detail
        except Exception:
            pass
        return False, {'Error': detail}
    except Exception as exc:
        return False, {'Error': str(exc)}


def send_whatsapp_message(user, to_phone, body_text='', config=None, template_name=None, language_code='en_US'):
    cfg = get_whatsapp_config(user)
    phone_id = cfg['phone_number_id']
    version = cfg['graph_api_version'] or DEFAULT_GRAPH_VERSION
    token = cfg['access_token']
    if not phone_id or not token:
        return False, 'WhatsApp credentials are not configured. Update Phone Number ID and Token in WhatsApp Settings.'

    normalized = normalize_whatsapp_phone(to_phone)
    if not normalized:
        return False, f'Invalid phone number: {to_phone}'

    url = f'https://graph.facebook.com/{version}/{phone_id}/messages'
    if template_name:
        body_dict = {
            'messaging_product': 'whatsapp',
            'to': normalized,
            'type': 'template',
            'template': {
                'name': str(template_name).strip(),
                'language': {'code': str(language_code or 'en_US').strip()},
            },
        }
        stored_body = f'[Template: {template_name}]'
    else:
        body_dict = {
            'messaging_product': 'whatsapp',
            'recipient_type': 'individual',
            'to': normalized,
            'type': 'text',
            'text': {'preview_url': True, 'body': body_text},
        }
        stored_body = body_text

    payload = json.dumps(body_dict).encode('utf-8')
    req = urllib.request.Request(
        url,
        data=payload,
        method='POST',
        headers={
            'Authorization': f'Bearer {token}',
            'Content-Type': 'application/json',
        },
    )

    provider = cfg.get('provider')
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read().decode('utf-8')
            parsed = json.loads(raw) if raw else {}
            msg_id = ((parsed.get('messages') or [{}])[0]).get('id') or ''
            CommunicationMessage.objects.create(
                Organization_Id=_org_instance(user),
                Provider_Id=provider,
                Channel='WhatsApp',
                Message_Type='Campaign',
                Recipient_Type='Contact',
                Recipients=[normalized],
                Message_Body=stored_body,
                Sent_At=timezone.now(),
                Provider_Message_Id=msg_id or None,
                Delivery_Status='Accepted',
            )
            IntegrationLog.objects.create(
                Organization_Id=_org_instance(user),
                Integration_Id=provider,
                Integration_Name='WhatsApp Cloud API',
                Log_Type='API Call',
                Endpoint_Or_Event=url,
                Method='POST',
                Status='Success',
                Response_Time_Ms=0,
                Message=f'WhatsApp message accepted for {normalized} ({msg_id}).',
            )
            return True, msg_id
    except urllib.error.HTTPError as err:
        detail = err.read().decode('utf-8', errors='replace')
        try:
            err_json = json.loads(detail)
            detail = (err_json.get('error') or {}).get('message') or detail
        except Exception:
            pass
        IntegrationLog.objects.create(
            Organization_Id=_org_instance(user),
            Integration_Id=provider,
            Integration_Name='WhatsApp Cloud API',
            Log_Type='API Call',
            Endpoint_Or_Event=url,
            Method='POST',
            Status='Failed',
            Response_Time_Ms=0,
            Message=f'WhatsApp send failed for {normalized}: {detail[:300]}',
        )
        return False, detail
    except Exception as exc:
        return False, str(exc)

