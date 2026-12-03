import asyncio
import json

import pytest

from backend.settings import get_settings
from backend.widgets.catalog import load_catalog
from backend.widgets.designer import ClaudeDesigner, DesignError, WidgetDesign

CATALOG = load_catalog(get_settings(require_key=False).catalog_path)

GOOD = [
    {"id": "root", "component": "WidgetCard", "title": "Orders", "child": "c"},
    {"id": "c", "component": "BarChart", "data": {"path": "/rows"}, "xKey": "day", "yKeys": ["orders"]},
]
BAD = [
    {"id": "root", "component": "WidgetCard", "title": "Orders", "child": "c"},
    {"id": "c", "component": "BarChart", "data": [{"day": "Mon", "orders": 3}], "xKey": "day", "yKeys": ["orders"]},
]


def _design(components):
    return WidgetDesign(title="Orders", description="Orders per day", components=components)


def _designer(responses, prompts):
    async def invoke(prompt: str) -> WidgetDesign:
        prompts.append(prompt)
        return responses[len(prompts) - 1]

    return ClaudeDesigner(model=None, catalog=CATALOG, invoke=invoke)


def _run(designer, rows=None):
    rows = rows if rows is not None else [{"day": "Mon", "orders": 3}]
    return asyncio.run(designer.design("orders per day", ["day", "orders"], rows, None))


def test_designer_returns_valid_design():
    prompts = []
    out = _run(_designer([_design(GOOD)], prompts))
    assert out.components == GOOD
    assert len(prompts) == 1


def test_designer_retries_on_invalid():
    prompts = []
    out = _run(_designer([_design(BAD), _design(GOOD)], prompts))
    assert out.components == GOOD
    assert len(prompts) == 2
    assert "invalid value for prop 'data'" in prompts[1]


def test_designer_gives_up_after_two():
    prompts = []
    with pytest.raises(DesignError):
        _run(_designer([_design(BAD), _design(BAD)], prompts))
    assert len(prompts) == 2


def test_prompt_sends_at_most_five_rows():
    prompts = []
    rows = [{"day": f"d{i}", "orders": i} for i in range(50)]
    _run(_designer([_design(GOOD)], prompts), rows)
    assert "d4" in prompts[0] and "d5" not in prompts[0]
    assert prompts[0].count('"day": "d') == 5


def test_prompt_serializes_non_json_values():
    from datetime import date

    prompts = []
    _run(_designer([_design(GOOD)], prompts), [{"day": date(2026, 12, 3), "orders": 1}])
    assert "2026-12-03" in prompts[0]
    json.dumps(prompts[0])


def _bad_key_design(component):
    return _design([
        {"id": "root", "component": "WidgetCard", "title": "T", "child": "c"},
        {"id": "c", "data": {"path": "/rows"}, **component},
    ])


@pytest.mark.parametrize(
    "component, missing",
    [
        ({"component": "BarChart", "xKey": "revenue", "yKeys": ["orders"]}, "revenue"),
        ({"component": "LineChart", "xKey": "day", "yKeys": ["orders", "nope"]}, "nope"),
        ({"component": "PieChart", "nameKey": "day", "valueKey": "total"}, "total"),
        ({"component": "DataTable", "columns": [{"key": "ghost", "label": "G"}]}, "ghost"),
    ],
)
def test_designer_rejects_unknown_column_keys(component, missing):
    prompts = []
    with pytest.raises(DesignError):
        _run(_designer([_bad_key_design(component)] * 2, prompts))
    assert f"unknown column '{missing}'; available: ['day', 'orders']" in prompts[1]


def test_designer_rejects_unknown_metric_column():
    metric = _design([
        {"id": "root", "component": "WidgetCard", "title": "T", "child": "m"},
        {"id": "m", "component": "Metric", "label": "L", "format": "number", "value": {"path": "/rows/0/revenue"}},
    ])
    prompts = []
    with pytest.raises(DesignError):
        _run(_designer([metric, metric], prompts))
    assert "unknown column 'revenue'" in prompts[1]


def test_designer_accepts_known_column_keys():
    prompts = []
    ok = _bad_key_design({"component": "PieChart", "nameKey": "day", "valueKey": "orders"})
    assert _run(_designer([ok], prompts)).components == ok.components
