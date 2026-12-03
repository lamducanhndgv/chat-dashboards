"""Validate designed component trees and build A2UI operations.

Data fidelity: widget data is only ever written from the exact SQL query rows
(``result``); components may only *bind* to ``/rows`` paths, never carry data.
"""

import copy
from typing import Any

from ag_ui_a2ui_toolkit import (
    A2UI_OPERATIONS_KEY,
    create_surface,
    update_components,
    update_data_model,
)

from backend.sql_tool import QueryResult

class BindingError(ValueError):
    """Raised when a component tree violates the data-binding rules."""


def _is_bound_value(value: Any) -> bool:
    return (
        isinstance(value, dict)
        and set(value) == {"path"}
        and isinstance(value["path"], str)
        and (value["path"] == "/rows" or value["path"].startswith("/rows/"))
    )


_COLUMN_FORMATS = {"number", "currency", "percent"}
_BASIC_PROPS: dict[str, dict[str, str]] = {
    "Column": {"children": "children", "align": "str", "justify": "str", "weight": "any"},
    "Row": {"children": "children", "align": "str", "justify": "str", "weight": "any"},
    "Text": {"text": "str", "variant": "str", "weight": "any"},
}


def _is_str_list(value: Any) -> bool:
    return isinstance(value, list) and all(isinstance(v, str) for v in value)


def _is_scalar(value: Any) -> bool:
    return isinstance(value, (str, int, float, bool)) or value is None


def _valid_children(value: Any) -> bool:
    if _is_str_list(value):
        return True
    return (
        isinstance(value, dict)
        and set(value) == {"componentId", "path"}
        and isinstance(value["componentId"], str)
        and isinstance(value["path"], str)
        and (value["path"] == "/rows" or value["path"].startswith("/rows/"))
    )


def _valid_columns(value: Any) -> bool:
    if not isinstance(value, list):
        return False
    for col in value:
        if not isinstance(col, dict):
            return False
        keys = set(col)
        if not {"key", "label"} <= keys <= {"key", "label", "format"}:
            return False
        if not all(isinstance(v, str) for v in col.values()):
            return False
        if "format" in col and col["format"] not in _COLUMN_FORMATS:
            return False
    return True


def _check_basic_prop(kind: str, value: Any) -> bool:
    if kind == "children":
        return _valid_children(value)
    if kind == "str":
        return isinstance(value, str)
    return _is_scalar(value)


def _check_custom_prop(name: str, prop: str, spec: dict, value: Any) -> bool:
    if spec.get("bound"):
        return _is_bound_value(value)
    if name == "DataTable" and prop == "columns":
        return _valid_columns(value)
    if "enum" in spec:
        return isinstance(value, str) and value in spec["enum"]
    kind = spec["type"]
    if kind == "string":
        return isinstance(value, str)
    if kind == "string[]":
        return _is_str_list(value)
    if kind == "boolean":
        return isinstance(value, bool)
    return False  # unknown declared type: refuse rather than allow arbitrary data


def validate_components(components: list[dict], catalog: dict) -> None:
    """Raise BindingError unless every component only binds to ``/rows`` data."""
    custom = catalog["components"]
    seen: set[str] = set()
    for comp in components:
        if not isinstance(comp, dict):
            raise BindingError(f"component must be an object, got {type(comp).__name__}")
        cid, name = comp.get("id"), comp.get("component")
        if not isinstance(cid, str):
            raise BindingError(f"component id must be a string, got {cid!r}")
        if cid in seen:
            raise BindingError(f"duplicate component id {cid!r}")
        seen.add(cid)
        body = {k: v for k, v in comp.items() if k not in ("id", "component")}
        if name in _BASIC_PROPS:
            allowed = _BASIC_PROPS[name]
            for prop, value in body.items():
                if prop not in allowed:
                    raise BindingError(f"{name} {cid!r}: unknown prop {prop!r}")
                if not _check_basic_prop(allowed[prop], value):
                    raise BindingError(f"{name} {cid!r}: invalid value for prop {prop!r}")
        elif name in custom:
            props = custom[name]["props"]
            for prop in body:
                if prop not in props:
                    raise BindingError(f"{name} {cid!r}: unknown prop {prop!r}")
            for prop, spec in props.items():
                if prop not in body:
                    if not spec.get("optional"):
                        raise BindingError(f"{name} {cid!r}: missing required prop {prop!r}")
                elif not _check_custom_prop(name, prop, spec, body[prop]):
                    raise BindingError(
                        f"{name} {cid!r}: invalid value for prop {prop!r}: {body[prop]!r}"
                    )
        else:
            raise BindingError(f"component {cid!r}: unknown component {name!r}")
    if "root" not in seen:
        raise BindingError("component tree has no component with id 'root'")


def build_operations(
    surface_id: str,
    components: list[dict],
    result: QueryResult,
    catalog_id: str,
    is_update: bool,
) -> list[dict]:
    """Build the A2UI ops; the data model comes only from ``result``.

    Callers must run ``validate_components`` on ``components`` first.
    """
    ops: list[dict] = []
    if not is_update:
        ops.append(create_surface(surface_id, catalog_id))
    ops.append(update_components(surface_id, components))
    ops.append(
        update_data_model(
            surface_id,
            {"rows": copy.deepcopy(result.rows), "columns": result.columns, "truncated": result.truncated},
        )
    )
    return ops


def envelope(ops: list[dict]) -> dict:
    return {A2UI_OPERATIONS_KEY: ops}
