"use client";

import { CopilotKit } from "@copilotkit/react-core/v2";
import { Suspense } from "react";
import "@copilotkit/react-core/v2/styles.css";

export function Providers({ children }: { children: React.ReactNode }) {
  return (
    <Suspense>
      <CopilotKit runtimeUrl="/api/copilotkit">{children}</CopilotKit>
    </Suspense>
  );
}
