"""Strands tools the dashboard agent uses: schema, SQL, and widget management.

The dashboard id is the AG-UI thread id, kept in ``agent.state["thread_id"]``.
Tools never raise; failures come back as ``{"error": ...}``.
"""

import functools
import inspect
import logging
import uuid

from strands import ToolContext, tool

from backend import store
from backend.settings import Settings
from backend.sql_tool import SqlError, execute_readonly, get_schema_text
from backend.widgets.catalog import load_catalog
from backend.widgets.designer import DesignError, Designer
from backend.widgets.operations import BindingError, build_operations, validate_components

logger = logging.getLogger("backend.tools")

PREVIEW_ROWS = 10
SAMPLE_ROWS = 5
_NO_DASHBOARD = "No dashboard is associated with this conversation (missing thread_id)"


def _dashboard_id(tool_context: ToolContext) -> str | None:
    return tool_context.agent.state.get("thread_id") or None


def _safe(error_value=lambda msg: {"error": msg}):
    """Wrap a tool function so any exception becomes an error value (and is logged)."""

    def decorate(fn):
        def handle(e: Exception):
            logger.exception("tool %s failed", fn.__name__)
            return error_value(str(e) or type(e).__name__)

        if inspect.iscoroutinefunction(fn):
            @functools.wraps(fn)
            async def awrapper(*a, **k):
                try:
                    return await fn(*a, **k)
                except Exception as e:
                    return handle(e)
            return awrapper

        @functools.wraps(fn)
        def wrapper(*a, **k):
            try:
                return fn(*a, **k)
            except Exception as e:
                return handle(e)
        return wrapper

    return decorate


def build_tools(settings: Settings, designer: Designer) -> list:
    catalog = load_catalog(settings.catalog_path)
    catalog_id = catalog["catalogId"]
    app_db = settings.app_db

    @tool(context=True)
    @_safe(lambda msg: f"error: {msg}")
    def get_schema(tool_context: ToolContext) -> str:
        """Return the shop database schema (CREATE TABLE statements with row counts)."""
        try:
            return get_schema_text(settings.shop_db)
        except SqlError as e:
            return f"error: {e}"

    @tool(context=True)
    @_safe()
    def run_sql(sql: str, tool_context: ToolContext) -> dict:
        """Run one read-only SELECT/WITH query on the shop database.

        Saves the full result and returns its query_id, columns, row_count,
        truncated flag and the first 10 rows as a preview.

        Args:
            sql: A single SELECT or WITH statement.
        """
        dashboard_id = _dashboard_id(tool_context)
        if not dashboard_id:
            return {"error": _NO_DASHBOARD}
        try:
            result = execute_readonly(settings.shop_db, sql)
        except SqlError as e:
            return {"error": str(e)}
        store.ensure_dashboard(app_db, dashboard_id)
        query_id = store.save_query(app_db, dashboard_id, sql, result)
        saved = store.load_query(app_db, dashboard_id, query_id)
        return {
            "query_id": query_id,
            "columns": result.columns,
            "row_count": len(result.rows),
            "truncated": result.truncated,
            "preview": saved.rows[:PREVIEW_ROWS],  # type: ignore[union-attr]
        }

    @tool(context=True)
    @_safe()
    async def render_widget(
        request: str, query_id: str, tool_context: ToolContext, widget_id: str | None = None
    ) -> dict:
        """Create or update a dashboard widget that visualizes a saved query result.

        Omit widget_id to create a new widget; pass an existing widget_id to
        redesign that widget (it keeps its place on the dashboard).

        Args:
            request: What the widget should show and how (chart type, title, ...).
            query_id: The query_id returned by run_sql.
            widget_id: Existing widget to update; omit to create a new one.
        """
        dashboard_id = _dashboard_id(tool_context)
        if not dashboard_id:
            return {"error": _NO_DASHBOARD}
        result = store.load_query(app_db, dashboard_id, query_id)
        if result is None:
            return {"error": f"Unknown query_id {query_id!r} for this dashboard; call run_sql first"}
        prior = None
        if widget_id is not None:
            existing = store.get_widget(app_db, dashboard_id, widget_id)
            if existing is None:
                return {"error": f"Unknown widget_id {widget_id!r} on this dashboard"}
            prior = existing["components"]
        try:
            design = await designer.design(
                request, result.columns, result.rows[:SAMPLE_ROWS], prior
            )
            validate_components(design.components, catalog)
            is_update = widget_id is not None
            surface_id = widget_id or f"w_{uuid.uuid4().hex[:8]}"
            ops = build_operations(surface_id, design.components, result, catalog_id, is_update)
        except (DesignError, BindingError) as e:
            return {"error": str(e)}
        store.upsert_widget(
            app_db, dashboard_id, surface_id, design.title, design.description,
            query_id, design.components, ops,
        )
        return {"widget_id": surface_id, "title": design.title, "row_count": len(result.rows)}

    @tool(context=True)
    @_safe()
    def list_widgets(tool_context: ToolContext) -> list[dict] | dict:
        """List the widgets on this dashboard (id, title, description, query_id, position)."""
        dashboard_id = _dashboard_id(tool_context)
        if not dashboard_id:
            return {"error": _NO_DASHBOARD}
        return [
            {
                "widget_id": w["id"],
                "title": w["title"],
                "description": w["description"],
                "query_id": w["query_id"],
                "position": w["position"],
            }
            for w in store.list_widgets(app_db, dashboard_id)
        ]

    @tool(context=True)
    @_safe()
    def remove_widget(widget_id: str, tool_context: ToolContext) -> dict:
        """Remove a widget from this dashboard.

        Args:
            widget_id: The widget to remove.
        """
        dashboard_id = _dashboard_id(tool_context)
        if not dashboard_id:
            return {"error": _NO_DASHBOARD}
        return {"removed": store.delete_widget(app_db, dashboard_id, widget_id)}

    return [get_schema, run_sql, render_widget, list_widgets, remove_widget]
