import { act, cleanup, render, screen } from "@testing-library/react";
import type { ReactElement } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { DashboardChat } from "../DashboardChat";

type Renderer = (p: {
  name: string;
  parameters: Record<string, unknown>;
  status: string;
  result?: string;
}) => ReactElement | null;

const h = vi.hoisted(() => ({
  agent: { isRunning: false },
  renderers: {} as Record<string, unknown>,
}));

vi.mock("@copilotkit/react-core/v2", () => ({
  UseAgentUpdate: { OnRunStatusChanged: "OnRunStatusChanged" },
  CopilotChat: ({ agentId, threadId }: { agentId: string; threadId: string }) => (
    <div data-testid="chat">{`${agentId}|${threadId}`}</div>
  ),
  useAgent: () => ({ agent: h.agent }),
  useRenderTool: (cfg: { name: string; render: unknown }) => {
    h.renderers[cfg.name] = cfg.render;
  },
}));

const renderer = (name: string) => h.renderers[name] as Renderer;
const show = (name: string, p: Parameters<Renderer>[0]) => {
  cleanup();
  const el = renderer(name)(p);
  return el ? render(el) : null;
};

beforeEach(() => {
  h.agent.isRunning = false;
});
afterEach(() => {
  cleanup();
  h.renderers = {};
});

describe("DashboardChat", () => {
  it("passes agentId dashboard and the dashboard id as threadId", () => {
    render(<DashboardChat dashboardId="abc" onWidgetsChanged={() => {}} />);
    expect(screen.getByTestId("chat").textContent).toBe("dashboard|abc");
  });

  it("calls onWidgetsChanged when a run finishes (true -> false)", () => {
    const cb = vi.fn();
    h.agent.isRunning = true;
    const { rerender } = render(<DashboardChat dashboardId="abc" onWidgetsChanged={cb} />);
    expect(cb).not.toHaveBeenCalled();
    h.agent.isRunning = false;
    rerender(<DashboardChat dashboardId="abc" onWidgetsChanged={cb} />);
    expect(cb).toHaveBeenCalledTimes(1);
  });

  it("render_widget chip: building / added / updated / failed", () => {
    render(<DashboardChat dashboardId="abc" onWidgetsChanged={() => {}} />);
    show("render_widget", { name: "render_widget", parameters: {}, status: "inProgress" });
    expect(screen.getByText("Building widget…")).toBeTruthy();
    show("render_widget", {
      name: "render_widget",
      parameters: {},
      status: "complete",
      result: JSON.stringify({ widget_id: "w1", title: "Orders" }),
    });
    expect(screen.getByText("Added: Orders")).toBeTruthy();
    show("render_widget", {
      name: "render_widget",
      parameters: { widget_id: "w1" },
      status: "complete",
      result: JSON.stringify({ widget_id: "w1", title: "Orders" }),
    });
    expect(screen.getByText("Updated: Orders")).toBeTruthy();
    show("render_widget", {
      name: "render_widget",
      parameters: {},
      status: "complete",
      result: JSON.stringify({ error: "bad sql" }),
    });
    expect(screen.getByText("Widget failed: bad sql")).toBeTruthy();
  });

  it("remove_widget and run_sql chips", () => {
    render(<DashboardChat dashboardId="abc" onWidgetsChanged={() => {}} />);
    show("remove_widget", {
      name: "remove_widget",
      parameters: {},
      status: "complete",
      result: JSON.stringify({ removed: true }),
    });
    expect(screen.getByText("Removed widget")).toBeTruthy();
    show("run_sql", { name: "run_sql", parameters: {}, status: "inProgress" });
    expect(screen.getByText("Querying data…")).toBeTruthy();
  });

  it("hides get_schema and list_widgets", () => {
    render(<DashboardChat dashboardId="abc" onWidgetsChanged={() => {}} />);
    for (const n of ["get_schema", "list_widgets"]) {
      expect(renderer(n)({ name: n, parameters: {}, status: "complete", result: "x" })).toBeNull();
    }
  });

  it("refetches once when a render_widget call completes mid-run", () => {
    const cb = vi.fn();
    render(<DashboardChat dashboardId="abc" onWidgetsChanged={cb} />);
    const r = renderer("render_widget");
    const done = { name: "render_widget", parameters: {}, status: "complete", result: "{}", toolCallId: "t1" };
    act(() => {
      render(r(done as never)!);
      render(r(done as never)!);
    });
    expect(cb).toHaveBeenCalledTimes(1);
  });
});
