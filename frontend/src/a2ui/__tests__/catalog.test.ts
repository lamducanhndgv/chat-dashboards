import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { dashboardDefinitions } from "../definitions";

const shared = JSON.parse(
  readFileSync(resolve(__dirname, "../../../../shared/a2ui-catalog.json"), "utf8"),
) as { components: Record<string, { props: Record<string, unknown> }> };

describe("dashboard catalog definitions", () => {
  it("names and props match shared catalog", () => {
    expect(Object.keys(dashboardDefinitions).sort()).toEqual(Object.keys(shared.components).sort());
    for (const [name, def] of Object.entries(shared.components)) {
      const zodKeys = Object.keys(
        (dashboardDefinitions as Record<string, { props: { shape: object } }>)[name].props.shape,
      ).sort();
      expect(zodKeys, name).toEqual(Object.keys(def.props).sort());
    }
  });
});
