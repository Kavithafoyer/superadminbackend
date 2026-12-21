"""Shared campaign template helpers for Campaign Management and Partner Recruitment."""

import re
from html.parser import HTMLParser
from urllib.parse import urlparse


from .models import CommunicationTemplate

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
    'product_name',
    'start_date',
    'end_date',
    'register_url',
)

_VAR_PATTERN = re.compile(r'\{\{\s*([a-zA-Z0-9_]+)\s*\}\}')
_ALLOWED_TAGS = {
    'p', 'br', 'strong', 'b', 'em', 'i', 'u', 'a', 'ul', 'ol', 'li',
    'h1', 'h2', 'h3', 'h4', 'div', 'span', 'blockquote',
}
_VOID_TAGS = {'br'}
_ALLOWED_ATTRS = {
    'a': {'href', 'target', 'rel', 'style'},
    'p': {'style'},
    'div': {'style'},
    'span': {'style'},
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
    ctx['name'] = ctx.get('name') or 'there'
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


def email_files(items):
    """Accept small embedded documents only. External URLs stay as links."""
    import base64
    if not isinstance(items, list):
        raise ValueError('Invalid attachment list.')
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
        if size > 1048576 or not name.lower().endswith(extension) or not raw.startswith(signature):
            raise ValueError('Invalid file or attachments exceed 1 MB.')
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
    return email_files(template.Media_Attachments) if template else []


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
