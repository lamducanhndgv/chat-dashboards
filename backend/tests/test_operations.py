from pathlib import Path

import pytest

from backend.sql_tool import QueryResult
from backend.widgets.catalog import catalog_prompt, load_catalog
from backend.widgets.operations import (
    BindingError,
    build_operations,
    envelope,
    validate_components,
)

CATALOG = load_catalog(Path(__file__).resolve().parents[2] / "shared" / "a2ui-catalog.json")


def _result(rows=None):
    rows = [{"day": "Mon", "orders": 3}, {"day": "Tue", "orders": 5}] if rows is None else rows
    return QueryResult(columns=["day", "orders"], rows=rows, truncated=False)


def _good():
    return [
        {"id": "root", "component": "WidgetCard", "title": "Orders", "child": "c"},
        {"id": "c", "component": "BarChart", "data": {"path": "/rows"}, "xKey": "day", "yKeys": ["orders"]},
    ]


def test_build_operations_data_equals_rows():
    result = _result()
    ops = build_operations("s1", _good(), result, "dashboard-catalog", is_update=False)
    assert "createSurface" in ops[0]
    value = ops[-1]["updateDataModel"]["value"]
    assert value["rows"] == result.rows
    assert value["columns"] == result.columns
    assert value["truncated"] is False
    assert envelope(ops) == {"a2ui_operations": ops}


def test_build_operations_update_has_no_create():
    ops = build_operations("s1", _good(), _result(), "dashboard-catalog", is_update=True)
    assert [next(k for k in op if k != "version") for op in ops] == [
        "updateComponents",
        "updateDataModel",
    ]


def test_build_operations_empty_rows():
    ops = build_operations("s1", _good(), _result([]), "dashboard-catalog", is_update=False)
    assert ops[-1]["updateDataModel"]["value"]["rows"] == []


def test_validate_rejects_literal_data():
    comps = _good()
    comps[1]["data"] = [{"x": 1}]
    with pytest.raises(BindingError):
        validate_components(comps, CATALOG)


def test_validate_rejects_literal_data_in_other_prop():
    comps = _good()
    comps[1]["extra"] = [{"x": 1}]
    with pytest.raises(BindingError):
        validate_components(comps, CATALOG)


def test_validate_rejects_non_rows_path():
    comps = _good()
    comps[1]["data"] = {"path": "/other"}
    with pytest.raises(BindingError):
        validate_components(comps, CATALOG)


def test_validate_rejects_metric_number():
    comps = [{"id": "root", "component": "Metric", "label": "T", "value": 42, "format": "number"}]
    with pytest.raises(BindingError):
        validate_components(comps, CATALOG)


def test_validate_rejects_unknown_component():
    with pytest.raises(BindingError):
        validate_components([{"id": "root", "component": "Nope"}], CATALOG)


def test_validate_requires_root():
    comps = _good()
    comps[0]["id"] = "top"
    with pytest.raises(BindingError):
        validate_components(comps, CATALOG)


def test_validate_accepts_good_tree():
    comps = [
        {"id": "root", "component": "WidgetCard", "title": "T", "child": "m"},
        {"id": "m", "component": "Metric", "label": "Total", "value": {"path": "/rows/0/total"}, "format": "number"},
        {"id": "b", "component": "BarChart", "data": {"path": "/rows"}, "xKey": "a", "yKeys": ["b"]},
        {"id": "t", "component": "DataTable", "data": {"path": "/rows"}, "columns": [{"key": "a", "label": "A"}]},
        {"id": "col", "component": "Column", "children": ["m", "b"]},
    ]
    validate_components(comps, CATALOG)


def test_catalog_prompt_lists_components():
    text = catalog_prompt(CATALOG)
    for name in ("WidgetCard", "Metric", "BarChart", "LineChart", "PieChart", "DataTable"):
        assert name in text
    assert "number|currency|percent" in text
