from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(os.environ.get("CAD_WORKFLOW_PROJECT_ROOT", Path.cwd()))
DEFAULT_SPEC = Path(os.environ.get("CAD_WORKFLOW_SPEC_PATH", PROJECT_ROOT / "02_迭代" / "v20" / "输入" / "workshop_layout_spec.json"))
DEFAULT_STYLE = Path(os.environ.get("CAD_WORKFLOW_STYLE_PATH", PROJECT_ROOT / "02_迭代" / "v20" / "输入" / "reference_style_spec.json"))
DEFAULT_OUT = Path(os.environ.get("CAD_WORKFLOW_OUTPUT_DIR", PROJECT_ROOT / "02_迭代" / "v20" / "输出"))


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def normalized(text: str) -> str:
    return text.replace("\\n", "").replace(" ", "")


def rect(room: dict[str, Any]) -> tuple[float, float, float, float]:
    return (
        float(room["x_m"]),
        float(room["y_m"]),
        float(room["x_m"] + room["width_m"]),
        float(room["y_m"] + room["height_m"]),
    )


def overlap_area(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> float:
    x0 = max(a[0], b[0])
    y0 = max(a[1], b[1])
    x1 = min(a[2], b[2])
    y1 = min(a[3], b[3])
    if x1 <= x0 or y1 <= y0:
        return 0.0
    return (x1 - x0) * (y1 - y0)


def validate_spec(spec: dict[str, Any]) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []

    def add(name: str, ok: bool, detail: str):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    workshop = spec["workshop"]
    add("workshop_size", workshop["width_m"] == 70 and workshop["height_m"] == 40, f"{workshop['width_m']}m x {workshop['height_m']}m")
    add("workshop_area", workshop["area_m2"] == workshop["width_m"] * workshop["height_m"], f"{workshop['area_m2']}m2")
    add("axis_x_count", len(workshop["axis_x"]["positions_m"]) == 8, str(workshop["axis_x"]["positions_m"]))
    add("axis_y_count", len(workshop["axis_y"]["positions_m"]) == 5, str(workshop["axis_y"]["positions_m"]))
    add("axis_x_extent", workshop["axis_x"]["positions_m"][0] == 0 and workshop["axis_x"]["positions_m"][-1] == 70, str(workshop["axis_x"]["positions_m"]))
    add("axis_y_extent", workshop["axis_y"]["positions_m"][0] == 0 and workshop["axis_y"]["positions_m"][-1] == 40, str(workshop["axis_y"]["positions_m"]))
    add("sheet_scale_v20", spec["sheet"]["scale_text"] == "1:250" and spec["sheet"]["scale_mm_per_m"] == 4.0, f"{spec['sheet']['scale_text']} / {spec['sheet']['scale_mm_per_m']}")
    add("hatch_disabled_in_spec", all(zone.get("hatch_spacing_mm") is None for zone in spec["zones"].values()), json.dumps(spec["zones"], ensure_ascii=False))

    room_names = [normalized(r["name"]) for r in spec["rooms"]]
    for required in spec["required_rooms"]:
        add(f"required_room_{required}", any(required in name for name in room_names), required)

    for room in spec["rooms"]:
        x0, y0, x1, y1 = rect(room)
        inside = x0 >= 0 and y0 >= 0 and x1 <= workshop["width_m"] and y1 <= workshop["height_m"]
        add(f"room_inside_{room['id']}", inside, f"{room['name']} ({x0}, {y0}, {x1}, {y1})")
        positive = room["width_m"] > 0 and room["height_m"] > 0
        add(f"room_positive_{room['id']}", positive, f"{room['width_m']} x {room['height_m']}")

    overlaps = []
    rooms = spec["rooms"]
    for i in range(len(rooms)):
        for j in range(i + 1, len(rooms)):
            area = overlap_area(rect(rooms[i]), rect(rooms[j]))
            if area > 1e-6:
                overlaps.append((rooms[i]["id"], rooms[j]["id"], area))
    add("room_overlap", not overlaps, json.dumps(overlaps, ensure_ascii=False))

    equip_ids = {e["id"] for e in spec["equipment"]}
    add("equipment_unique_ids", len(equip_ids) == len(spec["equipment"]), f"{len(equip_ids)} / {len(spec['equipment'])}")
    add("equipment_symbols_present", len(spec["equipment"]) >= 10, f"{len(spec['equipment'])} equipment symbols")
    add("equipment_schedule_removed", "equipment_schedule" not in spec, "right-side equipment table is out of v20 scope")
    add("fermentation_tanks_count", sum(1 for e in spec["equipment"] if e["name"] == "发酵罐") == 4, "发酵罐 x4")
    add("door_count", len(spec.get("doors", [])) >= 10, f"{len(spec.get('doors', []))} doors")
    return checks


def validate_style(style_path: Path) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []
    exists = style_path.exists()
    checks.append({"name": "reference_style_spec_exists", "ok": exists, "detail": str(style_path)})
    if not exists:
        return checks
    style = load_json(style_path)
    acceptance = style.get("acceptance", [])
    required = ["左侧厂区图占据主视觉", "不存在右侧设备表", "存在参考图风格标题栏", "存在四周圆圈轴号", "存在四周尺寸链且单位为 mm", "四边轴号圈和尺寸链外圈关系一致", "存在门洞、门扇和开启弧", "SVG 中不出现 hatch 斜线填充", "SVG 中不出现贯穿厂区的 grid 线"]
    for item in required:
        checks.append({"name": f"style_acceptance_{item}", "ok": item in acceptance, "detail": item})
    return checks


def validate_outputs(spec: dict[str, Any], out_dir: Path) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []
    for filename in spec["expected_outputs"]:
        path = out_dir / filename
        exists = path.exists()
        size = path.stat().st_size if exists else 0
        checks.append({
            "name": f"output_{filename}",
            "ok": exists and size > 256,
            "detail": f"{size} bytes" if exists else "missing"
        })

    svg_path = out_dir / "车间布置图_v20_sheet.svg"
    if svg_path.exists():
        svg = svg_path.read_text(encoding="utf-8", errors="ignore")
        required_text = ["工艺平面布置图", "70000", "40000", "NY18-WORKSHOP-CAD-V20"]
        for item in required_text:
            checks.append({"name": f"svg_contains_{item}", "ok": item in svg, "detail": item})
        forbidden_text = ["设备名称", "尺寸(mm)", "台数", "class=\"hatch\"", ".hatch", "class=\"grid\""]
        for item in forbidden_text:
            checks.append({"name": f"svg_not_contains_{item}", "ok": item not in svg, "detail": item})
    else:
        checks.append({"name": "svg_content_checks", "ok": False, "detail": "SVG missing"})

    report_path = out_dir / "车间布置图_v20_build_report.json"
    if report_path.exists():
        report = load_json(report_path)
        checks.append({"name": "build_report_status", "ok": report.get("status") == "built", "detail": str(report.get("status"))})
        checks.append({"name": "build_report_style_reference", "ok": "生产车间.png" in report.get("style_reference", ""), "detail": str(report.get("style_reference"))})
        checks.append({"name": "build_report_layout_policy", "ok": report.get("layout_policy") == "left_focus_no_equipment_table_cad_annotation_all_sides_no_hatch_no_internal_grid", "detail": str(report.get("layout_policy"))})
        checks.append({"name": "build_report_hatch_policy", "ok": report.get("hatch_policy") == "disabled", "detail": str(report.get("hatch_policy"))})
        checks.append({"name": "build_report_axis_bubble_offset", "ok": float(report.get("axis_bubble_offset_mm", -1)) == 38.0, "detail": str(report.get("axis_bubble_offset_mm"))})
        checks.append({"name": "build_report_dimension_line_offset", "ok": float(report.get("dimension_line_offset_mm", -1)) == 30.0, "detail": str(report.get("dimension_line_offset_mm"))})
        checks.append({"name": "build_report_sheet_objects", "ok": int(report.get("sheet_object_count", 0)) > 280, "detail": str(report.get("sheet_object_count", 0))})
    else:
        checks.append({"name": "build_report_present", "ok": False, "detail": "missing"})

    return checks


def main():
    parser = argparse.ArgumentParser(description="Validate v20 left-focus workshop layout spec and generated outputs without room hatch or internal grid lines.")
    parser.add_argument("--spec", type=Path, default=DEFAULT_SPEC)
    parser.add_argument("--style", type=Path, default=DEFAULT_STYLE)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    spec = load_json(args.spec)
    checks = validate_spec(spec) + validate_style(args.style) + validate_outputs(spec, args.out)
    failed = [c for c in checks if not c["ok"]]
    report = {
        "status": "pass" if not failed else "fail",
        "check_count": len(checks),
        "failed_count": len(failed),
        "checks": checks
    }
    report_path = args.out / "车间布置图_v20_validation.json"
    args.out.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
