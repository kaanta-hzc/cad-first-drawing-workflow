from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path


PACKAGE_ROOT = Path(__file__).resolve().parents[2]
PROFILES_ROOT = PACKAGE_ROOT / "profiles"


def default_build_cmd() -> str:
    freecadcmd = shutil.which("freecadcmd")
    if freecadcmd:
        freecad_python = Path(freecadcmd).with_name("python.exe")
        if freecad_python.exists():
            return str(freecad_python)
        return freecadcmd
    return sys.executable


def load_profile(profile_name: str) -> tuple[Path, dict]:
    profile_dir = PROFILES_ROOT / profile_name
    manifest_path = profile_dir / "profile.json"
    if not manifest_path.exists():
        available = sorted(p.name for p in PROFILES_ROOT.iterdir() if (p / "profile.json").exists())
        raise SystemExit(f"Profile not found: {profile_name}. Available: {', '.join(available) or '(none)'}")
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    return profile_dir, data


def resolve_path(base: Path, value: str, label: str) -> Path:
    path = (base / value).resolve()
    if not path.exists():
        raise SystemExit(f"{label} not found: {path}")
    return path


def run_command(cmd: list[str], cwd: Path, env: dict[str, str], dry_run: bool) -> None:
    printable = subprocess.list2cmdline(cmd)
    print(f"[run] {printable}")
    if dry_run:
        return
    subprocess.run(cmd, cwd=str(cwd), check=True, env=env)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a CAD-first profile from a project root.")
    parser.add_argument("--project-root", type=Path, default=Path.cwd())
    parser.add_argument("--profile", default="v20")
    parser.add_argument("--build-cmd", dest="build_cmd", default=default_build_cmd())
    parser.add_argument("--freecadcmd", dest="build_cmd", help=argparse.SUPPRESS)
    parser.add_argument("--python", default=sys.executable)
    parser.add_argument("--skip-build", action="store_true")
    parser.add_argument("--skip-validate", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    project_root = args.project_root.resolve()
    if not project_root.exists():
        raise SystemExit(f"Project root not found: {project_root}")

    profile_dir, manifest = load_profile(args.profile)
    build_script = resolve_path(profile_dir, manifest["build_script"], "Build script")
    validate_script = resolve_path(profile_dir, manifest["validate_script"], "Validate script")
    spec_path = resolve_path(project_root, manifest["spec_path"], "Spec")
    out_dir = (project_root / manifest["output_dir"]).resolve()
    style_path = None
    if manifest.get("style_path"):
        style_path = resolve_path(project_root, manifest["style_path"], "Style")

    print(f"[profile] {manifest.get('display_name', args.profile)}")
    print(f"[project] {project_root}")
    print(f"[spec] {spec_path}")
    if style_path is not None:
        print(f"[style] {style_path}")
    print(f"[output] {out_dir}")

    workflow_env = os.environ.copy()
    workflow_env["CAD_WORKFLOW_PROJECT_ROOT"] = str(project_root)
    workflow_env["CAD_WORKFLOW_SPEC_PATH"] = str(spec_path)
    workflow_env["CAD_WORKFLOW_OUTPUT_DIR"] = str(out_dir)
    if style_path is not None:
        workflow_env["CAD_WORKFLOW_STYLE_PATH"] = str(style_path)

    if not args.skip_build:
        build_cmd = [args.build_cmd, str(build_script)]
        run_command(build_cmd, project_root, workflow_env, args.dry_run)

    if not args.skip_validate:
        validate_cmd = [args.python, str(validate_script)]
        run_command(validate_cmd, project_root, workflow_env, args.dry_run)


if __name__ == "__main__":
    main()
