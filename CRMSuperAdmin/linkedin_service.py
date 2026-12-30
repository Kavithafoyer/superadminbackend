"""LinkedIn API configuration, OAuth token refresh, and campaign post publishing."""

from datetime import timedelta
from django.utils.dateparse import parse_datetime
import json
import os
import urllib.error
import urllib.parse
import urllib.request

from django.db import transaction
from django.utils import timezone

from .integration_access import require, resolve

from .models import (
    CommunicationMessage,
    IntegrationCategory,
    IntegrationCredential,
    IntegrationLog,
    IntegrationProvider,
)
from .whatsapp_service import _org_instance


def mask_token(value):
    return "********" + (value[-4:] if len(value) > 10 else "")


LINKEDIN_PROVIDER_CODE = 'linkedin_api'


METADATA = {
    'access_token_expires_at': None, 'refresh_token_expires_at': None,
    'linkedin_organization_id': '', 'linkedin_member_id': '', 'scopes': [],
    'last_verified_at': None, 'last_refreshed_at': None, 'last_error': '',
}


def _parse_metadata(data):
    result = {}
    for key in ('access_token_expires_at', 'refresh_token_expires_at'):
        if key in data:
            value = data[key]
            dt = parse_datetime(str(value)) if value else None
            if value and (not dt or timezone.is_naive(dt)):
                raise ValueError(f'{key} requires a timestamp with timezone.')
            result[key] = dt.isoformat() if dt else None
    for key in ('linkedin_organization_id', 'linkedin_member_id'):
        if key in data:
            result[key] = str(data[key] or '').strip()
    if 'scopes' in data:
        scopes = data['scopes']
        if not isinstance(scopes, list) or not all(isinstance(x, str) for x in scopes):
            raise ValueError('Scopes must be a list of strings.')
        result['scopes'] = list(dict.fromkeys(x.strip() for x in scopes if x.strip()))
    return result


def _record_event(cfg, **fields):
    cred = cfg.get('cred')
    if cred:
        cred.refresh_from_db(fields=['Extra_Config'])
        cred.Extra_Config = {**(cred.Extra_Config or {}), **fields}
        cred.save(update_fields=['Extra_Config'])


def get_linkedin_provider_and_credential(user, action='execute'):
    return resolve(user, LINKEDIN_PROVIDER_CODE, action)


def get_linkedin_config(user, action='execute'):
    provider, cred = get_linkedin_provider_and_credential(user, action)
    legacy = {}.get if provider else os.environ.get
    extra = (cred.Extra_Config if cred and isinstance(cred.Extra_Config, dict) else {}) or {}
    client_id = ((cred.App_Id or cred.Api_Key) if cred else None) or legacy('LINKEDIN_CLIENT_ID', '')
    client_secret = (cred.Api_Secret if cred else None) or legacy('LINKEDIN_CLIENT_SECRET', '')
    access_token = (cred.Access_Token if cred else None) or legacy('LINKEDIN_ACCESS_TOKEN', '')
    refresh_token = extra.get('refresh_token') or legacy('LINKEDIN_REFRESH_TOKEN', '')
    author_urn = extra.get('author_urn') or legacy('LINKEDIN_AUTHOR_URN', '')
    account_email = extra.get('account_email') or legacy('LINKEDIN_ACCOUNT_EMAIL', '')
    return {
        'metadata': {key: extra.get(key, default) for key, default in METADATA.items()},
        'client_id': str(client_id or '').strip(),
        'client_secret': str(client_secret or '').strip(),
        'access_token': str(access_token or '').strip(),
        'refresh_token': str(refresh_token or '').strip(),
        'author_urn': str(author_urn or '').strip(),
        'account_email': str(account_email or '').strip(),
        'status': provider.Status if provider else ('Connected' if access_token and client_id else 'Disconnected'),
        'provider': provider,
        'cred': cred,
    }


def serialize_linkedin_config(user):
    cfg = get_linkedin_config(user, 'view')
    token = cfg['access_token']
    secret = cfg['client_secret']
    refresh = cfg['refresh_token']
    return {
        **cfg['metadata'],
        'client_id': cfg['client_id'],
        'client_secret_masked': mask_token(secret) if secret else '',
        'has_client_secret': bool(secret),
        'token_masked': mask_token(token) if token else '',
        'has_token': bool(token),
        'refresh_token_masked': mask_token(refresh) if refresh else '',
        'has_refresh_token': bool(refresh),
        'author_urn': cfg['author_urn'],
        'account_email': cfg['account_email'],
        'status': cfg['status'],
        'configured': bool(cfg['client_id'] and token),
    }


