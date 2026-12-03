"""Load the shared A2UI catalog and describe it for the designer prompt."""

import json
from pathlib import Path


def load_catalog(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def catalog_prompt(catalog: dict) -> str:
    lines = [f"Catalog id: {catalog['catalogId']}", "Custom components:"]
    for name, spec in catalog["components"].items():
        lines.append(f"- {name}: {spec['description']}")
        for prop, p in spec["props"].items():
            tags = [p["type"]]
            if p.get("bound"):
                tags.append('bound: must be exactly {"path": "/rows..."}')
            if p.get("optional"):
                tags.append("optional")
            if "enum" in p:
                tags.append("one of " + "|".join(p["enum"]))
            lines.append(f"    {prop} ({', '.join(tags)}): {p['description']}")
    lines.append("Basic components also allowed: Column, Row (children), Text (text).")
    return "\n".join(lines)
