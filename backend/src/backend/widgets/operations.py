"""Validate designed component trees and build A2UI operations.

Data fidelity: widget data is only ever written from the exact SQL query rows
(``result``); components may only *bind* to ``/rows`` paths, never carry data.
"""

from typing import Any

from ag_ui_a2ui_toolkit import (
    A2UI_OPERATIONS_KEY,
    create_surface,
    update_components,
    update_data_model,
)

from backend.sql_tool import QueryResult

BASIC_COMPONENTS = {"Column", "Row", "Text"}


class BindingError(ValueError):
    """Raised when a component tree violates the data-binding rules."""


def _is_bound_value(value: Any) -> bool:
    return (
        isinstance(value, dict)
        and set(value) == {"path"}
        and isinstance(value["path"], str)
        and (value["path"] == "/rows" or value["path"].startswith("/rows/"))
    )


def _has_row_like_data(value: Any) -> bool:
    return isinstance(value, list) and any(isinstance(v, dict) for v in value)


def validate_components(components: list[dict], catalog: dict) -> None:
    if not any(c.get("id") == "root" for c in components):
        raise BindingError("component tree has no component with id 'root'")
    custom = catalog["components"]
    for comp in components:
        cid, name = comp.get("id"), comp.get("component")
        if name in BASIC_COMPONENTS:
            spec_props: dict = {}
        elif name in custom:
            spec_props = custom[name]["props"]
        else:
            raise BindingError(f"component {cid!r}: unknown component {name!r}")
        for prop, spec in spec_props.items():
            if spec.get("bound"):
                if prop not in comp:
                    if not spec.get("optional"):
                        raise BindingError(f"{name} {cid!r}: missing bound prop {prop!r}")
                elif not _is_bound_value(comp[prop]):
                    raise BindingError(
                        f"{name} {cid!r}: prop {prop!r} must be exactly "
                        f'{{"path": "/rows..."}}, got {comp[prop]!r}'
                    )
        for prop, value in comp.items():
            if prop in ("id", "component") or spec_props.get(prop, {}).get("bound"):
                continue
            if name == "DataTable" and prop == "columns":
                continue
            if _has_row_like_data(value):
                raise BindingError(
                    f"{name} {cid!r}: prop {prop!r} carries literal row-like data"
                )


def build_operations(
    surface_id: str,
    components: list[dict],
    result: QueryResult,
    catalog_id: str,
    is_update: bool,
) -> list[dict]:
    ops: list[dict] = []
    if not is_update:
        ops.append(create_surface(surface_id, catalog_id))
    ops.append(update_components(surface_id, components))
    ops.append(
        update_data_model(
            surface_id,
            {"rows": result.rows, "columns": result.columns, "truncated": result.truncated},
        )
    )
    return ops


def envelope(ops: list[dict]) -> dict:
    return {A2UI_OPERATIONS_KEY: ops}
