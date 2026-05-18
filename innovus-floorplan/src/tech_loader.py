from __future__ import annotations

from pathlib import Path

import yaml

from src.models import TechNode


TECH_DIR = Path(__file__).resolve().parent.parent / "tech"


def load_tech_config(tech_node: TechNode) -> dict:
    path = TECH_DIR / f"{tech_node}.yaml"
    if not path.exists():
        raise FileNotFoundError(f"Tech config not found: {path}")
    with path.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def list_tech_nodes() -> list[str]:
    return sorted(path.stem for path in TECH_DIR.glob("*.yaml"))
