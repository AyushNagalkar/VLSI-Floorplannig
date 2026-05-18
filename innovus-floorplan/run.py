#!/usr/bin/env python3
"""Run the Innovus Floorplan AI web server."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from app.main import main

if __name__ == "__main__":
    main()
