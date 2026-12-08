"""Declarative schema builders and content validation engine for foyertech_cms."""

import re
from typing import Any

from foyertech_cms.models import FoyertechMedia

HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


def text_field(
    name: str,
    label: str,
    *,
    max_length: int | None = None,
    required: bool = False,
    description: str = "",
) -> dict[str, Any]:
    field: dict[str, Any] = {"name": name, "label": label, "type": "text"}
    if required:
        field["required"] = True
    if max_length is not None:
        field["maxLength"] = max_length
    if description:
        field["description"] = description
    return field


def textarea_field(
    name: str,
    label: str,
    *,
    max_length: int | None = None,
    required: bool = False,
    description: str = "",
) -> dict[str, Any]:
    field: dict[str, Any] = {"name": name, "label": label, "type": "textarea"}
    if required:
        field["required"] = True
    if max_length is not None:
        field["maxLength"] = max_length
    if description:
        field["description"] = description
    return field


def hex_color_field(
    name: str,
    label: str,
    *,
    required: bool = False,
    description: str = "#RRGGBB",
) -> dict[str, Any]:
    field: dict[str, Any] = {
        "name": name,
        "label": label,
        "type": "hex_color",
        "maxLength": 7,
    }
    if required:
        field["required"] = True
    if description:
        field["description"] = description
    return field


def media_field(
    name: str,
    label: str,
    *,
    required: bool = False,
    description: str = "",
) -> dict[str, Any]:
    field: dict[str, Any] = {"name": name, "label": label, "type": "media"}
    if required:
        field["required"] = True
    if description:
        field["description"] = description
    return field


def checkbox_field(
    name: str,
    label: str,
    *,
    default_value: bool = False,
    description: str = "",
) -> dict[str, Any]:
    field: dict[str, Any] = {
        "name": name,
        "label": label,
        "type": "checkbox",
        "defaultValue": default_value,
    }
    if description:
        field["description"] = description
    return field


def select_field(
    name: str,
    label: str,
    options: list[dict[str, str]],
    *,
    default_value: str | None = None,
    required: bool = False,
    description: str = "",
) -> dict[str, Any]:
    field: dict[str, Any] = {
        "name": name,
        "label": label,
        "type": "select",
        "options": options,
    }
    if default_value is not None:
        field["defaultValue"] = default_value
    if required:
        field["required"] = True
    if description:
        field["description"] = description
    return field


def number_field(
    name: str,
    label: str,
    *,
    required: bool = False,
    min_value: int | float | None = None,
    max_value: int | float | None = None,
    description: str = "",
) -> dict[str, Any]:
    field: dict[str, Any] = {"name": name, "label": label, "type": "number"}
    if required:
        field["required"] = True
    if min_value is not None:
        field["min"] = min_value
    if max_value is not None:
        field["max"] = max_value
    if description:
        field["description"] = description
    return field


def group_field(
    name: str,
    label: str,
    fields: list[dict[str, Any]],
    *,
    description: str = "",
    callout_triplet: bool = False,
) -> dict[str, Any]:
    field: dict[str, Any] = {
        "name": name,
        "label": label,
        "type": "group",
        "fields": fields,
    }
    if description:
        field["description"] = description
    if callout_triplet:
        field["callout_triplet"] = True
    return field


def array_field(
    name: str,
    label: str,
    fields: list[dict[str, Any]],
    *,
    min_rows: int | None = None,
    max_rows: int | None = None,
    required: bool = False,
    description: str = "",
) -> dict[str, Any]:
    field: dict[str, Any] = {
        "name": name,
        "label": label,
        "type": "array",
        "fields": fields,
    }
    if required:
        field["required"] = True
    if min_rows is not None:
        field["minRows"] = min_rows
    if max_rows is not None:
        field["maxRows"] = max_rows
    if description:
        field["description"] = description
    return field


def cta_fields(name: str, label: str, label_max_length: int = 36) -> dict[str, Any]:
    return group_field(
        name,
        label,
        [
            text_field(
                "label",
                "Button Label",
                max_length=label_max_length,
                description=f"Max {label_max_length} characters (keeps button single-line).",
            ),
            text_field(
                "href",
                "Link URL or Anchor",
                max_length=255,
                description="e.g. #identity, /contact-us, /careers",
            ),
        ],
    )


