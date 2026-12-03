from collections.abc import Callable
from datetime import date

from ag_ui.core import RunAgentInput
from ag_ui_strands import StrandsAgent, StrandsAgentConfig
from strands import Agent
from strands.models.anthropic import AnthropicModel

from backend import store
from backend.settings import Settings
from backend.tools import build_tools
from backend.widgets.catalog import load_catalog
from backend.widgets.designer import ClaudeDesigner

SYSTEM_PROMPT = """\
You build dashboard widgets over the shop database for a self-service dashboard.

Rules:
- Call `get_schema` once per conversation, before writing any SQL.
- Write SQLite SQL (use SQLite date functions such as date(), strftime()). Weeks start on Monday.
- Always call `run_sql` first, then `render_widget(query_id=...)` with the returned query_id.
  Never state numbers that were not returned by `run_sql`.
- To change an existing widget, call `list_widgets` first and pass its `widget_id` to
  `render_widget`. "First chart", "second chart" etc. refer to widgets in `position` order.
- For a pure restyle of an existing widget (chart type, colors, labels), call `list_widgets` and
  reuse that widget's `query_id` without re-running SQL; only run new SQL when the data must change.
- To remove a widget, call `list_widgets` first to resolve which widget the user means, then
  call `remove_widget`.
- After rendering, reply in 1-2 sentences.
"""


def make_thread_agent_kwargs(settings: Settings) -> Callable[[RunAgentInput], dict]:
    def thread_agent_kwargs(input: RunAgentInput) -> dict:
        store.ensure_dashboard(settings.app_db, input.thread_id)
        return {"state": {"thread_id": input.thread_id}}

    return thread_agent_kwargs


def make_state_context_builder(
    today: Callable[[], date] = date.today,
) -> Callable[[RunAgentInput, str], str]:
    def build(input: RunAgentInput, user_message: str) -> str:
        return f"Today is {today().isoformat()} (weeks start Monday).\n\n{user_message}"

    return build


def _model(settings: Settings) -> AnthropicModel:
    return AnthropicModel(
        client_args={"api_key": settings.anthropic_api_key},
        model_id=settings.claude_model,
        max_tokens=8192,
    )


def build_agui_agent(settings: Settings) -> StrandsAgent:
    designer = ClaudeDesigner(_model(settings), load_catalog(settings.catalog_path))
    agent = Agent(
        model=_model(settings),
        system_prompt=SYSTEM_PROMPT,
        tools=build_tools(settings, designer),
        callback_handler=None,
    )
    return StrandsAgent(
        agent=agent,
        name="dashboard_agent",
        description="Builds dashboard widgets over the shop database",
        config=StrandsAgentConfig(
            thread_agent_kwargs=make_thread_agent_kwargs(settings),
            state_context_builder=make_state_context_builder(),
        ),
    )
