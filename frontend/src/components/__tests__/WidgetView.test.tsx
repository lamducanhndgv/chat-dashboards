import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Widget } from "@/lib/api";
import { WidgetView } from "../WidgetView";

vi.mock("recharts", async (orig) => {
  const mod = await orig<typeof import("recharts")>();
  return {
    ...mod,
    ResponsiveContainer: ({ children }: { children: React.ReactElement }) => (
      <div style={{ width: 400, height: 260 }}>{children}</div>
    ),
  };
});

const tableWidget = (rows: unknown[]): Widget => ({
  id: "w1",
  title: "Spend",
  description: "",
  position: 0,
  operations: [
    { version: "v0.9", createSurface: { surfaceId: "w1", catalogId: "dashboard-catalog" } },
    {
      version: "v0.9",
      updateComponents: {
        surfaceId: "w1",
        components: [
          { id: "root", component: "WidgetCard", title: "Spend", child: "tbl" },
          {
            id: "tbl",
            component: "DataTable",
            data: { path: "/rows" },
            columns: [
              { key: "name", label: "Name" },
              { key: "spent", label: "Spent", format: "currency" },
            ],
          },
        ],
      },
    },
    {
      version: "v0.9",
      updateDataModel: { surfaceId: "w1", path: "/", value: { rows, columns: ["name", "spent"], truncated: false } },
    },
  ],
});

describe("WidgetView", () => {
  it("renders exact table rows", async () => {
    render(<WidgetView widget={tableWidget([{ name: "Ann", spent: 120.5 }, { name: "Bo", spent: 99 }])} />);
    expect(await screen.findByText("Ann")).toBeInTheDocument();
    expect(screen.getByText("Bo")).toBeInTheDocument();
    expect(screen.getByText("$120.50")).toBeInTheDocument();
    expect(screen.getByText("$99.00")).toBeInTheDocument();
  });

  it("renders No data for empty rows", async () => {
    render(<WidgetView widget={tableWidget([])} />);
    expect(await screen.findByText("No data")).toBeInTheDocument();
  });

  it("updates in place when operations change, without warnings", async () => {
    const warn = vi.spyOn(console, "warn").mockImplementation(() => {});
    const { rerender } = render(<WidgetView widget={tableWidget([{ name: "Ann", spent: 1 }])} />);
    expect(await screen.findByText("Ann")).toBeInTheDocument();
    rerender(<WidgetView widget={tableWidget([{ name: "Cy", spent: 2 }])} />);
    expect(await screen.findByText("Cy")).toBeInTheDocument();
    expect(screen.queryByText("Ann")).not.toBeInTheDocument();
    const msgs = warn.mock.calls.map((c) => c.join(" "));
    expect(msgs.some((m) => m.includes("already exists"))).toBe(false);
  });

  it("renders when stored operations lack createSurface", async () => {
    const w = tableWidget([{ name: "Ann", spent: 120.5 }]);
    w.operations = w.operations.slice(1);
    render(<WidgetView widget={w} />);
    expect(await screen.findByText("Ann")).toBeInTheDocument();
    expect(screen.getByText("$120.50")).toBeInTheDocument();
  });

  it("BarChart and Metric render No data for empty data", async () => {
    const w = tableWidget([]);
    w.operations = [
      w.operations[0],
      {
        version: "v0.9",
        updateComponents: {
          surfaceId: "w1",
          components: [
            { id: "root", component: "Column", children: ["bar", "m"] },
            { id: "bar", component: "BarChart", data: { path: "/rows" }, xKey: "a", yKeys: ["b"] },
            { id: "m", component: "Metric", label: "L", value: { path: "/rows/0/b" }, format: "number" },
          ],
        },
      },
      w.operations[2],
    ];
    render(<WidgetView widget={w} />);
    expect(await screen.findAllByText("No data")).toHaveLength(2);
  });
});

afterEach(() => vi.restoreAllMocks());
