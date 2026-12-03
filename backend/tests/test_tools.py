import asyncio
from types import SimpleNamespace

import pytest

from backend import store
from backend.settings import Settings, get_settings
from backend.tools import build_tools
from backend.widgets.designer import DesignError, WidgetDesign

COMPONENTS = [
    {"id": "root", "component": "WidgetCard", "title": "Orders", "child": "c"},
    {"id": "c", "component": "DataTable", "data": {"path": "/rows"},
     "columns": [{"key": "name", "label": "Name"}]},
]


class FakeDesigner:
    def __init__(self, components=COMPONENTS, error=None):
        self.components = components
        self.error = error
        self.calls = []

    async def design(self, request, columns, sample_rows, prior_components=None):
        self.calls.append((request, columns, sample_rows, prior_components))
        if self.error:
            raise self.error
        return WidgetDesign(title="T", description="D", components=self.components)


def ctx(thread_id):
    state = {"thread_id": thread_id} if thread_id else {}
    return SimpleNamespace(agent=SimpleNamespace(state=SimpleNamespace(get=state.get)))


@pytest.fixture
def env(tmp_path, shop_db):
    base = get_settings(require_key=False)
    settings = Settings(
        anthropic_api_key="x", claude_model="m", data_dir=tmp_path, shop_db=shop_db,
        app_db=tmp_path / "app.db", catalog_path=base.catalog_path,
    )
    store.init_db(settings.app_db)
    store.ensure_dashboard(settings.app_db, "dash")
    designer = FakeDesigner()
    tools = {t.tool_name: t for t in build_tools(settings, designer)}
    return settings, designer, tools


def run(coro):
    return asyncio.run(coro)


SQL = "SELECT name FROM customers ORDER BY id"


def test_run_sql_saves_query(env):
    settings, _, tools = env
    out = tools["run_sql"](sql=SQL, tool_context=ctx("dash"))
    assert out["columns"] == ["name"]
    assert out["row_count"] >= 1 and len(out["preview"]) <= 10
    assert store.load_query(settings.app_db, "dash", out["query_id"]).columns == ["name"]


def test_run_sql_error_returns_error_dict(env):
    _, _, tools = env
    assert "error" in tools["run_sql"](sql="DROP TABLE customers", tool_context=ctx("dash"))
    assert "error" in tools["run_sql"](sql=SQL, tool_context=ctx(None))


def test_get_schema(env):
    _, _, tools = env
    assert "customers" in tools["get_schema"](tool_context=ctx("dash"))


def _render(tools, qid, **kw):
    return run(tools["render_widget"](request="r", query_id=qid, tool_context=ctx("dash"), **kw))


def test_render_widget_create_persists_exact_rows(env):
    settings, designer, tools = env
    q = tools["run_sql"](sql=SQL, tool_context=ctx("dash"))
    out = _render(tools, q["query_id"])
    assert out["widget_id"].startswith("w_") and out["title"] == "T"
    assert "a2ui_operations" not in out
    assert out["row_count"] == len(store.load_query(settings.app_db, "dash", q["query_id"]).rows)
    assert set(out) == {"widget_id", "title", "row_count"}
    saved = store.load_query(settings.app_db, "dash", q["query_id"])
    w = store.get_widget(settings.app_db, "dash", out["widget_id"])
    assert w["operations"][0].get("createSurface")
    assert w["operations"][-1]["updateDataModel"]["value"]["rows"] == saved.rows
    assert len(designer.calls[0][2]) <= 5


def test_render_widget_update_keeps_id_no_create_op(env):
    settings, designer, tools = env
    q = tools["run_sql"](sql=SQL, tool_context=ctx("dash"))
    wid = _render(tools, q["query_id"])["widget_id"]
    out = _render(tools, q["query_id"], widget_id=wid)
    assert out["widget_id"] == wid
    assert "a2ui_operations" not in out
    w = store.get_widget(settings.app_db, "dash", wid)
    assert not any("createSurface" in op for op in w["operations"])
    assert designer.calls[1][3] == COMPONENTS
    assert len(store.list_widgets(settings.app_db, "dash")) == 1


def test_render_widget_update_unknown_id(env):
    _, _, tools = env
    q = tools["run_sql"](sql=SQL, tool_context=ctx("dash"))
    assert "error" in _render(tools, q["query_id"], widget_id="w_nope")


