from datetime import date

from ag_ui.core import RunAgentInput

from backend import store
from backend.agent import SYSTEM_PROMPT, make_state_context_builder, make_thread_agent_kwargs
from backend.settings import Settings


def _input(thread_id="t1"):
    return RunAgentInput(
        thread_id=thread_id, run_id="r", messages=[], tools=[], context=[],
        state={}, forwarded_props={},
    )


def _settings(tmp_path):
    store.init_db(tmp_path / "app.db")
    return Settings("test", "m", tmp_path, tmp_path / "shop.db", tmp_path / "app.db", tmp_path / "c.json")


def test_thread_kwargs_sets_thread_id(tmp_path):
    s = _settings(tmp_path)
    assert store.get_dashboard(s.app_db, "t1") is None
    assert make_thread_agent_kwargs(s)(_input("t1")) == {"state": {"thread_id": "t1"}}
    assert store.get_dashboard(s.app_db, "t1") is not None


def test_state_context_builder_prefixes_date():
    out = make_state_context_builder(lambda: date(2026, 12, 3))(_input(), "hello")
    assert out == "Today is 2026-12-03 (weeks start Monday).\n\nhello"


def test_system_prompt_rules():
    for needle in ("get_schema", "run_sql", "render_widget", "list_widgets", "remove_widget", "position"):
        assert needle in SYSTEM_PROMPT
