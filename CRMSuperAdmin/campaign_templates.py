"""Shared campaign template helpers for Campaign Management and Partner Recruitment."""

import re
import socket
from functools import lru_cache
from html.parser import HTMLParser
from urllib.parse import urlparse

from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email as django_validate_email


from .models import CommunicationTemplate


def filter_template_status(queryset, value):
    from django.db.models import Q

    status = str(value).strip()
    legacy = Q(Module__in=('campaign', 'partner_recruitment'), Status='Inactive',
               Channel_Metadata__has_key='email_draft', Channel_Metadata__email_draft='true')
    if status.lower() == 'draft':
        return queryset.filter(Q(Status='Draft') | legacy)
    if status.lower() == 'inactive':
        return queryset.filter(Status='Inactive').exclude(legacy)
    return queryset.filter(Status__iexact=status)


TEMPLATE_CHANNELS = (
    'Email',
    'WhatsApp',
    'Instagram',
    'Facebook',
    'LinkedIn',
    'YouTube',
)

TEMPLATE_MODULES = (
    'campaign',
    'partner_recruitment',
    'communication',
)

DYNAMIC_VARIABLES = (
    'name',
    'company_name',
    'partner_name',
    'campaign_name',
    'campaign_period',
    'campaign_id',
    'email',
    'objective',
    'target_audience',
    'target_region',
    'product_name',
    'start_date',
    'end_date',
    'register_url',
)

_VAR_PATTERN = re.compile(r'\{\{\s*([a-zA-Z0-9_]+)\s*\}\}')
_ALLOWED_TAGS = {
    'p', 'br', 'strong', 'b', 'em', 'i', 'u', 'a', 'ul', 'ol', 'li',
    'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'div', 'span', 'blockquote',
    'table', 'thead', 'tbody', 'tfoot', 'tr', 'td', 'th', 'img', 'hr',
    'center', 'section', 'header', 'footer', 'article', 'small',
}
_VOID_TAGS = {'br', 'hr', 'img'}
_ALLOWED_ATTRS = {
    'a': {'href', 'target', 'rel', 'style', 'class'},
    'img': {'src', 'alt', 'width', 'height', 'style', 'class'},
    'table': {'width', 'cellpadding', 'cellspacing', 'border', 'align', 'bgcolor', 'style', 'class'},
    'td': {'width', 'align', 'valign', 'bgcolor', 'colspan', 'rowspan', 'style', 'class'},
    'th': {'width', 'align', 'valign', 'bgcolor', 'colspan', 'rowspan', 'style', 'class'},
    'tr': {'bgcolor', 'align', 'valign', 'style', 'class'},
    'p': {'align', 'style', 'class'},
    'div': {'align', 'style', 'class'},
    'span': {'style', 'class'},
    'h1': {'align', 'style', 'class'},
    'h2': {'align', 'style', 'class'},
    'h3': {'align', 'style', 'class'},
    'h4': {'align', 'style', 'class'},
}


