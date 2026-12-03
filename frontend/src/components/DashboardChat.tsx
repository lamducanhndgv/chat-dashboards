"use client";

import { CopilotChat, UseAgentUpdate, useAgent, useRenderTool } from "@copilotkit/react-core/v2";
import { useEffect, useRef } from "react";
import { z } from "zod";

type ToolProps = {
  toolCallId?: string;
  parameters: Record<string, unknown>;
  status: string;
  result?: string;
};

function parseResult(result?: string): Record<string, unknown> {
  try {
    const v = JSON.parse(result ?? "");
    return v && typeof v === "object" ? (v as Record<string, unknown>) : {};
  } catch {
    return {};
  }
}

function Chip({ text, onComplete }: { text: string; onComplete?: () => void }) {
  useEffect(() => {
    onComplete?.();
  }, [onComplete]);
  return (
    <div className="my-1 inline-block rounded-full bg-zinc-100 px-3 py-1 text-xs text-zinc-700 dark:bg-zinc-800 dark:text-zinc-300">
      {text}
    </div>
  );
}

export function DashboardChat({
  dashboardId,
  onWidgetsChanged,
}: {
  dashboardId: string;
  onWidgetsChanged: () => void;
}) {
  const { agent } = useAgent({ agentId: "dashboard", updates: [UseAgentUpdate.OnRunStatusChanged] });
  const isRunning = agent.isRunning;

  const changed = useRef(onWidgetsChanged);
  useEffect(() => {
    changed.current = onWidgetsChanged;
  });

  const wasRunning = useRef(isRunning);
  useEffect(() => {
    if (wasRunning.current && !isRunning) changed.current();
    wasRunning.current = isRunning;
  }, [isRunning]);

  // Refetch as soon as a widget tool call completes, once per tool call.
  const seen = useRef(new Set<string>());
  const notifyOnce = (id: string | undefined) => () => {
    if (id) {
      if (seen.current.has(id)) return;
      seen.current.add(id);
    }
    changed.current();
  };

  const schema = z.any();

  useRenderTool(
    {
      name: "render_widget",
      parameters: schema,
      agentId: "dashboard",
      render: (p: ToolProps) => {
        if (p.status !== "complete") return <Chip text="Building widget…" />;
        const r = parseResult(p.result);
        const text =
          typeof r.error === "string"
            ? `Widget failed: ${r.error}`
            : `${p.parameters?.widget_id ? "Updated" : "Added"}: ${String(r.title ?? "")}`;
        return <Chip text={text} onComplete={notifyOnce(p.toolCallId)} />;
      },
    },
    [],
  );

  useRenderTool(
    {
      name: "remove_widget",
      parameters: schema,
      agentId: "dashboard",
      render: (p: ToolProps) => {
        if (p.status !== "complete") return <Chip text="Removing widget…" />;
        const r = parseResult(p.result);
        const text = typeof r.error === "string" ? `Remove failed: ${r.error}` : "Removed widget";
        return <Chip text={text} onComplete={notifyOnce(p.toolCallId)} />;
      },
    },
    [],
  );

  useRenderTool(
    {
      name: "run_sql",
      parameters: schema,
      agentId: "dashboard",
      render: (p: ToolProps) => <Chip text={p.status === "complete" ? "Queried data" : "Querying data…"} />,
    },
    [],
  );

  for (const name of ["get_schema", "list_widgets"]) {
    // eslint-disable-next-line react-hooks/rules-of-hooks -- fixed-length constant list
    useRenderTool({ name, parameters: schema, agentId: "dashboard", render: () => null }, []);
  }

  return <CopilotChat agentId="dashboard" threadId={dashboardId} className="h-full" />;
}
