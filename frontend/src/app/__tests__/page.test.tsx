import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import Page from "../page";
import * as api from "@/lib/api";

const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));
vi.mock("@/lib/api", () => ({
  listDashboards: vi.fn(),
  createDashboard: vi.fn(),
  renameDashboard: vi.fn(),
  deleteDashboard: vi.fn(),
}));

const now = new Date().toISOString();
const d = (id: string, title: string) => ({ id, title, created_at: now, updated_at: now });

beforeEach(() => {
  vi.mocked(api.listDashboards).mockResolvedValue([d("a", "Sales"), d("b", "Traffic")]);
});
afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe("dashboard list page", () => {
  it("lists dashboards linking to /d/{id}", async () => {
    render(<Page />);
    const link = await screen.findByRole("link", { name: "Sales" });
    expect(link.getAttribute("href")).toBe("/d/a");
    expect(screen.getByRole("link", { name: "Traffic" })).toBeTruthy();
  });

  it("shows an error banner when the backend is unreachable", async () => {
    vi.mocked(api.listDashboards).mockRejectedValue(new Error("fetch failed"));
    render(<Page />);
    expect((await screen.findByRole("alert")).textContent).toContain("fetch failed");
  });

  it("creates a dashboard and navigates to it", async () => {
    vi.mocked(api.createDashboard).mockResolvedValue(d("new", "Untitled"));
    render(<Page />);
    await screen.findByText("Sales");
    fireEvent.click(screen.getByRole("button", { name: "New dashboard" }));
    await waitFor(() => expect(push).toHaveBeenCalledWith("/d/new"));
    expect(api.createDashboard).toHaveBeenCalled();
  });

  it("requires confirmation before deleting, then removes the row", async () => {
    vi.mocked(api.deleteDashboard).mockResolvedValue();
    render(<Page />);
    await screen.findByText("Sales");
    fireEvent.click(screen.getAllByRole("button", { name: "Delete" })[0]);
    expect(api.deleteDashboard).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Yes" }));
    await waitFor(() => expect(screen.queryByText("Sales")).toBeNull());
    expect(api.deleteDashboard).toHaveBeenCalledWith("a");
    expect(screen.getByText("Traffic")).toBeTruthy();
  });

  it("cancel keeps the row and does not delete", async () => {
    render(<Page />);
    await screen.findByText("Sales");
    fireEvent.click(screen.getAllByRole("button", { name: "Delete" })[0]);
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(api.deleteDashboard).not.toHaveBeenCalled();
    expect(screen.getByText("Sales")).toBeTruthy();
  });

  it("renames on Enter", async () => {
    vi.mocked(api.renameDashboard).mockResolvedValue(d("a", "Revenue"));
    render(<Page />);
    await screen.findByText("Sales");
    fireEvent.click(screen.getAllByRole("button", { name: "Rename" })[0]);
    const input = screen.getByRole("textbox", { name: "Dashboard title" });
    fireEvent.change(input, { target: { value: "Revenue" } });
    fireEvent.keyDown(input, { key: "Enter" });
    await waitFor(() => expect(api.renameDashboard).toHaveBeenCalledWith("a", "Revenue"));
    expect(await screen.findByRole("link", { name: "Revenue" })).toBeTruthy();
  });
});