@transaction.atomic
def save_linkedin_config(
    user,
    client_id,
    client_secret=None,
    access_token=None,
    refresh_token=None,
    author_urn=None,
    account_email=None,
    metadata=None,
):
    provider, cred = get_linkedin_provider_and_credential(user, 'view')
    require(user, 'change' if cred else 'add', IntegrationCredential)
    require(user, 'change' if provider else 'add', IntegrationProvider)
    org = _org_instance(user)
    if not org:
        raise ValueError('Organization is required.')
    cid = str(client_id or '').strip()
    if not cid:
        raise ValueError('Client ID is required.')

    existing_secret = cred.Api_Secret if cred else ''
    secret = str(client_secret or '').strip()
    if not secret or secret.startswith('*'):
        secret = existing_secret
    if str(refresh_token or '').startswith('*'):
        refresh_token = None

    existing_token = cred.Access_Token if cred else ''
    token = str(access_token or '').strip()
    if not token or token.startswith('*') or token == mask_token(existing_token):
        token = existing_token
    if not token:
        raise ValueError('Access Token is required.')

    extra = dict(cred.Extra_Config) if cred and isinstance(cred.Extra_Config, dict) else {}
    if not cred or token != existing_token:
        extra.update(access_token_expires_at=None, last_verified_at=None, last_error='')
    if refresh_token and refresh_token != extra.get('refresh_token'):
        extra['refresh_token_expires_at'] = None
    if metadata:
        extra.update(_parse_metadata(metadata))
    if str(refresh_token or '').strip():
        extra['refresh_token'] = str(refresh_token).strip()
    if author_urn is not None:
        extra['author_urn'] = str(author_urn).strip()
    if account_email is not None:
        extra['account_email'] = str(account_email).strip()

    if not provider:
        category = IntegrationCategory.objects.filter(Organization_Id=org, Is_Deleted=False).first()
        provider = IntegrationProvider.objects.create(
            Organization_Id=org,
            Category_Id=category,
            Provider_Name='LinkedIn Campaign API',
            Provider_Code=LINKEDIN_PROVIDER_CODE,
            Protocol='REST API',
            Version='v2',
            Description='LinkedIn OAuth 2.0 API integration for campaign publishing.',
            Status='Connected',
            Is_Active=True,
            Created_By=user,
            Updated_By=user,
        )
    else:
        provider.Updated_By = user
        provider.Updated_Date = timezone.now()
        provider.save(update_fields=['Updated_By', 'Updated_Date'])

    if not cred:
        cred = IntegrationCredential.objects.create(
            Organization_Id=org,
            Integration_Id=provider,
            Api_Key=cid,
            Api_Secret=secret,
            Access_Token=token,
            Extra_Config=extra,
            Is_Active=True,
            Created_By=user,
            Updated_By=user,
        )
    else:
        client_field = 'App_Id' if cred.App_Id else 'Api_Key'
        setattr(cred, client_field, cid)
        cred.Api_Secret = secret
        cred.Access_Token = token
        cred.Extra_Config = extra
        cred.Updated_By = user
        cred.Updated_Date = timezone.now()
        cred.save(update_fields=[client_field, 'Api_Secret', 'Access_Token', 'Extra_Config', 'Updated_By', 'Updated_Date'])

    return serialize_linkedin_config(user)


def refresh_linkedin_access_token(user, config=None):
    cfg = get_linkedin_config(user)
    ok, result = _refresh_token(user, cfg)
    if not ok:
        _record_event(cfg, last_error='LinkedIn token refresh failed.')
    return ok, result


