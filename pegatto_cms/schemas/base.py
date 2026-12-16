"""Declarative schema builders and content validation engine for pegatto_cms."""

import math
import re
from typing import Any

from pegatto_cms.constants import CTA_VARIANT_CHOICES
from pegatto_cms.models import PegattoMedia

HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
VALID_MEDIA_ACCEPT = frozenset({"image", "video", "any"})
_MAX_INT64 = (1 << 63) - 1
_MISSING = object()


def _with_meta(
    field: dict[str, Any],
    *,
    required: bool = False,
    hint: str = "",
    default: Any = _MISSING,
) -> dict[str, Any]:
    if required:
        field["required"] = True
    if hint:
        field["hint"] = hint
        field.setdefault("description", hint)
    if default is not _MISSING:
        field["default"] = default
    return field


def text_field(
    name: str,
    label: str,
    *,
    required: bool = False,
    max_length: int | None = 200,
    hint: str = "",
    default: str = "",
) -> dict[str, Any]:
    """Build a single-line text field descriptor."""
    field: dict[str, Any] = {"name": name, "label": label, "type": "text"}
    if max_length is not None:
        field["maxLength"] = max_length
    return _with_meta(
        field,
        required=required,
        hint=hint,
        default=default if default != "" else _MISSING,
    )


def textarea_field(
    name: str,
    label: str,
    *,
    required: bool = False,
    max_length: int | None = 1200,
    rows: int = 3,
    hint: str = "",
    default: str = "",
) -> dict[str, Any]:
    """Build a multi-line textarea field descriptor."""
    field: dict[str, Any] = {
        "name": name,
        "label": label,
        "type": "textarea",
        "rows": rows,
    }
    if max_length is not None:
        field["maxLength"] = max_length
    return _with_meta(
        field,
        required=required,
        hint=hint,
        default=default if default != "" else _MISSING,
    )


def hex_color_field(
    name: str,
    label: str,
    *,
    required: bool = False,
    hint: str = "",
    default: str = "",
) -> dict[str, Any]:
    """Build a 6-digit hex color (#RRGGBB) field descriptor."""
    field: dict[str, Any] = {
        "name": name,
        "label": label,
        "type": "hex_color",
        "maxLength": 7,
    }
    return _with_meta(
        field,
        required=required,
        hint=hint,
        default=default if default != "" else _MISSING,
    )


def media_field(
    name: str,
    label: str,
    *,
    accept: str = "image",
    required: bool = False,
    hint: str = "",
) -> dict[str, Any]:
    """Build a PegattoMedia reference field descriptor filtered by `accept`."""
    if accept not in VALID_MEDIA_ACCEPT:
        raise ValueError(
            f"Unsupported media accept value {accept!r}; expected one of {sorted(VALID_MEDIA_ACCEPT)}."
        )
    field: dict[str, Any] = {
        "name": name,
        "label": label,
        "type": "media",
        "accept": accept,
    }
    return _with_meta(field, required=required, hint=hint)


def checkbox_field(
    name: str,
    label: str,
    *,
    default: bool = False,
    hint: str = "",
) -> dict[str, Any]:
    """Build a boolean checkbox field descriptor."""
    field: dict[str, Any] = {"name": name, "label": label, "type": "checkbox"}
    return _with_meta(field, hint=hint, default=bool(default))


def select_field(
    name: str,
    label: str,
    options: list[dict[str, str]],
    *,
    required: bool = False,
    default: str = "",
    hint: str = "",
) -> dict[str, Any]:
    """Build a single-choice select field descriptor."""
    field: dict[str, Any] = {
        "name": name,
        "label": label,
        "type": "select",
        "options": list(options),
    }
    return _with_meta(
        field,
        required=required,
        hint=hint,
        default=default if default != "" else _MISSING,
    )


