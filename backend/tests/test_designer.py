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