class _SafeHTMLSanitizer(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.parts = []
        self._skip_depth = 0

    def handle_starttag(self, tag, attrs):
        t = tag.lower()
        if t in ('script', 'style', 'iframe', 'object', 'embed'):
            self._skip_depth += 1
            return
        if self._skip_depth or t not in _ALLOWED_TAGS:
            return
        allowed = _ALLOWED_ATTRS.get(t, set())
        cleaned_attrs = []
        for k, v in attrs:
            kl = k.lower()
            if kl not in allowed or kl.startswith('on'):
                continue
            val = (v or '').strip()
            if kl == 'href':
                parsed = urlparse(val)
                if parsed.scheme and parsed.scheme.lower() not in ('http', 'https', 'mailto'):
                    continue
                if val.lower().startswith('javascript:'):
                    continue
            cleaned_attrs.append(f'{kl}="{val.replace(chr(34), "&quot;")}"')
        attr_str = (' ' + ' '.join(cleaned_attrs)) if cleaned_attrs else ''
        self.parts.append(f'<{t}{attr_str}>')

    def handle_endtag(self, tag):
        t = tag.lower()
        if t in ('script', 'style', 'iframe', 'object', 'embed'):
            if self._skip_depth > 0:
                self._skip_depth -= 1
            return
        if self._skip_depth or t not in _ALLOWED_TAGS or t in _VOID_TAGS:
            return
        self.parts.append(f'</{t}>')

    def handle_data(self, data):
        if not self._skip_depth:
            self.parts.append(data)

    def handle_entityref(self, name):
        if not self._skip_depth:
            self.parts.append(f'&{name};')

    def handle_charref(self, name):
        if not self._skip_depth:
            self.parts.append(f'&#{name};')


def sanitize_html(html):
    if not html:
        return ''
    parser = _SafeHTMLSanitizer()
    parser.feed(str(html))
    parser.close()
    return ''.join(parser.parts)


def render_template_text(text, context, *, html=False):
    from html import escape
    if not text:
        return ''
    ctx = dict(context or {})
    ctx['campaign_period'] = str(ctx.get('campaign_period') or '').strip() or ' to '.join(
        str(ctx[key]) for key in ('start_date', 'end_date') if ctx.get(key))
    ctx['name'] = str(ctx.get('name') or '').strip() or ctx.get('email') or ''
    ctx['company_name'] = ctx.get('company_name') or ctx['name']
    ctx['partner_name'] = ctx.get('partner_name') or ctx['name']
    ctx['product_name'] = ctx.get('product_name') or ''

    def _replace(match):
        key = match.group(1)
        if key in ctx and ctx[key] is not None:
            value = str(ctx[key])
            return escape(value) if html else ' '.join(value.splitlines())
        return match.group(0)

    return _VAR_PATTERN.sub(_replace, str(text))


ATTACHMENT_KEY = 'campaign_attachment_limits'
DEFAULT_LIMITS = {'file_mb': 10, 'total_mb': 15}


def validate_limits(data):
    single, total = data.get('file_mb'), data.get('total_mb')
    if type(single) is not int or type(total) is not int or not 1 <= single <= total <= 15:
        raise ValueError('Use whole MB from 1 to 15. The file limit cannot exceed the total.')
    return {'file_mb': single, 'total_mb': total}


def attachment_limits(org):
    from .models import Userorganizationmaster
    pk = getattr(org, 'pk', org)
    if pk:
        config = Userorganizationmaster.objects.filter(pk=pk).values_list('Config_JSON', flat=True).first()
        if isinstance(config, dict) and isinstance(config.get(ATTACHMENT_KEY), dict):
            return validate_limits(config[ATTACHMENT_KEY])
    return DEFAULT_LIMITS.copy()


def email_files(items, org=None):
    """Accept embedded documents only. External URLs stay as links."""
    import base64
    if not isinstance(items, list):
        raise ValueError('Invalid attachment list.')
    limits = attachment_limits(org) if items else DEFAULT_LIMITS
    files = []
    size = 0
    formats = {'application/pdf': ('.pdf', b'%PDF-'), 'image/png': ('.png', b'\x89PNG\r\n\x1a\n'),
               'image/jpeg': (('.jpg', '.jpeg'), b'\xff\xd8\xff')}
    for item in items:
        if not isinstance(item, dict) or not isinstance(item.get('url'), str):
            raise ValueError('Invalid attachment.')
        url = item['url']
        if re.match(r'https?://[^/\s]+', url, re.I):
            continue
        header, _, content = url.partition(',')
        mime = header.removeprefix('data:').removesuffix(';base64')
        if mime not in formats or header != f'data:{mime};base64':
            raise ValueError('Use HTTP(S) links, PDF, PNG or JPEG files.')
        extension, signature = formats[mime]
        name = re.sub(r'[^\w. -]', '_', str(item.get('name') or ''))
        raw = base64.b64decode(content, validate=True)
        size += len(raw)
        if len(raw) > limits['file_mb'] * 1048576:
            raise ValueError(f"Each attachment must be {limits['file_mb']} MB or less.")
        if size > limits['total_mb'] * 1048576:
            raise ValueError(f"Attachments must total {limits['total_mb']} MB or less.")
        if not name.lower().endswith(extension) or not raw.startswith(signature):
            raise ValueError('Invalid attachment extension or file signature.')
        files.append({'filename': name, 'content': content, 'mime': mime})
    return files


def resolve_template_attachments(campaign, module):
    pk = (campaign.Channel_Templates or {}).get('Email')
    if not pk:
        return []
    template = CommunicationTemplate.objects.filter(
        pk=pk, Module=module, Channel='Email', Status='Active', Is_Deleted=False,
        Organization_Id=campaign.Organization_Id,
    ).first()
    return email_files(template.Media_Attachments, template.Organization_Id_id) if template else []


def _canonical_channel(channel):
    text = str(channel or '').strip().lower()
    mapping = {
        'email': 'Email',
        'mail': 'Email',
        'whatsapp': 'WhatsApp',
        'instagram': 'Instagram',
        'facebook': 'Facebook',
        'linkedin': 'LinkedIn',
        'youtube': 'YouTube',
    }
    return mapping.get(text, str(channel or '').strip())


def get_campaign_template_mappings(campaign=None, recruitment_campaign=None):
    target = campaign or recruitment_campaign
    if not target:
        return {}
    raw = getattr(target, 'Channel_Templates', None)
    if not isinstance(raw, dict):
        return {}
    cleaned = {}
    for ch, tpl_id in raw.items():
        if tpl_id is not None and str(tpl_id).strip():
            try:
                cleaned[_canonical_channel(ch)] = int(tpl_id)
            except (TypeError, ValueError):
                continue
    return cleaned


def sync_campaign_template_mappings(user, mappings, campaign=None, recruitment_campaign=None, active_channels=None):
    target = campaign or recruitment_campaign
    if not target:
        return {}
    module_name = 'campaign' if campaign is not None else 'partner_recruitment'
    allowed_channels = {_canonical_channel(c) for c in (active_channels or []) if str(c).strip()}
    if not isinstance(mappings, dict):
        mappings = {}

    org_id = getattr(user, 'Organization_Id', None)
    valid_ids = []
    candidate_map = {}
    for ch, tpl_id in mappings.items():
        canon = _canonical_channel(ch)
        if allowed_channels and canon not in allowed_channels:
            continue
        if tpl_id in (None, '', 0, '0'):
            continue
        try:
            pk = int(tpl_id)
        except (TypeError, ValueError):
            continue
        candidate_map[canon] = pk
        valid_ids.append(pk)

    saved = {}
    if valid_ids and org_id:
        templates = CommunicationTemplate.objects.filter(
            pk__in=valid_ids,
            Organization_Id_id=org_id,
            Module=module_name,
            Status='Active',
            Is_Deleted=False,
        ).in_bulk()
        for canon, pk in candidate_map.items():
            tpl = templates.get(pk)
            if tpl and _canonical_channel(tpl.Channel) == canon:
                saved[canon] = pk

    target.Channel_Templates = saved
    target.save(update_fields=['Channel_Templates'])
    return saved


_DUMMY_DOMAINS = {
    'example.com', 'example.org', 'example.net', 'test.com', 'dummy.com',
    'fake.com', 'sample.com', 'invalid', 'localhost', 'localdomain', 'nomail.com',
    'mailinator.com', 'yopmail.com', 'tempmail.com', '10minutemail.com',
    'guerrillamail.com', 'sharklasers.com', 'trashmail.com', 'throwawaymail.com',
    'getnada.com', 'temp-mail.org', 'dispostable.com', 'maildrop.cc',
}

_DUMMY_LOCAL_PARTS = {
    'test', 'dummy', 'fake', 'asdf', 'qwerty', 'sample', 'noreply', 'no-reply',
    'abc', '123', '1234', '12345', 'none', 'null', 'na',
}


@lru_cache(maxsize=512)
def _domain_resolves(domain):
    try:
        socket.getaddrinfo(domain, None)
        return True
    except socket.gaierror:
        return False
    except Exception:
        return True


def validate_campaign_email(email, check_dns=True):
    """Return (is_valid, reason) checking syntax, dummy/disposable domains, and DNS."""
    addr = str(email or '').strip()
    if not addr or len(addr) > 254:
        return False, 'Invalid email length'
    try:
        django_validate_email(addr)
    except DjangoValidationError:
        return False, 'Invalid email syntax'

    local, _, domain = addr.lower().rpartition('@')
    if '.' not in domain or domain.endswith('.'):
        return False, 'Invalid email domain'
    if domain in _DUMMY_DOMAINS or domain.endswith('.invalid') or domain.endswith('.local') or domain.endswith('.test'):
        return False, f'Dummy or disposable domain "{domain}" is not allowed'
    if local in _DUMMY_LOCAL_PARTS:
        return False, f'Placeholder address "{addr}" is not allowed'
    if check_dns and not _domain_resolves(domain):
        return False, f'Domain "{domain}" does not exist or cannot receive mail'
    return True, ''


def validate_campaign_emails(emails, check_dns=True):
    seen = set()
    valid = []
    rejected = []
    for raw in emails:
        addr = str(raw or '').strip()
        if not addr:
            continue
        key = addr.lower()
        if key in seen:
            continue
        seen.add(key)
        ok, reason = validate_campaign_email(addr, check_dns=check_dns)
        if ok:
            valid.append(addr)
        else:
            rejected.append({'email': addr, 'reason': reason})
    return valid, rejected