def number_field(
    name: str,
    label: str,
    *,
    required: bool = False,
    min_value: int | float | None = None,
    max_value: int | float | None = None,
    default: int | float | None = None,
    hint: str = "",
) -> dict[str, Any]:
    """Build a finite numeric field descriptor with optional bounds."""
    field: dict[str, Any] = {"name": name, "label": label, "type": "number"}
    if min_value is not None:
        field["min"] = min_value
    if max_value is not None:
        field["max"] = max_value
    return _with_meta(
        field,
        required=required,
        hint=hint,
        default=default if default is not None else _MISSING,
    )


def group_field(
    name: str,
    label: str,
    fields: list[dict[str, Any]],
    *,
    description: str = "",
    hint: str = "",
) -> dict[str, Any]:
    """Build a nested object group field descriptor."""
    field: dict[str, Any] = {
        "name": name,
        "label": label,
        "type": "group",
        "fields": fields,
    }
    if description:
        field["description"] = description
    return _with_meta(field, hint=hint)


def array_field(
    name: str,
    label: str,
    fields: list[dict[str, Any]],
    *,
    min_rows: int = 0,
    max_rows: int | None = None,
    item_label: str = "",
    hint: str = "",
) -> dict[str, Any]:
    """Build a repeatable object-list field descriptor."""
    field: dict[str, Any] = {
        "name": name,
        "label": label,
        "type": "array",
        "fields": fields,
        "minRows": min_rows,
    }
    if max_rows is not None:
        field["maxRows"] = max_rows
    if item_label:
        field["itemLabel"] = item_label
    return _with_meta(field, hint=hint)


def cta_fields(
    name: str,
    label: str,
    *,
    text_key: str = "text",
    href_key: str = "href",
    max_text: int = 60,
    include_variant: bool = False,
) -> dict[str, Any]:
    """Build a standard CTA button group with text, href, and optional variant."""
    fields: list[dict[str, Any]] = [
        text_field(
            text_key,
            "Button Text",
            max_length=max_text,
            hint=f"Max {max_text} characters.",
        ),
        text_field(
            href_key,
            "Link URL or Anchor",
            max_length=255,
            hint="e.g. /contact, /products, #extensions",
        ),
    ]
    if include_variant:
        variant_options = [
            {"value": value, "label": opt_label}
            for value, opt_label in CTA_VARIANT_CHOICES
        ]
        fields.append(
            select_field("variant", "Button Variant", variant_options, default="primary")
        )
    return group_field(name, label, fields)


def tab_def(
    key: str,
    label: str,
    description: str,
    fields: list[dict[str, Any]],
    *,
    nested: bool = True,
) -> dict[str, Any]:
    """Build a top-level editor tab definition matching SchemaDocumentEditor."""
    tab: dict[str, Any] = {
        "name": key,
        "label": label,
        "description": description,
        "fields": fields,
    }
    if not nested:
        tab["nested"] = False
    return tab


def iter_top_level_fields(schema: dict[str, Any]) -> list[dict[str, Any]]:
    """Return top-level field/group specs matching the JSON structure of `content`."""
    top_level: list[dict[str, Any]] = []
    for tab in schema.get("tabs", []):
        if tab.get("nested", True):
            top_level.append(
                {
                    "name": tab["name"],
                    "label": tab.get("label", tab["name"]),
                    "type": "group",
                    "fields": tab.get("fields", []),
                }
            )
        else:
            top_level.extend(tab.get("fields", []))
    return top_level


def _set_error(errors: dict[str, str], path: str, message: str) -> None:
    errors.setdefault(path, message)


def _validate_text_like(
    field: dict[str, Any], value: Any, path: str, errors: dict[str, str]
) -> str:
    required = bool(field.get("required", False))
    if value is _MISSING:
        if required:
            _set_error(errors, path, "This field is required and cannot be blank.")
        return str(field.get("default", ""))
    if value is None or value == "":
        if required:
            _set_error(errors, path, "This field is required and cannot be blank.")
        return ""
    if not isinstance(value, str):
        _set_error(errors, path, "Must be a string.")
        return ""
    if required and not value.strip():
        _set_error(errors, path, "This field is required and cannot be blank.")
        return value
    max_len = field.get("maxLength")
    if max_len is not None and len(value) > max_len:
        _set_error(errors, path, f"Must be at most {max_len} characters.")
    return value


