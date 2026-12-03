import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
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
});
