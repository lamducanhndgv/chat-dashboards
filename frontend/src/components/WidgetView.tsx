"use client";

import { useEffect } from "react";
import { A2UIProvider, A2UIRenderer, injectStyles, useA2UIActions } from "@copilotkit/a2ui-renderer";
import { dashboardCatalog } from "@/a2ui/catalog";
import type { Widget } from "@/lib/api";

let stylesInjected = false;
function ensureStyles() {
  if (stylesInjected || typeof document === "undefined") return;
  injectStyles();
  stylesInjected = true;
}

function OperationsFeeder({ operations }: { operations: unknown[] }) {
  const { processMessages } = useA2UIActions();
  const key = JSON.stringify(operations);
  useEffect(() => {
    processMessages(JSON.parse(key));
  }, [key, processMessages]);
  return null;
}

export function WidgetView({ widget }: { widget: Widget }) {
  ensureStyles();
  return (
    <A2UIProvider catalog={dashboardCatalog}>
      <OperationsFeeder operations={widget.operations} />
      <A2UIRenderer surfaceId={widget.id} />
    </A2UIProvider>
  );
}
