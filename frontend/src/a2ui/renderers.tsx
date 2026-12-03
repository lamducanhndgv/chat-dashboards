import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { CatalogRenderers } from "@copilotkit/a2ui-renderer";
import type { dashboardDefinitions } from "./definitions";

type Format = "number" | "currency" | "percent";
type Row = Record<string, unknown>;

const formatters: Record<Format, Intl.NumberFormat> = {
  currency: new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" }),
  number: new Intl.NumberFormat("en-US"),
  percent: new Intl.NumberFormat("en-US", { style: "percent", maximumFractionDigits: 1 }),
};

function formatValue(value: unknown, format?: Format): string {
  if (value === null || value === undefined) return "";
  if (format && typeof value === "number") return formatters[format].format(value);
  return String(value);
}

const COLORS = ["#2563eb", "#16a34a", "#f59e0b", "#dc2626", "#7c3aed", "#0891b2", "#db2777", "#65a30d"];

const rowsOf = (data: unknown): Row[] | null => (Array.isArray(data) && data.length > 0 ? (data as Row[]) : null);

const NoData = () => <p className="py-6 text-center text-sm text-gray-500">No data</p>;

const chartBox = (children: React.ReactElement) => (
  <ResponsiveContainer width="100%" height={260}>
    {children}
  </ResponsiveContainer>
);

export const dashboardRenderers: CatalogRenderers<typeof dashboardDefinitions> = {
  WidgetCard: ({ props, children }) => (
    <section className="rounded-lg border border-gray-200 bg-white p-4 shadow-sm">
      <h3 className="text-base font-semibold">{props.title}</h3>
      {props.subtitle && <p className="text-sm text-gray-500">{props.subtitle}</p>}
      <div className="mt-3">{children(props.child)}</div>
    </section>
  ),

  Metric: ({ props }) => {
    const raw: unknown = props.value;
    const value = typeof raw === "number" ? raw : typeof raw === "string" && raw !== "" ? Number(raw) : NaN;
    return (
      <div>
        <div className="text-sm text-gray-500">{props.label}</div>
        <div className="text-3xl font-bold">{Number.isFinite(value) ? formatValue(value, props.format) : "No data"}</div>
      </div>
    );
  },

  BarChart: ({ props }) => {
    const rows = rowsOf(props.data);
    if (!rows) return <NoData />;
    return chartBox(
      <BarChart data={rows}>
        <CartesianGrid strokeDasharray="3 3" />
        <XAxis dataKey={props.xKey} />
        <YAxis />
        <Tooltip />
        <Legend />
        {props.yKeys.map((k, i) => (
          <Bar key={k} dataKey={k} fill={COLORS[i % COLORS.length]} stackId={props.stacked ? "a" : undefined} />
        ))}
      </BarChart>,
    );
  },

  LineChart: ({ props }) => {
    const rows = rowsOf(props.data);
    if (!rows) return <NoData />;
    return chartBox(
      <LineChart data={rows}>
        <CartesianGrid strokeDasharray="3 3" />
        <XAxis dataKey={props.xKey} />
        <YAxis />
        <Tooltip />
        <Legend />
        {props.yKeys.map((k, i) => (
          <Line key={k} type="monotone" dataKey={k} stroke={COLORS[i % COLORS.length]} />
        ))}
      </LineChart>,
    );
  },

  PieChart: ({ props }) => {
    const rows = rowsOf(props.data);
    if (!rows) return <NoData />;
    return chartBox(
      <PieChart>
        <Tooltip />
        <Legend />
        <Pie data={rows} dataKey={props.valueKey} nameKey={props.nameKey} outerRadius={90}>
          {rows.map((_, i) => (
            <Cell key={i} fill={COLORS[i % COLORS.length]} />
          ))}
        </Pie>
      </PieChart>,
    );
  },

  DataTable: ({ props }) => {
    const rows = rowsOf(props.data);
    if (!rows) return <NoData />;
    return (
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-gray-200">
              {props.columns.map((c) => (
                <th key={c.key} className="px-2 py-1 font-medium">
                  {c.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, i) => (
              <tr key={i} className="border-b border-gray-100">
                {props.columns.map((c) => (
                  <td key={c.key} className="px-2 py-1">
                    {formatValue(row[c.key], c.format)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  },
};
