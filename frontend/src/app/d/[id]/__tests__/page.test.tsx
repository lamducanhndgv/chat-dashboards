import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import Page from "../page";
import * as api from "@/lib/api";

const h = vi.hoisted(() => ({ agent: { isRunning: false } }));

vi.mock("next/navigation", () => ({ useParams: () => ({ id: "dash1" }) }));
vi.mock("@/lib/api", async () => {
  class ApiError extends Error {
    constructor(public status: number, m: string) {
      super(m);
    }
  }
  return { ApiError, getDashboard: vi.fn(), renameDashboard: vi.fn(), listWidgets: vi.fn() };
});
vi.mock("@copilotkit/react-core/v2", () => ({
  UseAgentUpdate: { OnRunStatusChanged: "OnRunStatusChanged" },
  CopilotChat: ({ agentId, threadId }: { agentId: string; threadId: string }) => (
    <div data-testid="chat">{`${agentId}|${threadId}`}</div>
  ),
  useAgent: () => ({ agent: h.agent }),
  useRenderTool: () => {},
}));
vi.mock("@/components/WidgetGrid", () => ({
  WidgetGrid: ({ widgets }: { widgets: { title: string }[] }) => (
    <ul>{widgets.map((w) => <li key={w.title}>{w.title}</li>)}</ul>
  ),
}));

const dash = { id: "dash1", title: "Sales", created_at: "", updated_at: "" };
const widget = (title: string) => ({ id: title, title, description: "", position: 0, operations: [] });

beforeEach(() => {
  h.agent.isRunning = false;
  vi.mocked(api.getDashboard).mockResolvedValue(dash);
  vi.mocked(api.listWidgets).mockResolvedValue([widget("Orders per day")]);
});
afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe("dashboard page", () => {
  it("renders title and widgets from listWidgets", async () => {
    render(<Page />);
    expect(await screen.findByText("Orders per day")).toBeTruthy();
    expect(api.listWidgets).toHaveBeenCalledWith("dash1");
    expect(screen.getByText("Sales")).toBeTruthy();
    expect(screen.getByRole("link", { name: "← Dashboards" }).getAttribute("href")).toBe("/");
  });

  it("wires chat to agent dashboard and the route id as thread", async () => {
    render(<Page />);
    expect((await screen.findByTestId("chat")).textContent).toBe("dashboard|dash1");
  });

  it("refetches widgets when a run finishes", async () => {
    h.agent.isRunning = true;
    const { rerender } = render(<Page />);
    await screen.findByText("Orders per day");
    expect(api.listWidgets).toHaveBeenCalledTimes(1);
    vi.mocked(api.listWidgets).mockResolvedValue([widget("Orders per day"), widget("Revenue")]);
    h.agent.isRunning = false;
    rerender(<Page />);
    expect(await screen.findByText("Revenue")).toBeTruthy();
    expect(api.listWidgets).toHaveBeenCalledTimes(2);
  });

  it("shows not found on 404", async () => {
    vi.mocked(api.getDashboard).mockRejectedValue(new api.ApiError(404, "nope"));
    render(<Page />);
    expect(await screen.findByText("Dashboard not found")).toBeTruthy();
    await waitFor(() =>
      expect(screen.getByRole("link", { name: /Dashboards/ }).getAttribute("href")).toBe("/"),
    );
  });
});