def _refresh_token(user, config):
    cfg = get_linkedin_config(user)
    require(user, 'change', IntegrationCredential)
    require(user, 'view', IntegrationCredential)
    require(user, 'change', IntegrationProvider)
    if not cfg['refresh_token'] or not cfg['client_id'] or not cfg['client_secret']:
        return False, 'Refresh token, Client ID, and Client Secret are required to refresh.'

    form = urllib.parse.urlencode({
        'grant_type': 'refresh_token',
        'refresh_token': cfg['refresh_token'],
        'client_id': cfg['client_id'],
        'client_secret': cfg['client_secret'],
    }).encode('utf-8')
    req = urllib.request.Request(
        'https://www.linkedin.com/oauth/v2/accessToken',
        data=form,
        method='POST',
        headers={'Content-Type': 'application/x-www-form-urlencoded'},
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            parsed = json.loads(resp.read().decode('utf-8') or '{}')
            new_token = str(parsed.get('access_token') or '').strip()
            new_refresh = str(parsed.get('refresh_token') or '').strip()
            if not new_token:
                return False, 'LinkedIn did not return an access_token.'
            now = timezone.now()
            metadata = {}
            for source, target in [('expires_in', 'access_token_expires_at'),
                                   ('refresh_token_expires_in', 'refresh_token_expires_at')]:
                if parsed.get(source) is not None:
                    metadata[target] = (now + timedelta(seconds=int(parsed[source]))).isoformat()
            if isinstance(parsed.get('scope'), str):
                metadata['scopes'] = parsed['scope'].replace(',', ' ').split()
            save_linkedin_config(
                user,
                cfg['client_id'],
                client_secret=cfg['client_secret'],
                access_token=new_token,
                metadata=metadata,
                refresh_token=new_refresh or cfg['refresh_token'],
                author_urn=cfg['author_urn'],
                account_email=cfg['account_email'],
            )
            _record_event(get_linkedin_config(user), last_refreshed_at=now.isoformat(), last_error='')
            return True, new_token
    except urllib.error.HTTPError as err:
        detail = err.read().decode('utf-8', errors='replace')
        return False, detail
    except Exception as exc:
        return False, str(exc)


def _fetch_linkedin_profile(token):
    for url in ('https://api.linkedin.com/v2/userinfo', 'https://api.linkedin.com/v2/me'):
        req = urllib.request.Request(url, headers={'Authorization': f'Bearer {token}'})
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                parsed = json.loads(resp.read().decode('utf-8') or '{}')
                sub = parsed.get('sub') or parsed.get('id')
                if sub:
                    return True, parsed
        except urllib.error.HTTPError as err:
            if err.code == 401:
                return False, {'status': 401, 'Error': err.read().decode('utf-8', errors='replace')}
            continue
        except Exception as exc:
            return False, {'Error': str(exc)}
    return False, {'Error': 'Could not verify LinkedIn profile with the current access token.'}


def test_linkedin_connection(user, config=None):
    cfg = get_linkedin_config(user)
    token = cfg['access_token']
    if not token:
        return False, {'Error': 'LinkedIn Access Token is not configured.'}

    ok, info = _fetch_linkedin_profile(token)
    if not ok and info.get('status') == 401 and cfg['refresh_token']:
        refreshed, new_token = refresh_linkedin_access_token(user, cfg)
        if refreshed:
            cfg = get_linkedin_config(user)
            ok, info = _fetch_linkedin_profile(new_token)

    if not ok:
        _record_event(cfg, last_error='LinkedIn profile verification failed.')
        return False, info

    sub = info.get('sub') or info.get('id') or ''
    derived_urn = f'urn:li:person:{sub}' if sub else ''
    if (derived_urn and not cfg['author_urn'] and cfg['cred']
            and user.has_perm('CRMSuperAdmin.change_integrationcredential')
            and user.has_perm('CRMSuperAdmin.change_integrationprovider')
            and user.has_perm('CRMSuperAdmin.view_integrationcredential')):
        save_linkedin_config(
            user,
            cfg['client_id'],
            client_secret=cfg['client_secret'],
            access_token=cfg['access_token'],
            author_urn=derived_urn,
            account_email=info.get('email') or cfg['account_email'],
        )
    _record_event(get_linkedin_config(user), last_verified_at=timezone.now().isoformat(),
                  linkedin_member_id=str(sub), last_error='')
    return True, {
        'name': info.get('name') or f"{info.get('localizedFirstName', '')} {info.get('localizedLastName', '')}".strip(),
        'email': info.get('email') or cfg['account_email'],
        'author_urn': cfg['author_urn'] or derived_urn,
        'sub': sub,
    }


def publish_linkedin_post(user, commentary, link_url=None, title=None, author_urn=None, config=None):
    cfg = get_linkedin_config(user)
    token = cfg['access_token']
    if not token:
        return False, 'LinkedIn credentials are not configured. Update Client ID and Access Token in LinkedIn Settings.'

    text = str(commentary or '').strip()
    if not text:
        return False, 'Post commentary is required.'

    if cfg['author_urn'] and author_urn and author_urn != cfg['author_urn']:
        return False, 'LinkedIn author does not match the configured account.'
    resolved_author = str(author_urn or cfg['author_urn'] or '').strip()
    if not resolved_author:
        ok, profile = test_linkedin_connection(user, cfg)
        if not ok:
            return False, profile.get('Error') or 'Could not resolve LinkedIn Author URN.'
        resolved_author = profile.get('author_urn') or ''
        cfg = get_linkedin_config(user)
        token = cfg['access_token']

    if not resolved_author:
        return False, 'LinkedIn Author URN (e.g. urn:li:person:... or urn:li:organization:...) is required.'

    share_content = {
        'shareCommentary': {'text': text},
        'shareMediaCategory': 'ARTICLE' if link_url else 'NONE',
    }
    if link_url:
        share_content['media'] = [{
            'status': 'READY',
            'originalUrl': str(link_url).strip(),
            'title': {'text': str(title or 'Learn More').strip()[:200]},
        }]

    payload = json.dumps({
        'author': resolved_author,
        'lifecycleState': 'PUBLISHED',
        'specificContent': {
            'com.linkedin.ugc.ShareContent': share_content,
        },
        'visibility': {
            'com.linkedin.ugc.MemberNetworkVisibility': 'PUBLIC',
        },
    }).encode('utf-8')

    url = 'https://api.linkedin.com/v2/ugcPosts'
    provider = cfg.get('provider')

    def _send(bearer_token):
        req = urllib.request.Request(
            url,
            data=payload,
            method='POST',
            headers={
                'Authorization': f'Bearer {bearer_token}',
                'Content-Type': 'application/json',
                'X-Restli-Protocol-Version': '2.0.0',
            },
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            post_id = resp.headers.get('x-restli-id') or resp.headers.get('X-RestLi-Id') or ''
            raw = resp.read().decode('utf-8')
            if not post_id and raw:
                try:
                    post_id = json.loads(raw).get('id', '')
                except Exception:
                    pass
            return post_id

    try:
        try:
            post_id = _send(token)
        except urllib.error.HTTPError as err:
            if err.code == 401 and cfg['refresh_token']:
                refreshed, new_token = refresh_linkedin_access_token(user, cfg)
                if refreshed:
                    post_id = _send(new_token)
                else:
                    raise
            else:
                raise

        CommunicationMessage.objects.create(
            Organization_Id=_org_instance(user),
            Provider_Id=provider,
            Channel='LinkedIn',
            Message_Type='Campaign',
            Recipient_Type='Contact',
            Recipients=[resolved_author],
            Subject=str(title or '')[:300],
            Message_Body=text,
            Sent_At=timezone.now(),
            Provider_Message_Id=post_id or None,
            Delivery_Status='Accepted',
        )
        IntegrationLog.objects.create(
            Organization_Id=_org_instance(user),
            Integration_Id=provider,
            Integration_Name='LinkedIn Campaign API',
            Log_Type='API Call',
            Endpoint_Or_Event=url,
            Method='POST',
            Status='Success',
            Message=f'Published LinkedIn post as {resolved_author} (post_id={post_id})',
            Request_Metadata={'author_urn': resolved_author, 'title': str(title or '')[:300]},
            Response_Metadata={'status_code': 201, 'post_id': post_id},
        )
        return True, post_id or 'published'
    except urllib.error.HTTPError as err:
        detail = err.read().decode('utf-8', errors='replace')
        try:
            parsed_err = json.loads(detail)
            detail = parsed_err.get('message') or detail
        except Exception:
            pass
        IntegrationLog.objects.create(
            Organization_Id=_org_instance(user),
            Integration_Id=provider,
            Integration_Name='LinkedIn Campaign API',
            Log_Type='API Call',
            Endpoint_Or_Event=url,
            Method='POST',
            Status='Failed',
            Message=detail,
            Request_Metadata={'author_urn': resolved_author, 'title': str(title or '')[:300]},
            Response_Metadata={'status_code': err.code, 'error': detail},
        )
        return False, detail
    except Exception as exc:
        return False, str(exc)
