"use client";

import { useEffect, useRef } from "react";
import { A2UIProvider, A2UIRenderer, injectStyles, useA2UIActions } from "@copilotkit/a2ui-renderer";
import { dashboardCatalog } from "@/a2ui/catalog";
import type { Widget } from "@/lib/api";

let stylesInjected = false;
function ensureStyles() {
  if (stylesInjected) return;
  injectStyles();
  stylesInjected = true;
}

// Stored update operations omit createSurface; make sure the surface is created.
function withCreateSurface(surfaceId: string, operations: unknown[]): unknown[] {
  const has = operations.some(
    (op) => typeof op === "object" && op !== null && "createSurface" in op,
  );
  if (has) return operations;
  return [
    { version: "v0.9", createSurface: { surfaceId, catalogId: "dashboard-catalog" } },
    ...operations,
  ];
}

function OperationsFeeder({ operations }: { operations: unknown[] }) {
  const { processMessages } = useA2UIActions();
  const processed = useRef(false);
  useEffect(() => {
    // Each provider instance processes its operations exactly once (strict-mode safe).
    if (processed.current) return;
    processed.current = true;
    processMessages(operations as Parameters<typeof processMessages>[0]);
  }, [operations, processMessages]);
  return null;
}

export function WidgetView({ widget }: { widget: Widget }) {
  useEffect(ensureStyles, []);
  const operations = withCreateSurface(widget.id, widget.operations);
  // A fresh provider per operations payload avoids "Surface already exists".
  return (
    <A2UIProvider key={JSON.stringify(operations)} catalog={dashboardCatalog}>
      <OperationsFeeder operations={operations} />
      <A2UIRenderer surfaceId={widget.id} />
    </A2UIProvider>
  );
}
