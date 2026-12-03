import { afterEach, describe, expect, it, vi } from "vitest";
import { createDashboard, deleteDashboard, listWidgets } from "../api";

const base = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

function mockFetch(status: number, body?: unknown) {
  const fn = vi.fn().mockResolvedValue({
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  });
  vi.stubGlobal("fetch", fn);
  return fn;
}

afterEach(() => vi.unstubAllGlobals());

describe("api", () => {
  it("listWidgets fetches the dashboard widgets and returns parsed JSON", async () => {
    const widgets = [{ id: "w1", title: "t", description: "", position: 0, operations: [] }];
    const fetchMock = mockFetch(200, widgets);
    await expect(listWidgets("abc")).resolves.toEqual(widgets);
    expect(fetchMock).toHaveBeenCalledWith(`${base}/api/dashboards/abc/widgets`, undefined);
  });

  it("createDashboard POSTs", async () => {
    const fetchMock = mockFetch(201, { id: "d1", title: "New" });
    await createDashboard("New");
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe(`${base}/api/dashboards`);
    expect(init.method).toBe("POST");
    expect(JSON.parse(init.body)).toEqual({ title: "New" });
  });

  it("throws an error carrying the status on non-2xx", async () => {
    mockFetch(404);
    await expect(listWidgets("x")).rejects.toMatchObject({ status: 404 });
  });

  it("deleteDashboard resolves void on 204", async () => {
    mockFetch(204);
    await expect(deleteDashboard("d1")).resolves.toBeUndefined();
  });
});
