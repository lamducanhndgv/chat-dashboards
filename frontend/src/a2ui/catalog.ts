import { createCatalog } from "@copilotkit/a2ui-renderer";
import { dashboardDefinitions } from "./definitions";
import { dashboardRenderers } from "./renderers";

export const dashboardCatalog = createCatalog(dashboardDefinitions, dashboardRenderers, {
  catalogId: "dashboard-catalog",
  includeBasicCatalog: true,
});
