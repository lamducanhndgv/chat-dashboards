import pytest

from backend.settings import get_settings
from backend.sql_tool import QueryResult
from backend.widgets.catalog import catalog_prompt, load_catalog
from backend.widgets.operations import (
    BindingError,
    build_operations,
    envelope,
    validate_components,
)

CATALOG = load_catalog(get_settings(require_key=False).catalog_path)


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


def _bad(mutate):
    comps = _good()
    mutate(comps)
    with pytest.raises(BindingError):
        validate_components(comps, CATALOG)


def test_validate_rejects_nested_dict_data():
    _bad(lambda c: c[1].update(extra={"rows": [{"x": 1}]}))


def test_validate_rejects_list_of_lists():
    _bad(lambda c: c[1].update(yKeys=[[1, 2]]))


def test_validate_rejects_scalar_list_in_unknown_prop():
    _bad(lambda c: c[1].update(extra=[1, 2, 3]))


def test_validate_rejects_unknown_prop():
    _bad(lambda c: c[1].update(bogus="x"))


def test_validate_rejects_bad_enum():
    comps = [{"id": "root", "component": "Metric", "label": "T", "value": {"path": "/rows/0/t"}, "format": "euro"}]
    with pytest.raises(BindingError):
        validate_components(comps, CATALOG)


def test_validate_rejects_missing_required_xkey():
    _bad(lambda c: c[1].pop("xKey"))


def test_validate_rejects_bad_datatable_column():
    comps = [
        {"id": "root", "component": "DataTable", "data": {"path": "/rows"}, "columns": [{"key": "a", "label": "A", "x": 1}]}
    ]
    with pytest.raises(BindingError):
        validate_components(comps, CATALOG)
    comps[0]["columns"] = [{"key": "a", "label": "A", "format": "bad"}]
    with pytest.raises(BindingError):
        validate_components(comps, CATALOG)


def test_validate_rejects_non_dict_component():
    with pytest.raises(BindingError):
        validate_components(_good() + ["oops"], CATALOG)


def test_validate_rejects_duplicate_id():
    _bad(lambda c: c.append(dict(c[1])))


def test_validate_rejects_basic_component_data():
    comps = [{"id": "root", "component": "Column", "children": ["a"], "extra": {"x": [1]}}]
    with pytest.raises(BindingError):
        validate_components(comps, CATALOG)
    comps = [{"id": "root", "component": "Text", "text": [{"a": 1}]}]
    with pytest.raises(BindingError):
        validate_components(comps, CATALOG)


def test_validate_accepts_template_children():
    comps = [{"id": "root", "component": "Row", "children": {"componentId": "x", "path": "/rows"}}]
    validate_components(comps, CATALOG)


def test_build_operations_does_not_alias_rows():
    result = _result()
    ops = build_operations("s1", _good(), result, "dashboard-catalog", is_update=False)
    ops[-1]["updateDataModel"]["value"]["rows"][0]["day"] = "X"
    assert result.rows[0]["day"] == "Mon"