def test_render_widget_errors(env):
    settings, _, tools = env
    assert "error" in _render(tools, "missing")
    q = tools["run_sql"](sql=SQL, tool_context=ctx("dash"))
    bad = {t.tool_name: t for t in build_tools(settings, FakeDesigner(error=DesignError("boom")))}
    assert run(bad["render_widget"](request="r", query_id=q["query_id"], tool_context=ctx("dash"))) == {"error": "boom"}
    badtree = {t.tool_name: t for t in build_tools(settings, FakeDesigner(components=[{"id": "root", "component": "Nope"}]))}
    assert "error" in run(badtree["render_widget"](request="r", query_id=q["query_id"], tool_context=ctx("dash")))


def test_list_widgets_shape(env):
    _, _, tools = env
    q = tools["run_sql"](sql=SQL, tool_context=ctx("dash"))
    wid = _render(tools, q["query_id"])["widget_id"]
    assert tools["list_widgets"](tool_context=ctx("dash")) == [
        {"widget_id": wid, "title": "T", "description": "D", "query_id": q["query_id"], "position": 0}
    ]


def test_remove_widget_other_dashboard(env):
    settings, _, tools = env
    store.ensure_dashboard(settings.app_db, "other")
    q = tools["run_sql"](sql=SQL, tool_context=ctx("dash"))
    wid = _render(tools, q["query_id"])["widget_id"]
    assert tools["remove_widget"](widget_id=wid, tool_context=ctx("other")) == {"removed": False}
    assert store.get_widget(settings.app_db, "dash", wid) is not None
    assert tools["remove_widget"](widget_id=wid, tool_context=ctx("dash")) == {"removed": True}


def test_unexpected_designer_error_returns_error(env):
    settings, _, tools = env
    class Boom:
        async def design(self, *a, **k):
            raise RuntimeError("provider down")
    t = {x.tool_name: x for x in build_tools(settings, Boom())}
    q = t["run_sql"](sql=SQL, tool_context=ctx("dash"))
    out = run(t["render_widget"](request="r", query_id=q["query_id"], tool_context=ctx("dash")))
    assert out == {"error": "provider down"}


def test_unreadable_db_returns_error_not_raise(env, tmp_path):
    settings, designer, _ = env
    from dataclasses import replace
    bad = replace(settings, shop_db=tmp_path / "missing" / "x.db")
    t = {x.tool_name: x for x in build_tools(bad, designer)}
    assert t["get_schema"](tool_context=ctx("dash")).startswith("error:")
    assert "error" in t["run_sql"](sql=SQL, tool_context=ctx("dash"))
    broken = replace(settings, app_db=tmp_path / "missing" / "app.db")
    t = {x.tool_name: x for x in build_tools(broken, designer)}
    assert "error" in t["run_sql"](sql=SQL, tool_context=ctx("dash"))
    assert "error" in t["list_widgets"](tool_context=ctx("dash"))
    assert "error" in t["remove_widget"](widget_id="w", tool_context=ctx("dash"))


def test_cross_dashboard_isolation(env):
    settings, _, tools = env
    store.ensure_dashboard(settings.app_db, "B")
    q = tools["run_sql"](sql=SQL, tool_context=ctx("dash"))
    wid = _render(tools, q["query_id"])["widget_id"]
    before = store.get_widget(settings.app_db, "dash", wid)
    # (a) update A's widget as B
    out = run(tools["render_widget"](request="r", query_id=q["query_id"], widget_id=wid, tool_context=ctx("B")))
    assert "error" in out
    assert store.get_widget(settings.app_db, "dash", wid) == before
    # (b) A's query from B
    out = run(tools["render_widget"](request="r", query_id=q["query_id"], tool_context=ctx("B")))
    assert "error" in out
    # (c) listing
    assert tools["list_widgets"](tool_context=ctx("B")) == []


def test_sample_rows_capped_at_five(env):
    settings, designer, tools = env
    q = tools["run_sql"](sql="SELECT name FROM customers", tool_context=ctx("dash"))
    saved = store.load_query(settings.app_db, "dash", q["query_id"])
    assert len(saved.rows) > 5
    _render(tools, q["query_id"])
    assert len(designer.calls[0][2]) == min(5, len(saved.rows))