def tab_def(
    name: str,
    label: str,
    description: str,
    fields: list[dict[str, Any]],
    *,
    nested: bool = True,
) -> dict[str, Any]:
    tab: dict[str, Any] = {
        "name": name,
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


def _add_error(errors: dict[str, list[str]], path: str, message: str) -> None:
    errors.setdefault(path, []).append(message)


def _is_non_empty_str(value: Any) -> bool:
    return isinstance(value, str) and len(value.strip()) > 0


def _validate_field(
    field: dict[str, Any],
    value: Any,
    path: str,
    *,
    partial: bool,
    in_array_item: bool,
    errors: dict[str, list[str]],
    media_refs: list[tuple[str, int]],
) -> None:
    ftype = field["type"]
    required = bool(field.get("required", False))

    if ftype in ("text", "textarea"):
        if value is None or value == "":
            if required:
                _add_error(errors, path, "This field is required and cannot be blank.")
            return
        if not isinstance(value, str):
            _add_error(errors, path, "Must be a string.")
            return
        if required and not value.strip():
            _add_error(errors, path, "This field is required and cannot be blank.")
            return
        max_len = field.get("maxLength")
        if max_len is not None and len(value) > max_len:
            _add_error(errors, path, f"Must be at most {max_len} characters.")
        return

    if ftype == "hex_color":
        if value is None or value == "":
            if required:
                _add_error(errors, path, "This field is required and cannot be blank.")
            return
        if not isinstance(value, str):
            _add_error(errors, path, "Enter a valid 6-digit hex color (e.g. #2A9DF4).")
            return
        if not HEX_COLOR_RE.fullmatch(value):
            _add_error(errors, path, "Enter a valid 6-digit hex color (e.g. #2A9DF4).")
        return

    if ftype == "number":
        if value is None:
            if required:
                _add_error(errors, path, "This field is required.")
            return
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            _add_error(errors, path, "Must be a number.")
            return
        min_val = field.get("min")
        max_val = field.get("max")
        if min_val is not None and value < min_val:
            _add_error(errors, path, f"Must be at least {min_val}.")
        if max_val is not None and value > max_val:
            _add_error(errors, path, f"Must be at most {max_val}.")
        return

    if ftype == "checkbox":
        if value is not None and not isinstance(value, bool):
            _add_error(errors, path, "Must be a boolean.")
        return

    if ftype == "select":
        if value is None or value == "":
            if required:
                _add_error(errors, path, "This field is required.")
            return
        if not isinstance(value, str):
            _add_error(errors, path, "Must be a string.")
            return
        options = field.get("options", [])
        valid_values = {
            opt["value"] if isinstance(opt, dict) else opt for opt in options
        }
        if value not in valid_values:
            _add_error(errors, path, f"Invalid option '{value}'.")
        return

    if ftype == "media":
        if value is None:
            if required:
                _add_error(errors, path, "This field is required.")
            return
        if isinstance(value, bool) or not isinstance(value, int):
            _add_error(errors, path, "Media reference must be a media ID integer.")
            return
        media_refs.append((path, value))
        return

    if ftype == "group":
        if value is None:
            if partial and not in_array_item:
                return
            value = {}
        if not isinstance(value, dict):
            _add_error(errors, path, "Must be an object.")
            return

        if field.get("callout_triplet"):
            triplet_keys = ("text", "ctaLabel", "ctaHref")
            filled = {key: _is_non_empty_str(value.get(key)) for key in triplet_keys}
            if any(filled.values()) and not all(filled.values()):
                for key in triplet_keys:
                    if not filled[key]:
                        _add_error(
                            errors,
                            f"{path}.{key}",
                            "Fill all 3 callout fields (text, ctaLabel, ctaHref) or leave all 3 blank.",
                        )

        for child in field.get("fields", []):
            child_name = child["name"]
            if partial and not in_array_item and child_name not in value:
                continue
            _validate_field(
                child,
                value.get(child_name),
                f"{path}.{child_name}",
                partial=partial,
                in_array_item=in_array_item,
                errors=errors,
                media_refs=media_refs,
            )
        return

    if ftype == "array":
        min_rows = field.get("minRows")
        max_rows = field.get("maxRows")
        if value is None:
            if not partial or in_array_item:
                if required or (min_rows is not None and min_rows > 0):
                    needed = min_rows if min_rows is not None else 1
                    _add_error(errors, path, f"Must contain at least {needed} item(s).")
            return
        if not isinstance(value, list):
            _add_error(errors, path, "Must be a list.")
            return
        if min_rows is not None and len(value) < min_rows:
            _add_error(errors, path, f"Must contain at least {min_rows} item(s).")
        if max_rows is not None and len(value) > max_rows:
            _add_error(errors, path, f"Must contain at most {max_rows} item(s).")

        for idx, item in enumerate(value):
            item_path = f"{path}[{idx}]"
            if not isinstance(item, dict):
                _add_error(errors, item_path, "Must be an object.")
                continue
            for child in field.get("fields", []):
                child_name = child["name"]
                _validate_field(
                    child,
                    item.get(child_name),
                    f"{item_path}.{child_name}",
                    partial=partial,
                    in_array_item=True,
                    errors=errors,
                    media_refs=media_refs,
                )
        return


def validate_content(
    schema: dict[str, Any],
    content: dict[str, Any],
    *,
    partial: bool = False,
) -> dict[str, list[str]]:
    """Validate `content` against a declarative CMS `schema`.

    Returns `{field_path: [error_messages]}`. An empty dict `{}` means valid.
    When `partial=True`, only top-level keys present in `content` are validated.
    """
    if not isinstance(content, dict):
        return {"_root": ["Content must be a JSON object."]}

    errors: dict[str, list[str]] = {}
    media_refs: list[tuple[str, int]] = []

    for section in iter_top_level_fields(schema):
        section_name = section["name"]
        if partial and section_name not in content:
            continue
        _validate_field(
            section,
            content.get(section_name),
            section_name,
            partial=partial,
            in_array_item=False,
            errors=errors,
            media_refs=media_refs,
        )

    if media_refs:
        referenced_ids = {media_id for _, media_id in media_refs}
        existing_ids = set(
            FoyertechMedia.objects.filter(id__in=referenced_ids).values_list(
                "id", flat=True
            )
        )
        for path, media_id in media_refs:
            if media_id not in existing_ids:
                _add_error(errors, path, f"Media ID {media_id} does not exist.")

    return errors
