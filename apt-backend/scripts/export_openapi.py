"""Writes the running app's OpenAPI (envelope included) to docs/api/openapi.generated.json.

    .venv/Scripts/python.exe scripts/export_openapi.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import main  # noqa: E402

app = main.create_app() if hasattr(main, "create_app") else main.app
out = ROOT / "docs" / "api" / "openapi.generated.json"
out.write_text(json.dumps(app.openapi(), indent=1, ensure_ascii=False), encoding="utf-8")
print(f"wrote {out.relative_to(ROOT)}: {len(app.openapi()['paths'])} paths, {len(app.openapi()['components']['schemas'])} schemas")