def _validate_hex_color(
    field: dict[str, Any], value: Any, path: str, errors: dict[str, str]
) -> str:
    required = bool(field.get("required", False))
    if value is _MISSING:
        if required:
            _set_error(errors, path, "This field is required and cannot be blank.")
        return str(field.get("default", ""))
    if value is None or value == "":
        if required:
            _set_error(errors, path, "This field is required and cannot be blank.")
        return ""
    if not isinstance(value, str) or not HEX_COLOR_RE.fullmatch(value):
        _set_error(errors, path, "Enter a valid 6-digit hex color (e.g. #158BFF).")
        return value if isinstance(value, str) else ""
    return value


def _validate_number(
    field: dict[str, Any], value: Any, path: str, errors: dict[str, str]
) -> int | float | None:
    required = bool(field.get("required", False))
    if value is _MISSING:
        if required:
            _set_error(errors, path, "This field is required.")
        return field.get("default")
    if value is None:
        if required:
            _set_error(errors, path, "This field is required.")
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        _set_error(errors, path, "Must be a finite number.")
        return None
    min_val = field.get("min")
    max_val = field.get("max")
    if min_val is not None and value < min_val:
        _set_error(errors, path, f"Must be at least {min_val}.")
    if max_val is not None and value > max_val:
        _set_error(errors, path, f"Must be at most {max_val}.")
    return value


def _validate_checkbox(
    field: dict[str, Any], value: Any, path: str, errors: dict[str, str]
) -> bool:
    if value is _MISSING:
        return bool(field.get("default", False))
    if not isinstance(value, bool):
        _set_error(errors, path, "Must be a boolean.")
        return bool(field.get("default", False))
    return value


def _validate_select(
    field: dict[str, Any], value: Any, path: str, errors: dict[str, str]
) -> str:
    required = bool(field.get("required", False))
    if value is _MISSING:
        if required:
            _set_error(errors, path, "This field is required.")
        return str(field.get("default", ""))
    if value is None or value == "":
        if required:
            _set_error(errors, path, "This field is required.")
        return ""
    if not isinstance(value, str):
        _set_error(errors, path, "Must be a string.")
        return ""
    valid_values = {
        opt["value"] if isinstance(opt, dict) else opt
        for opt in field.get("options", [])
    }
    if value not in valid_values:
        _set_error(errors, path, f"Invalid option '{value}'.")
    return value


_SCALAR_VALIDATORS = {
    "text": _validate_text_like,
    "textarea": _validate_text_like,
    "hex_color": _validate_hex_color,
    "number": _validate_number,
    "checkbox": _validate_checkbox,
    "select": _validate_select,
}


def _validate_mapping(
    fields: list[dict[str, Any]],
    raw_mapping: dict[str, Any],
    prefix: str,
    *,
    partial: bool,
    in_array_item: bool,
    errors: dict[str, str],
    media_refs: list[tuple[str, int]],
) -> dict[str, Any]:
    allowed = {child["name"] for child in fields}
    for extra_key in raw_mapping:
        if extra_key not in allowed:
            err_path = f"{prefix}.{extra_key}" if prefix else str(extra_key)
            _set_error(errors, err_path, f"Unknown field '{extra_key}'.")

    normalized: dict[str, Any] = {}
    for child in fields:
        child_name = child["name"]
        child_path = f"{prefix}.{child_name}" if prefix else child_name
        if child_name not in raw_mapping:
            if partial and not in_array_item:
                continue
            raw_val: Any = _MISSING
        else:
            raw_val = raw_mapping[child_name]

        normalized[child_name] = _validate_field(
            child,
            raw_val,
            child_path,
            partial=partial,
            in_array_item=in_array_item,
            errors=errors,
            media_refs=media_refs,
        )
    return normalized


