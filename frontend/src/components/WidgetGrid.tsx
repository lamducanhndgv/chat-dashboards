import type { Widget } from "@/lib/api";
import { WidgetView } from "./WidgetView";

export function WidgetGrid({ widgets }: { widgets: Widget[] }) {
  if (widgets.length === 0) {
    return (
      <p className="py-12 text-center text-gray-500">
        Ask the assistant for a chart or table — e.g. “Column chart of orders per day this week”.
      </p>
    );
  }
  const sorted = [...widgets].sort((a, b) => a.position - b.position);
  return (
    <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
      {sorted.map((w) => (
        <WidgetView key={w.id} widget={w} />
      ))}
    </div>
  );
}
