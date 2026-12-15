"""Writes the running app's OpenAPI (envelope included) to docs/api/openapi.generated.json and docs/api/openapi.yaml.

    .venv/Scripts/python.exe scripts/export_openapi.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import main  # noqa: E402

app = main.create_app() if hasattr(main, "create_app") else main.app
spec = app.openapi()

json_out = ROOT / "docs" / "api" / "openapi.generated.json"
json_out.write_text(json.dumps(spec, indent=1, ensure_ascii=False), encoding="utf-8")

yaml_out = ROOT / "docs" / "api" / "openapi.yaml"
yaml_out.write_text(yaml.safe_dump(spec, sort_keys=False, allow_unicode=True), encoding="utf-8")

ops = sum(1 for p in spec["paths"].values() for m in p if m in ("get", "post", "put", "patch", "delete"))
print(f"wrote {json_out.relative_to(ROOT)} and {yaml_out.relative_to(ROOT)}: {len(spec['paths'])} paths, {ops} operations, {len(spec['components']['schemas'])} schemas")
