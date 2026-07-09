from __future__ import annotations

import runpy
import sys
from pathlib import Path


PACKAGE_ROOT = Path(__file__).resolve().parents[3]
TARGET = PACKAGE_ROOT / "core" / "scripts" / "run_profile_from_project_root.py"

sys.argv = [str(TARGET), "--profile", "v20", "--skip-validate", *sys.argv[1:]]
runpy.run_path(str(TARGET), run_name="__main__")