def _validate_field(
    field: dict[str, Any],
    value: Any,
    path: str,
    *,
    partial: bool,
    in_array_item: bool,
    errors: dict[str, str],
    media_refs: list[tuple[str, int]],
) -> Any:
    ftype = field["type"]

    scalar_validator = _SCALAR_VALIDATORS.get(ftype)
    if scalar_validator is not None:
        return scalar_validator(field, value, path, errors)

    if ftype == "media":
        required = bool(field.get("required", False))
        if value is _MISSING or value is None:
            if required:
                _set_error(errors, path, "This field is required.")
            return None
        if isinstance(value, bool) or not isinstance(value, int):
            _set_error(errors, path, "Media reference must be a media ID integer.")
            return None
        if value <= 0 or value > _MAX_INT64:
            _set_error(
                errors,
                path,
                "Media reference must be a positive 64-bit integer ID.",
            )
            return None
        media_refs.append((path, value))
        return value

    if ftype == "group":
        raw_group = {} if value is _MISSING else value
        if not isinstance(raw_group, dict):
            _set_error(errors, path, "Must be an object.")
            return {}
        return _validate_mapping(
            field.get("fields", []),
            raw_group,
            path,
            partial=partial,
            in_array_item=in_array_item,
            errors=errors,
            media_refs=media_refs,
        )

    if ftype == "array":
        min_rows = field.get("minRows")
        max_rows = field.get("maxRows")
        if value is _MISSING:
            items: list[Any] = []
        elif not isinstance(value, list):
            _set_error(errors, path, "Must be a list.")
            return []
        else:
            items = value

        if min_rows is not None and len(items) < min_rows:
            _set_error(errors, path, f"Must contain at least {min_rows} item(s).")
        if max_rows is not None and len(items) > max_rows:
            _set_error(errors, path, f"Must contain at most {max_rows} item(s).")

        item_fields = field.get("fields", [])
        normalized_items: list[dict[str, Any]] = []
        for idx, item in enumerate(items):
            item_path = f"{path}[{idx}]"
            if not isinstance(item, dict):
                _set_error(errors, item_path, "Must be an object.")
                continue
            normalized_items.append(
                _validate_mapping(
                    item_fields,
                    item,
                    item_path,
                    partial=partial,
                    in_array_item=True,
                    errors=errors,
                    media_refs=media_refs,
                )
            )
        return normalized_items

    _set_error(errors, path, f"Unsupported field type '{ftype}'.")
    return value


def validate_content(
    schema: dict[str, Any],
    content: Any,
    *,
    partial: bool = False,
) -> tuple[dict[str, Any], dict[str, str]]:
    """Validate and normalize `content` against a declarative CMS `schema`.

    Returns `(normalized_content, errors)` where `errors` maps field dot-paths to error
    strings. When `partial=True`, omitted top-level keys (and omitted keys inside
    non-array groups) are left absent in `normalized_content` for safe PATCH merging.
    """
    if not isinstance(content, dict):
        return {}, {"content": "Content must be a JSON object."}

    errors: dict[str, str] = {}
    media_refs: list[tuple[str, int]] = []

    normalized = _validate_mapping(
        iter_top_level_fields(schema),
        content,
        "",
        partial=partial,
        in_array_item=False,
        errors=errors,
        media_refs=media_refs,
    )

    if media_refs:
        referenced_ids = {media_id for _, media_id in media_refs}
        existing_ids = set(
            PegattoMedia.objects.filter(id__in=referenced_ids).values_list(
                "id", flat=True
            )
        )
        for path, media_id in media_refs:
            if media_id not in existing_ids:
                _set_error(errors, path, f"Media {media_id} does not exist.")

    return normalized, errors
