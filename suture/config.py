"""Per-project settings, read from suture.json in the project root."""
from __future__ import annotations

import copy
import json
from pathlib import Path

DEFAULTS: dict = {
    "name": None,
    "internet_facing": False,
    "test_command": None,         # list of argv; auto-detected when null
    "install": True,              # install dependencies before running tests
    "smoke": {
        "enabled": "auto",        # auto: on when a Dockerfile exists and docker answers
        "dockerfile": "Dockerfile",
        "port": 8080,
        "path": "/health",
        "expect_status": 200,
        "timeout": 60,
    },
    "behaviour_command": None,    # argv whose stdout is compared before and after each change
    "behaviour_must_match": False,
    "constraints": {},            # package -> extra version specifier the fix must satisfy
    "policy": {
        "defer_unreachable_major": True,
        "allow_major": True,
        "scan_images": True,
    },
    "ignore": [],                 # advisory ids to skip entirely
}


def _deep(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep(out[k], v)
        else:
            out[k] = v
    return out


def load(root: Path, path: str | None = None) -> dict:
    p = Path(path) if path else Path(root) / "suture.json"
    cfg = _deep(DEFAULTS, json.loads(p.read_text(encoding="utf-8"))) if p.exists() else copy.deepcopy(DEFAULTS)
    cfg["name"] = cfg["name"] or Path(root).resolve().name
    return cfg
