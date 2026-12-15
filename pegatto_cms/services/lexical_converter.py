"""Lexical AST-to-HTML converter and stdlib allowlist HTML sanitizer."""

import html
import re
from html.parser import HTMLParser
from typing import Any

ALLOWED_TAGS = {
    "p",
    "br",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "strong",
    "b",
    "em",
    "i",
    "u",
    "s",
    "code",
    "pre",
    "blockquote",
    "ul",
    "ol",
    "li",
    "a",
    "img",
    "table",
    "thead",
    "tbody",
    "tr",
    "th",
    "td",
    "hr",
    "div",
    "span",
}

VOID_TAGS = {"br", "hr", "img"}
DROP_CONTENT_TAGS = {"script", "style", "iframe", "object"}
DROP_VOID_TAGS = {"embed"}

TAG_ALLOWED_ATTRS = {
    "a": {"href", "target", "rel"},
    "img": {"src", "alt", "class", "style"},
    "th": {"colspan", "rowspan", "class"},
    "td": {"colspan", "rowspan", "class"},
}
DEFAULT_ALLOWED_ATTRS = {"class"}

_CONTROL_OR_WS_RE = re.compile(r"[\x00-\x20\x7f\s]+")
_SAFE_RASTER_DATA_URI_RE = re.compile(
    r"^data:image/(?:png|jpe?g|gif|webp);base64,"
)
_UNSAFE_STYLE_RE = re.compile(
    r"(expression\s*\(|javascript:|vbscript:|data\s*:\s*text/html)",
    re.IGNORECASE,
)

_HEADING_TAGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
_TABLE_WRAPPER_OPEN = (
    '<div class="overflow-x-auto my-6">'
    '<table class="blog-table w-full text-left border-collapse '
    'border border-white/10 rounded-xl overflow-hidden">'
)
_TABLE_WRAPPER_CLOSE = "</table></div>"
_UPLOAD_IMG_CLASS = "rounded-2xl my-8 w-full border border-white/10"


def _is_safe_url(url: str, *, attr_name: str = "href") -> bool:
    """Reject javascript:/vbscript: URLs and restrict data: URLs to raster img src."""
    normalized = _CONTROL_OR_WS_RE.sub("", url or "").lower()
    if normalized.startswith(("javascript:", "vbscript:")):
        return False
    if normalized.startswith("data:"):
        return attr_name == "src" and bool(_SAFE_RASTER_DATA_URI_RE.match(normalized))
    return True


def _sanitize_attributes(tag: str, attrs: list[tuple[str, str | None]]) -> str:
    """Filter and serialize safe HTML attributes for an allowed tag."""
    allowed = TAG_ALLOWED_ATTRS.get(tag, DEFAULT_ALLOWED_ATTRS)
    rendered_parts: list[str] = []

    for raw_name, raw_value in attrs:
        if not raw_name:
            continue
        name = raw_name.strip().lower()
        if name.startswith("on") or name not in allowed:
            continue
        if raw_value is None:
            if name == "alt":
                rendered_parts.append('alt=""')
            continue

        value = str(raw_value)
        if name in {"href", "src"} and not _is_safe_url(value, attr_name=name):
            continue
        if name == "style" and _UNSAFE_STYLE_RE.search(value):
            continue
        if name in {"colspan", "rowspan"} and not value.strip().isdigit():
            continue

        rendered_parts.append(f'{name}="{html.escape(value, quote=True)}"')

    return (" " + " ".join(rendered_parts)) if rendered_parts else ""


