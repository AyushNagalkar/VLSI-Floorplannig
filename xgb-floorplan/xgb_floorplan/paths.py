from __future__ import annotations

from pathlib import Path

PKG_ROOT = Path(__file__).resolve().parent.parent
VLSI_ROOT = PKG_ROOT.parent
AI_TCL_ROOT = VLSI_ROOT / "AI_TCL"
MODELS_DIR = PKG_ROOT / "models"
