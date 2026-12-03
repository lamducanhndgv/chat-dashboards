"""Claude sub-agent that designs an A2UI component tree bound to ``/rows``.

The designer never sees the full result: only the column names and at most
``MAX_SAMPLE_ROWS`` rows (to pick keys). It must bind to data paths, never
write data itself; ``validate_components`` enforces that.
"""

import json
from collections.abc import Awaitable, Callable
from typing import Any, Protocol

from pydantic import BaseModel
from strands import Agent
from strands.models.anthropic import AnthropicModel
from strands.types.exceptions import StructuredOutputException

from backend.widgets.catalog import catalog_prompt
from backend.widgets.operations import BindingError, validate_components

MAX_SAMPLE_ROWS = 5


def check_column_bindings(components: list[dict], columns: list[str]) -> None:
    """Raise BindingError if a data-key prop references a column not in ``columns``."""

    def need(key: Any) -> None:
        if key not in columns:
            raise BindingError(f"unknown column {key!r}; available: {columns}")

    for comp in components:
        name = comp.get("component")
        if name in ("BarChart", "LineChart"):
            need(comp.get("xKey"))
            for key in comp.get("yKeys", []):
                need(key)
        elif name == "PieChart":
            need(comp.get("nameKey"))
            need(comp.get("valueKey"))
        elif name == "DataTable":
            for col in comp.get("columns", []):
                need(col.get("key") if isinstance(col, dict) else None)
        elif name == "Metric":
            path = (comp.get("value") or {}).get("path", "")
            prefix = "/rows/0/"
            if path.startswith(prefix):
                need(path[len(prefix):])


class WidgetDesign(BaseModel):
    title: str
    description: str
    components: list[dict[str, Any]]


class DesignError(Exception):
    """Raised when the designer cannot produce a valid component tree."""


class Designer(Protocol):
    async def design(
        self,
        request: str,
        columns: list[str],
        sample_rows: list[dict],
        prior_components: list[dict] | None,
    ) -> WidgetDesign: ...


_SYSTEM_PROMPT = """You design dashboard widgets as A2UI v0.9 component trees.

Output the component tree only (plus a short title and description). You never
see or write the data itself.

Data rules:
- The query result lives in the data model at /rows: an array of objects whose
  keys are the result columns.
- Bind every `data` prop with exactly {{"path": "/rows"}}.
- Bind a Metric `value` with exactly {{"path": "/rows/0/<column>"}}.
- NEVER write numbers, rows, or literal data into the tree. Only bind paths.
- Pick column keys (xKey, yKeys, nameKey, DataTable column keys, ...) only from
  the provided columns.

Tree rules:
- Flat format: a list of components, each {{"id": "...", "component": "...", ...props}}.
- The root component must have id "root". Ids must be unique strings.
- Reference children by id (e.g. WidgetCard `child`, Column/Row `children` as a
  list of id strings, or {{"componentId": "...", "path": "/rows"}} for a template).
- Only the props listed below are allowed; unknown props are rejected.
- Basic components: Column and Row accept children, align, justify, weight;
  Text accepts text, variant, weight (all plain strings/scalars).
- DataTable `columns` is a list of {{"key", "label", optional "format"}} where
  format is one of number|currency|percent.

{catalog}
"""


def _build_prompt(
    request: str,
    columns: list[str],
    sample_rows: list[dict],
    prior_components: list[dict] | None,
) -> str:
    sample = json.dumps(sample_rows[:MAX_SAMPLE_ROWS], default=str)
    parts = [
        f"Request: {request}",
        f"Columns: {json.dumps(columns)}",
        f"Sample rows (at most {MAX_SAMPLE_ROWS}, for choosing keys only): {sample}",
    ]
    if prior_components:
        parts.append(
            "Current component tree to modify:\n" + json.dumps(prior_components, default=str)
        )
    return "\n".join(parts)


class ClaudeDesigner:
    def __init__(
        self,
        model: AnthropicModel,
        catalog: dict,
        invoke: Callable[[str], Awaitable[WidgetDesign]] | None = None,
    ) -> None:
        self._model = model
        self._catalog = catalog
        self._system_prompt = _SYSTEM_PROMPT.format(catalog=catalog_prompt(catalog))
        self._invoke = invoke or self._invoke_agent

    async def _invoke_agent(self, prompt: str) -> WidgetDesign:
        agent = Agent(
            model=self._model,
            system_prompt=self._system_prompt,
            callback_handler=None,
            tools=[],
        )
        result = await agent.invoke_async(prompt, structured_output_model=WidgetDesign)
        return result.structured_output

    async def design(
        self,
        request: str,
        columns: list[str],
        sample_rows: list[dict],
        prior_components: list[dict] | None = None,
    ) -> WidgetDesign:
        prompt = _build_prompt(request, columns, sample_rows, prior_components)
        error: Exception | None = None
        for _ in range(2):
            attempt = prompt
            if error is not None:
                attempt += (
                    f"\n\nYour previous answer was rejected: {error}\n"
                    "Fix the problem and return a corrected component tree."
                )
            try:
                design = await self._invoke(attempt)
                validate_components(design.components, self._catalog)
                check_column_bindings(design.components, columns)
                return design
            except (BindingError, StructuredOutputException) as exc:
                error = exc
        raise DesignError(f"could not design a valid widget: {error}") from error