class _SanitizingHTMLParser(HTMLParser):
    """Allowlist HTML sanitizer built on stdlib HTMLParser."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._chunks: list[str] = []
        self._drop_stack: list[str] = []
        self._open_tags: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag in DROP_CONTENT_TAGS:
            self._drop_stack.append(tag)
            return
        if self._drop_stack or tag in DROP_VOID_TAGS or tag not in ALLOWED_TAGS:
            return

        attr_str = _sanitize_attributes(tag, attrs)
        if tag in VOID_TAGS:
            self._chunks.append(f"<{tag}{attr_str} />")
            return

        self._open_tags.append(tag)
        self._chunks.append(f"<{tag}{attr_str}>")

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if self._drop_stack or tag in DROP_CONTENT_TAGS or tag in DROP_VOID_TAGS:
            return
        if tag not in ALLOWED_TAGS:
            return

        attr_str = _sanitize_attributes(tag, attrs)
        if tag in VOID_TAGS:
            self._chunks.append(f"<{tag}{attr_str} />")
        else:
            self._chunks.append(f"<{tag}{attr_str}></{tag}>")

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if self._drop_stack:
            if tag in self._drop_stack:
                while self._drop_stack:
                    popped = self._drop_stack.pop()
                    if popped == tag:
                        break
            return

        if tag in DROP_VOID_TAGS or tag in VOID_TAGS or tag not in ALLOWED_TAGS:
            return
        if tag not in self._open_tags:
            return

        while self._open_tags:
            popped = self._open_tags.pop()
            self._chunks.append(f"</{popped}>")
            if popped == tag:
                break

    def handle_data(self, data: str) -> None:
        if self._drop_stack or not data:
            return
        self._chunks.append(html.escape(data, quote=False))

    def get_sanitized_html(self) -> str:
        while self._open_tags:
            popped = self._open_tags.pop()
            self._chunks.append(f"</{popped}>")
        return "".join(self._chunks)


def sanitize_html(raw_html: str) -> str:
    """Sanitize raw HTML using a strict tag/attribute/URL allowlist."""
    if not raw_html or not isinstance(raw_html, str):
        return ""
    parser = _SanitizingHTMLParser()
    parser.feed(raw_html)
    parser.close()
    return parser.get_sanitized_html()


def _render_text_node(node: dict[str, Any]) -> str:
    """Render a Lexical text leaf node with HTML escaping and format bitmasks."""
    text = html.escape(str(node.get("text") or ""), quote=False)
    fmt = node.get("format", 0)
    if not isinstance(fmt, int) or fmt == 0:
        return text

    if fmt & 64:
        text = f"<code>{text}</code>"
    if fmt & 1:
        text = f"<strong>{text}</strong>"
    if fmt & 2:
        text = f"<em>{text}</em>"
    if fmt & 8:
        text = f"<u>{text}</u>"
    if fmt & 16:
        text = f"<s>{text}</s>"
    return text


def _render_upload_node(
    node: dict[str, Any], media_lookup: dict[int, Any] | None = None
) -> str:
    """Resolve an inline Lexical upload node via media_lookup or fallback value."""
    value = node.get("value")
    media_id: int | None = None
    fallback_url = ""
    fallback_alt = ""

    if isinstance(value, int):
        media_id = value
    elif isinstance(value, str) and value.isdigit():
        media_id = int(value)
    elif isinstance(value, dict):
        raw_id = value.get("id")
        if isinstance(raw_id, int):
            media_id = raw_id
        elif isinstance(raw_id, str) and raw_id.isdigit():
            media_id = int(raw_id)
        fallback_url = str(value.get("url") or "")
        fallback_alt = str(value.get("alt") or "")

    node_fields = node.get("fields") if isinstance(node.get("fields"), dict) else {}
    alt_override = str(node_fields.get("alt") or "")

    resolved = (media_lookup or {}).get(media_id) if media_id is not None else None
    if isinstance(resolved, dict):
        src = str(resolved.get("url") or fallback_url)
        alt = alt_override or str(resolved.get("alt") or fallback_alt)
    elif resolved is not None:
        src = str(getattr(resolved, "url", "") or fallback_url)
        alt = alt_override or str(getattr(resolved, "alt", "") or fallback_alt)
    else:
        src = fallback_url
        alt = alt_override or fallback_alt

    if not src:
        return ""

    return (
        f'<img src="{html.escape(src, quote=True)}" '
        f'alt="{html.escape(alt, quote=True)}" '
        f'class="{_UPLOAD_IMG_CLASS}" />'
    )


def _render_children(
    node: dict[str, Any], media_lookup: dict[int, Any] | None
) -> str:
    children = node.get("children")
    if not isinstance(children, list):
        return ""
    return "".join(
        _render_node(child, media_lookup)
        for child in children
        if isinstance(child, dict)
    )


def _render_node(
    node: dict[str, Any], media_lookup: dict[int, Any] | None
) -> str:
    node_type = str(node.get("type") or "").lower()

    if node_type == "root":
        return _render_children(node, media_lookup)
    if node_type == "paragraph":
        return f"<p>{_render_children(node, media_lookup)}</p>"
    if node_type == "heading":
        tag = str(node.get("tag") or "h2").lower()
        if tag not in _HEADING_TAGS:
            tag = "h2"
        return f"<{tag}>{_render_children(node, media_lookup)}</{tag}>"
    if node_type == "text":
        return _render_text_node(node)
    if node_type == "linebreak":
        return "<br />"
    if node_type == "horizontalrule":
        return "<hr />"
    if node_type == "list":
        tag = (
            "ol"
            if node.get("listType") == "number" or node.get("tag") == "ol"
            else "ul"
        )
        return f"<{tag}>{_render_children(node, media_lookup)}</{tag}>"
    if node_type == "listitem":
        return f"<li>{_render_children(node, media_lookup)}</li>"
    if node_type == "quote":
        return f"<blockquote>{_render_children(node, media_lookup)}</blockquote>"
    if node_type in {"link", "autolink"}:
        fields = node.get("fields") if isinstance(node.get("fields"), dict) else {}
        url = str(fields.get("url") or node.get("url") or "")
        new_tab = bool(
            fields.get("newTab") if "newTab" in fields else node.get("newTab")
        )
        inner = _render_children(node, media_lookup)
        attrs = []
        if url:
            attrs.append(f'href="{html.escape(url, quote=True)}"')
        if new_tab:
            attrs.append('target="_blank" rel="noopener noreferrer"')
        attr_str = (" " + " ".join(attrs)) if attrs else ""
        return f"<a{attr_str}>{inner}</a>"
    if node_type == "table":
        return (
            f"{_TABLE_WRAPPER_OPEN}"
            f"{_render_children(node, media_lookup)}"
            f"{_TABLE_WRAPPER_CLOSE}"
        )
    if node_type == "tablerow":
        return f"<tr>{_render_children(node, media_lookup)}</tr>"
    if node_type == "tablecell":
        tag = "th" if node.get("headerState") else "td"
        attrs = []
        col_span = node.get("colSpan")
        row_span = node.get("rowSpan")
        if isinstance(col_span, int) and col_span > 1:
            attrs.append(f'colspan="{col_span}"')
        if isinstance(row_span, int) and row_span > 1:
            attrs.append(f'rowspan="{row_span}"')
        attr_str = (" " + " ".join(attrs)) if attrs else ""
        return f"<{tag}{attr_str}>{_render_children(node, media_lookup)}</{tag}>"
    if node_type == "upload":
        return _render_upload_node(node, media_lookup)

    return _render_children(node, media_lookup)


def lexical_to_html(
    content: Any, media_lookup: dict[int, dict] | None = None
) -> str:
    """Convert Payload Lexical JSON AST (or HTML string) into clean sanitized HTML."""
    if not content:
        return ""
    if isinstance(content, str):
        return sanitize_html(content)

    if isinstance(content, dict):
        root = content.get("root") if isinstance(content.get("root"), dict) else content
        raw_html = _render_node(root, media_lookup)
        return sanitize_html(raw_html)

    if isinstance(content, list):
        raw_html = "".join(
            _render_node(item, media_lookup)
            for item in content
            if isinstance(item, dict)
        )
        return sanitize_html(raw_html)

    return ""
