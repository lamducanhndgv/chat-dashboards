// The renderer package uses zod v3 and inspects `_def.typeName` to find data
// bindings, so definitions must use the same zod major (pinned ^3 in package.json).
import { z } from "zod";
import type { CatalogDefinitions } from "@copilotkit/a2ui-renderer";

const path = z.object({ path: z.string() });
const boundRows = z.union([z.array(z.record(z.string(), z.unknown())), path]);
const boundNumber = z.union([z.number(), path]);

// Mirrors shared/a2ui-catalog.json.
export const dashboardDefinitions = {
  WidgetCard: {
    description: "Card wrapper with a title; holds one child component.",
    props: z.object({
      title: z.string(),
      subtitle: z.string().optional(),
      child: z.string(),
    }),
  },
  Metric: {
    description: "Single headline number.",
    props: z.object({
      label: z.string(),
      value: boundNumber,
      format: z.enum(["number", "currency", "percent"]),
    }),
  },
  BarChart: {
    description: "Bar chart over query rows.",
    props: z.object({
      data: boundRows,
      xKey: z.string(),
      yKeys: z.array(z.string()),
      stacked: z.boolean().optional(),
    }),
  },
  LineChart: {
    description: "Line chart over query rows.",
    props: z.object({
      data: boundRows,
      xKey: z.string(),
      yKeys: z.array(z.string()),
    }),
  },
  PieChart: {
    description: "Pie chart over query rows.",
    props: z.object({
      data: boundRows,
      nameKey: z.string(),
      valueKey: z.string(),
    }),
  },
  DataTable: {
    description: "Table over query rows.",
    props: z.object({
      data: boundRows,
      columns: z.array(
        z.object({
          key: z.string(),
          label: z.string(),
          format: z.enum(["number", "currency", "percent"]).optional(),
        }),
      ),
    }),
  },
} satisfies CatalogDefinitions;
