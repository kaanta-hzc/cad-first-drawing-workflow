from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

import FreeCAD as App
import Draft
import Part
import importDXF
from PIL import Image, ImageDraw, ImageFont


PROJECT_ROOT = Path(os.environ.get("CAD_WORKFLOW_PROJECT_ROOT", Path.cwd()))
DEFAULT_SPEC = Path(os.environ.get("CAD_WORKFLOW_SPEC_PATH", PROJECT_ROOT / "02_迭代" / "v20" / "输入" / "workshop_layout_spec.json"))
DEFAULT_OUT = Path(os.environ.get("CAD_WORKFLOW_OUTPUT_DIR", PROJECT_ROOT / "02_迭代" / "v20" / "输出"))
FONT_PATH = Path(r"C:\Windows\Fonts\simhei.ttf")
APPENDIX_TITLE = "附图3：工艺平面布置图"
TOP_RIGHT_NOTE = "外墙厚：500mm\\n内墙厚：240mm\\n单开门：宽900mm\\n双开门：宽1800mm"
AXIS_BUBBLE_RADIUS = 3.6
AXIS_TEXT_SIZE = 2.4
DIM_TOTAL_TEXT_SIZE = 2.5
DIM_LINE_OFFSET = 30.0
AXIS_BUBBLE_OFFSET = 38.0
TITLE_BLOCK_X = 230.0
TITLE_BLOCK_Y = 12.0
TITLE_BLOCK_W = 175.0
TITLE_BLOCK_H = 46.0
TITLE_SCHOOL_SIZE = 3.0
TITLE_PROJECT_SIZE = 2.4
TITLE_DRAWING_SIZE = 2.8
TITLE_FIELD_SIZE = 1.9
TITLE_VALUE_SIZE = 2.4


def load_spec(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def safe_name(text: str) -> str:
    keep = []
    for ch in text:
        if ch.isalnum() and ord(ch) < 128:
            keep.append(ch)
        elif ch in ("_", "-"):
            keep.append(ch)
    return "".join(keep) or "obj"


def clean_label(text: str) -> str:
    return text.replace("\\n", " ")


def split_label(text: str) -> list[str]:
    return [part for part in text.split("\\n") if part]


def vec(x: float, y: float) -> App.Vector:
    return App.Vector(float(x), float(y), 0)


def make_group(doc, name: str):
    return doc.addObject("App::DocumentObjectGroup", name)


def add_shape(doc, group, shape, name: str, label: str | None = None):
    if shape is None:
        return None
    obj = doc.addObject("Part::Feature", safe_name(name))
    obj.Shape = shape
    obj.Label = label or name
    group.addObject(obj)
    return obj


def rect_shape(x: float, y: float, w: float, h: float):
    points = [vec(x, y), vec(x + w, y), vec(x + w, y + h), vec(x, y + h), vec(x, y)]
    return Part.makePolygon(points)


def line_shape(x1: float, y1: float, x2: float, y2: float):
    if abs(x1 - x2) < 1e-9 and abs(y1 - y2) < 1e-9:
        return None
    return Part.makeLine(vec(x1, y1), vec(x2, y2))


def circle_shape(cx: float, cy: float, radius: float):
    return Part.makeCircle(radius, vec(cx, cy), App.Vector(0, 0, 1))


def arc_shape(cx: float, cy: float, radius: float, start_deg: float, end_deg: float):
    circle = Part.Circle(vec(cx, cy), App.Vector(0, 0, 1), float(radius))
    return Part.ArcOfCircle(circle, math.radians(start_deg), math.radians(end_deg)).toShape()


def estimated_text_width(text: str, size: float) -> float:
    width = 0.0
    for ch in text:
        width += size * (0.58 if ord(ch) < 128 else 0.95)
    return width


def add_text(doc, group, text: str, x: float, y: float, size: float, name: str, angle: float = 0):
    if not text:
        return []
    objects = []
    for idx, line in enumerate(split_label(text)):
        obj = Draft.make_shapestring(
            String=line,
            FontFile=str(FONT_PATH),
            Size=float(size),
            Tracking=0,
        )
        obj.Label = f"{name}_{idx}"
        y_offset = -(idx * size * 1.35)
        obj.Placement = App.Placement(
            App.Vector(float(x), float(y + y_offset), 0),
            App.Rotation(App.Vector(0, 0, 1), float(angle)),
        )
        group.addObject(obj)
        objects.append(obj)
    return objects


def add_centered_text(doc, group, text: str, cx: float, cy: float, size: float, name: str, angle: float = 0):
    lines = split_label(text)
    total_h = size * (len(lines) - 1) * 1.35
    for idx, line in enumerate(lines):
        width = estimated_text_width(line, size)
        x = cx - width / 2
        y = cy + total_h / 2 - idx * size * 1.35 - size * 0.35
        add_text(doc, group, line, x, y, size, f"{name}_{idx}", angle)


def add_right_aligned_text(doc, group, text: str, x_right: float, y: float, size: float, name: str, angle: float = 0):
    lines = split_label(text)
    total_h = size * (len(lines) - 1) * 1.35
    for idx, line in enumerate(lines):
        width = estimated_text_width(line, size)
        x = x_right - width
        y_offset = total_h / 2 - idx * size * 1.35 - size * 0.35
        add_text(doc, group, line, x, y + y_offset, size, f"{name}_{idx}", angle)


def sheet_xy(spec: dict[str, Any], x_m: float, y_m: float) -> tuple[float, float]:
    ox, oy = spec["sheet"]["drawing_origin_mm"]
    s = spec["sheet"]["scale_mm_per_m"]
    return ox + x_m * s, oy + y_m * s


def add_arrow(doc, group, points: list[list[float]], scale: float, origin: tuple[float, float], name: str):
    ox, oy = origin
    scaled = [(ox + x * scale, oy + y * scale) for x, y in points]
    for idx in range(len(scaled) - 1):
        x1, y1 = scaled[idx]
        x2, y2 = scaled[idx + 1]
        add_shape(doc, group, line_shape(x1, y1, x2, y2), f"{name}_line_{idx}", name)
    if len(scaled) >= 2:
        x1, y1 = scaled[-2]
        x2, y2 = scaled[-1]
        angle = math.atan2(y2 - y1, x2 - x1)
        head = 3.0
        for head_idx, delta in enumerate((math.pi * 0.82, -math.pi * 0.82), start=1):
            xh = x2 + head * math.cos(angle + delta)
            yh = y2 + head * math.sin(angle + delta)
            add_shape(doc, group, line_shape(x2, y2, xh, yh), f"{name}_head_{head_idx}", name)


def equipment_dimension_mm(item: dict[str, Any]) -> str:
    if item["type"] == "tank":
        return f"直径{item['radius_m'] * 2 * 1000:.0f}"
    return f"{item['width_m'] * 1000:.0f}X{item['height_m'] * 1000:.0f}"


def build_equipment_rows(spec: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for idx, item in enumerate(spec["equipment"], start=1):
        rows.append({
            "seq": idx,
            "name": item["name"],
            "model": "待核对",
            "size": equipment_dimension_mm(item),
            "count": 1,
        })
    return rows


def add_axis_and_dimensions(doc, groups: dict[str, Any], spec: dict[str, Any]):
    grid = groups["grid"]
    dim = groups["dimension"]
    text = groups["text"]
    s = spec["sheet"]["scale_mm_per_m"]
    ox, oy = spec["sheet"]["drawing_origin_mm"]
    ww = spec["workshop"]["width_m"] * s
    wh = spec["workshop"]["height_m"] * s

    top_axis_y = oy + wh + AXIS_BUBBLE_OFFSET
    bottom_axis_y = oy - AXIS_BUBBLE_OFFSET
    left_axis_x = ox - AXIS_BUBBLE_OFFSET
    right_axis_x = ox + ww + AXIS_BUBBLE_OFFSET
    top_dim_y = oy + wh + DIM_LINE_OFFSET
    bottom_dim_y = oy - DIM_LINE_OFFSET
    left_dim_x = ox - DIM_LINE_OFFSET
    right_dim_x = ox + ww + DIM_LINE_OFFSET

    for label, x_m in zip(spec["workshop"]["axis_x"]["labels"], spec["workshop"]["axis_x"]["positions_m"]):
        x = ox + x_m * s
        for y, suffix in ((bottom_axis_y, "bottom"), (top_axis_y, "top")):
            add_shape(doc, grid, circle_shape(x, y, AXIS_BUBBLE_RADIUS), f"axis_x_{suffix}_{label}", label)
            add_centered_text(doc, text, label, x, y, AXIS_TEXT_SIZE, f"axis_x_text_{suffix}_{label}")

    for label, y_m in zip(spec["workshop"]["axis_y"]["labels"], spec["workshop"]["axis_y"]["positions_m"]):
        y = oy + y_m * s
        for x, suffix in ((left_axis_x, "left"), (right_axis_x, "right")):
            add_shape(doc, grid, circle_shape(x, y, AXIS_BUBBLE_RADIUS), f"axis_y_{suffix}_{label}", label)
            add_centered_text(doc, text, label, x, y, AXIS_TEXT_SIZE, f"axis_y_text_{suffix}_{label}")

    def dim_x(y: float, name: str, text_side: int, ext_y0: float):
        positions = spec["workshop"]["axis_x"]["positions_m"]
        add_shape(doc, dim, line_shape(ox, y, ox + ww, y), f"{name}_total", "70000")
        for x_m in positions:
            x = ox + x_m * s
            add_shape(doc, dim, line_shape(x, y - 2.5, x, y + 2.5), f"{name}_tick_{x_m}", "dimension tick")
            add_shape(doc, dim, line_shape(x, ext_y0, x, y), f"{name}_ext_{x_m}", "dimension extension")
        for idx in range(len(positions) - 1):
            x1 = ox + positions[idx] * s
            x2 = ox + positions[idx + 1] * s
            value = int((positions[idx + 1] - positions[idx]) * 1000)
            add_centered_text(doc, text, str(value), (x1 + x2) / 2, y + text_side * 4, DIM_TOTAL_TEXT_SIZE - 0.4, f"{name}_seg_{idx}")
        add_centered_text(doc, text, "70000", ox + ww / 2, y + text_side * 9, DIM_TOTAL_TEXT_SIZE, f"{name}_total_text")

    def dim_y(x: float, name: str, text_side: int, text_angle: float, ext_x0: float):
        positions = spec["workshop"]["axis_y"]["positions_m"]
        add_shape(doc, dim, line_shape(x, oy, x, oy + wh), f"{name}_total", "40000")
        for y_m in positions:
            y = oy + y_m * s
            add_shape(doc, dim, line_shape(x - 2.5, y, x + 2.5, y), f"{name}_tick_{y_m}", "dimension tick")
            add_shape(doc, dim, line_shape(ext_x0, y, x, y), f"{name}_ext_{y_m}", "dimension extension")
        for idx in range(len(positions) - 1):
            y1 = oy + positions[idx] * s
            y2 = oy + positions[idx + 1] * s
            value = int((positions[idx + 1] - positions[idx]) * 1000)
            add_centered_text(doc, text, str(value), x + text_side * 6, (y1 + y2) / 2, DIM_TOTAL_TEXT_SIZE - 0.4, f"{name}_seg_{idx}", text_angle)
        add_centered_text(doc, text, "40000", x + text_side * 12, oy + wh / 2, DIM_TOTAL_TEXT_SIZE, f"{name}_total_text", text_angle)

    dim_x(top_dim_y, "dim_top", 1, oy + wh)
    dim_x(bottom_dim_y, "dim_bottom", -1, oy)
    dim_y(left_dim_x, "dim_left", -1, 90, ox)
    dim_y(right_dim_x, "dim_right", -0.55, -90, ox + ww)


def add_doors(doc, groups: dict[str, Any], spec: dict[str, Any]):
    door_group = groups["door"]
    s = spec["sheet"]["scale_mm_per_m"]
    width_m = spec["workshop"]["width_m"]
    height_m = spec["workshop"]["height_m"]
    for idx, door in enumerate(spec["doors"], start=1):
        x, y = sheet_xy(spec, door["x_m"], door["y_m"])
        d = door["width_m"] * s
        if door["orientation"] == "horizontal":
            sign = 1 if door["y_m"] <= height_m / 2 else -1
            hinge_x = x - d / 2
            start = 0 if sign > 0 else -90
            end = 90 if sign > 0 else 0
            add_shape(doc, door_group, line_shape(hinge_x, y, hinge_x, y + sign * d), f"door_leaf_{idx}", "door leaf")
            add_shape(doc, door_group, arc_shape(hinge_x, y, d, start, end), f"door_arc_{idx}", "door swing")
            add_shape(doc, door_group, line_shape(x - d / 2, y, x + d / 2, y), f"door_opening_{idx}", "door opening")
        else:
            sign = 1 if door["x_m"] <= width_m / 2 else -1
            hinge_y = y - d / 2
            start = 0 if sign > 0 else 90
            end = 90 if sign > 0 else 180
            add_shape(doc, door_group, line_shape(x, hinge_y, x + sign * d, hinge_y), f"door_leaf_{idx}", "door leaf")
            add_shape(doc, door_group, arc_shape(x, hinge_y, d, start, end), f"door_arc_{idx}", "door swing")
            add_shape(doc, door_group, line_shape(x, y - d / 2, x, y + d / 2), f"door_opening_{idx}", "door opening")


def add_equipment(doc, groups: dict[str, Any], spec: dict[str, Any]):
    equip = groups["equipment"]
    text = groups["text"]
    s = spec["sheet"]["scale_mm_per_m"]
    for idx, item in enumerate(spec["equipment"], start=1):
        if item["type"] == "tank":
            x, y = sheet_xy(spec, item["x_m"], item["y_m"])
            r = item["radius_m"] * s
            add_shape(doc, equip, circle_shape(x, y, r), f"equip_{item['id']}", item["name"])
            add_centered_text(doc, text, str(idx), x, y, 2.4, f"equip_no_{idx}")
        else:
            cx, cy = sheet_xy(spec, item["x_m"], item["y_m"])
            rw = item["width_m"] * s
            rh = item["height_m"] * s
            add_shape(doc, equip, rect_shape(cx - rw / 2, cy - rh / 2, rw, rh), f"equip_{item['id']}", item["name"])
            add_centered_text(doc, text, str(idx), cx, cy + rh / 2 + 2.0, 2.2, f"equip_no_{idx}")


def add_equipment_table(doc, groups: dict[str, Any], spec: dict[str, Any]):
    table = groups["table"]
    text = groups["text"]
    rows = build_equipment_rows(spec)
    x = 284.0
    y = 75.0
    row_h = 5.2
    header_h = 7.0
    widths = [10.0, 36.0, 23.0, 40.0, 12.0]
    total_w = sum(widths)
    total_h = header_h + row_h * (len(rows) + 1)
    add_shape(doc, table, rect_shape(x, y, total_w, total_h), "equipment_table_frame", "equipment table")
    col_x = x
    for col_w in widths[:-1]:
        col_x += col_w
        add_shape(doc, table, line_shape(col_x, y, col_x, y + total_h), f"equipment_table_col_{col_x}", "equipment table column")
    add_shape(doc, table, line_shape(x, y + total_h - header_h, x + total_w, y + total_h - header_h), "equipment_table_header_line", "equipment table header")
    for idx in range(len(rows) + 1):
        yy = y + idx * row_h
        add_shape(doc, table, line_shape(x, yy, x + total_w, yy), f"equipment_table_row_{idx}", "equipment table row")
    headers = ["序号", "设备名称", "型号", "尺寸(mm)", "台数"]
    cursor = x
    for header, col_w in zip(headers, widths):
        add_centered_text(doc, text, header, cursor + col_w / 2, y + total_h - 4.8, 2.5, f"equipment_header_{header}")
        cursor += col_w
    for ridx, row in enumerate(rows):
        cy = y + total_h - header_h - row_h * (ridx + 0.55)
        values = [str(row["seq"]), row["name"], row["model"], row["size"], str(row["count"])]
        cursor = x
        for cidx, (value, col_w) in enumerate(zip(values, widths)):
            size = 1.9 if cidx in (1, 3) else 2.0
            add_centered_text(doc, text, value, cursor + col_w / 2, cy, size, f"equipment_row_{ridx}_{cidx}")
            cursor += col_w


def add_title_block(doc, groups: dict[str, Any], spec: dict[str, Any]):
    title = groups["title"]
    text = groups["text"]
    x, y, w, h = TITLE_BLOCK_X, TITLE_BLOCK_Y, TITLE_BLOCK_W, TITLE_BLOCK_H
    add_shape(doc, title, rect_shape(x, y, w, h), "title_block_frame", "title block")
    for yy in [y + 8, y + 16, y + 25, y + 34]:
        add_shape(doc, title, line_shape(x, yy, x + w, yy), f"title_block_row_{yy}", "title block row")
    for xx in [x + 18, x + 38, x + 65, x + 98, x + 128]:
        add_shape(doc, title, line_shape(xx, y, xx, y + 25), f"title_block_col_{xx}", "title block column")
    add_right_aligned_text(doc, text, "内蒙古农业大学", x + w - 8, y + 39, TITLE_SCHOOL_SIZE, "title_school")
    add_right_aligned_text(doc, text, "日产18吨低糖低脂干噎酸奶工厂设计", x + w - 8, y + 30, TITLE_PROJECT_SIZE, "title_project")
    add_centered_text(doc, text, "生产车间工艺平面布置图", x + 67, y + 30, TITLE_DRAWING_SIZE, "title_drawing")
    add_text(doc, text, "标记", x + 2, y + 19.5, TITLE_FIELD_SIZE, "title_mark")
    add_text(doc, text, "处数", x + 20, y + 19.5, TITLE_FIELD_SIZE, "title_count")
    add_text(doc, text, "分区", x + 40, y + 19.5, TITLE_FIELD_SIZE, "title_zone")
    add_text(doc, text, "更改文件号", x + 67, y + 19.5, TITLE_FIELD_SIZE, "title_change")
    add_text(doc, text, "签名", x + 101, y + 19.5, TITLE_FIELD_SIZE, "title_sign")
    add_text(doc, text, "年、月、日", x + 130, y + 19.5, TITLE_FIELD_SIZE, "title_date_label")
    add_text(doc, text, "设计", x + 2, y + 10.5, TITLE_FIELD_SIZE, "title_design")
    add_text(doc, text, "校对", x + 2, y + 2.8, TITLE_FIELD_SIZE, "title_check")
    add_text(doc, text, "阶段标记", x + 70, y + 10.5, TITLE_FIELD_SIZE, "title_phase")
    add_text(doc, text, "重量", x + 101, y + 10.5, TITLE_FIELD_SIZE, "title_weight")
    add_text(doc, text, "比例", x + 129, y + 10.5, TITLE_FIELD_SIZE, "title_scale_label")
    add_centered_text(doc, text, spec["sheet"]["scale_text"], x + 143, y + 2.8, TITLE_VALUE_SIZE, "title_scale")
    add_centered_text(doc, text, spec["drawing_id"], x + 132, y + 20.0, TITLE_VALUE_SIZE, "title_id")


def add_page_frame(doc, groups: dict[str, Any], spec: dict[str, Any]):
    frame = groups["frame"]
    text = groups["text"]
    sheet = spec["sheet"]
    w, h = sheet["width_mm"], sheet["height_mm"]
    add_shape(doc, frame, rect_shape(0, 0, w, h), "page_outer_frame", "A3 page outer frame")
    add_shape(doc, frame, rect_shape(10, 8, w - 20, h - 16), "page_inner_frame", "A3 page inner frame")
    add_text(doc, text, APPENDIX_TITLE, 20, h - 8, 3.0, "appendix_title")
    add_right_aligned_text(doc, text, TOP_RIGHT_NOTE, 378, h - 16, 2.2, "wall_note")


def build_model_group(doc, spec: dict[str, Any]):
    group = make_group(doc, "MODEL_1_TO_1")
    scale = 1000.0
    w = spec["workshop"]["width_m"] * scale
    h = spec["workshop"]["height_m"] * scale
    add_shape(doc, group, rect_shape(0, 0, w, h), "model_outer_wall", "MODEL outer wall 70m x 40m")
    for room in spec["rooms"]:
        x = room["x_m"] * scale
        y = room["y_m"] * scale
        rw = room["width_m"] * scale
        rh = room["height_m"] * scale
        add_shape(doc, group, rect_shape(x, y, rw, rh), f"model_{room['id']}", room["name"])
    for axis_x in spec["workshop"]["axis_x"]["positions_m"]:
        add_shape(doc, group, line_shape(axis_x * scale, 0, axis_x * scale, h), f"model_axis_x_{axis_x}", "axis")
    for axis_y in spec["workshop"]["axis_y"]["positions_m"]:
        add_shape(doc, group, line_shape(0, axis_y * scale, w, axis_y * scale), f"model_axis_y_{axis_y}", "axis")
    return group


def build_sheet_group(doc, spec: dict[str, Any]):
    sheet_group = make_group(doc, "SHEET_1_TO_250")
    groups = {
        "frame": make_group(doc, "FRAME"),
        "wall": make_group(doc, "WALL"),
        "grid": make_group(doc, "GRID_AXIS"),
        "room": make_group(doc, "ROOM"),
        "door": make_group(doc, "DOOR"),
        "equipment": make_group(doc, "EQUIPMENT"),
        "flow": make_group(doc, "FLOW"),
        "dimension": make_group(doc, "DIMENSION"),
        "table": make_group(doc, "EQUIPMENT_TABLE"),
        "title": make_group(doc, "TITLE_BLOCK"),
        "text": make_group(doc, "TEXT"),
    }
    for group in groups.values():
        sheet_group.addObject(group)

    s = spec["sheet"]["scale_mm_per_m"]
    ox, oy = spec["sheet"]["drawing_origin_mm"]
    ww = spec["workshop"]["width_m"] * s
    wh = spec["workshop"]["height_m"] * s

    add_page_frame(doc, groups, spec)
    add_shape(doc, groups["wall"], rect_shape(ox, oy, ww, wh), "workshop_outer_wall", "outer wall")
    add_shape(doc, groups["wall"], rect_shape(ox + 1.2, oy + 1.2, ww - 2.4, wh - 2.4), "workshop_inner_wall", "inner face of outer wall")

    for room in spec["rooms"]:
        x, y = sheet_xy(spec, room["x_m"], room["y_m"])
        rw = room["width_m"] * s
        rh = room["height_m"] * s
        add_shape(doc, groups["room"], rect_shape(x, y, rw, rh), f"room_{room['id']}", room["name"])
        font_size = 2.0 if len(clean_label(room["name"])) > 8 else 2.3
        add_centered_text(doc, groups["text"], room["name"], x + rw / 2, y + rh / 2, font_size, f"room_text_{room['id']}")

    add_axis_and_dimensions(doc, groups, spec)
    add_doors(doc, groups, spec)
    add_equipment(doc, groups, spec)

    for flow in spec["flows"]:
        add_arrow(doc, groups["flow"], flow["points_m"], s, (ox, oy), flow["id"])

    add_title_block(doc, groups, spec)
    return sheet_group


def flatten_group(group) -> list[Any]:
    objects = []
    for child in group.Group:
        if hasattr(child, "Group"):
            objects.extend(flatten_group(child))
        else:
            objects.append(child)
    return objects


def build(spec_path: Path, out_dir: Path):
    spec = load_spec(spec_path)
    out_dir.mkdir(parents=True, exist_ok=True)
    doc = App.newDocument("WorkshopLayoutCadV20")
    model_group = build_model_group(doc, spec)
    sheet_group = build_sheet_group(doc, spec)
    doc.recompute()

    fcstd_path = out_dir / "车间布置图_v20_cad.FCStd"
    model_dxf = out_dir / "车间布置图_v20_model_1_1.dxf"
    sheet_dxf = out_dir / "车间布置图_v20_sheet_1_250.dxf"
    svg_path = out_dir / "车间布置图_v20_sheet.svg"
    preview_png = out_dir / "车间布置图_v20_preview.png"
    preview_pdf = out_dir / "车间布置图_v20_preview.pdf"
    report_path = out_dir / "车间布置图_v20_build_report.json"

    doc.saveAs(str(fcstd_path))
    importDXF.export(flatten_group(model_group), str(model_dxf))
    importDXF.export(flatten_group(sheet_group), str(sheet_dxf))
    write_svg(spec, svg_path)
    render_preview(spec, preview_png, preview_pdf)

    report = {
        "status": "built",
        "spec": str(spec_path),
        "outputs": {
            "fcstd": str(fcstd_path),
            "model_dxf": str(model_dxf),
            "sheet_dxf": str(sheet_dxf),
            "svg": str(svg_path),
            "preview_png": str(preview_png),
            "preview_pdf": str(preview_pdf)
        },
        "model_object_count": len(flatten_group(model_group)),
        "sheet_object_count": len(flatten_group(sheet_group)),
        "style_reference": "01_参考资料/参考图/需求/生产车间.png",
        "layout_policy": "left_focus_no_equipment_table_cad_annotation_all_sides_no_hatch_no_internal_grid",
        "hatch_policy": "disabled",
        "axis_bubble_offset_mm": AXIS_BUBBLE_OFFSET,
        "dimension_line_offset_mm": DIM_LINE_OFFSET,
        "cad_policy": spec["cad_engine_policy"]
    }
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    App.closeDocument(doc.Name)
    print(json.dumps(report, ensure_ascii=False, indent=2))


def render_preview(spec: dict[str, Any], out_path: Path, pdf_path: Path):
    sheet = spec["sheet"]
    ppm = int(sheet["preview_px_per_mm"])
    width = int(sheet["width_mm"] * ppm)
    height = int(sheet["height_mm"] * ppm)
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    font_title = ImageFont.truetype(str(FONT_PATH), 18)
    font = ImageFont.truetype(str(FONT_PATH), 13)
    font_small = ImageFont.truetype(str(FONT_PATH), 10)
    font_tiny = ImageFont.truetype(str(FONT_PATH), 8)

    def mm_to_px(x: float, y: float) -> tuple[int, int]:
        return int(round(x * ppm)), int(round(height - y * ppm))

    def line_mm(x1: float, y1: float, x2: float, y2: float, fill="black", width_px=1):
        draw.line([mm_to_px(x1, y1), mm_to_px(x2, y2)], fill=fill, width=width_px)

    def rect_mm(x: float, y: float, w: float, h: float, outline="black", width_px=1):
        x0, y0 = mm_to_px(x, y + h)
        x1, y1 = mm_to_px(x + w, y)
        draw.rectangle([x0, y0, x1, y1], outline=outline, width=width_px)

    def text_mm(text: str, x: float, y: float, fnt=font_small, anchor="mm", fill="black"):
        px, py = mm_to_px(x, y)
        draw.text((px, py), text, font=fnt, fill=fill, anchor=anchor)

    def rotated_text_mm(text: str, x: float, y: float, angle: float, fnt=font_small, fill="black"):
        bbox = draw.textbbox((0, 0), text, font=fnt)
        tw = max(1, bbox[2] - bbox[0] + 8)
        th = max(1, bbox[3] - bbox[1] + 8)
        temp = Image.new("RGBA", (tw, th), (255, 255, 255, 0))
        temp_draw = ImageDraw.Draw(temp)
        temp_draw.text((4, 4), text, font=fnt, fill=fill)
        rotated = temp.rotate(angle, expand=True)
        px, py = mm_to_px(x, y)
        image.paste(rotated, (int(round(px - rotated.width / 2)), int(round(py - rotated.height / 2))), rotated)

    def circle_mm(cx: float, cy: float, r: float, width_px=1):
        x0, y0 = mm_to_px(cx - r, cy + r)
        x1, y1 = mm_to_px(cx + r, cy - r)
        draw.ellipse([x0, y0, x1, y1], outline="black", width=width_px)

    def arc_mm(cx: float, cy: float, r: float, start: float, end: float, width_px=1):
        x0, y0 = mm_to_px(cx - r, cy + r)
        x1, y1 = mm_to_px(cx + r, cy - r)
        draw.arc([x0, y0, x1, y1], start=-end, end=-start, fill="black", width=width_px)

    s = sheet["scale_mm_per_m"]
    ox, oy = sheet["drawing_origin_mm"]
    ww = spec["workshop"]["width_m"] * s
    wh = spec["workshop"]["height_m"] * s
    rect_mm(0, 0, sheet["width_mm"], sheet["height_mm"], width_px=2)
    rect_mm(10, 8, sheet["width_mm"] - 20, sheet["height_mm"] - 16, width_px=1)
    text_mm(APPENDIX_TITLE, 20, sheet["height_mm"] - 8, font, anchor="lt")
    note_lines = [
        "外墙厚：500mm",
        "内墙厚：240mm",
        "单开门：宽900mm",
        "双开门：宽1800mm",
    ]
    for idx, line in enumerate(note_lines):
        text_mm(line, 378, sheet["height_mm"] - 12 - idx * 5.2, font_small, anchor="rt")

    rect_mm(ox, oy, ww, wh, width_px=3)
    rect_mm(ox + 1.2, oy + 1.2, ww - 2.4, wh - 2.4, width_px=1)

    for room in spec["rooms"]:
        x = ox + room["x_m"] * s
        y = oy + room["y_m"] * s
        rw = room["width_m"] * s
        rh = room["height_m"] * s
        rect_mm(x, y, rw, rh, width_px=2)
        parts = split_label(room["name"])
        for idx, part in enumerate(parts):
            yy = y + rh / 2 + (len(parts) - idx - 1) * 3.3 - 2.0
            text_mm(part, x + rw / 2, yy, font_tiny if len(part) > 8 else font_small, anchor="mm")

    # Axis and dimensions.
    for label, x_m in zip(spec["workshop"]["axis_x"]["labels"], spec["workshop"]["axis_x"]["positions_m"]):
        x = ox + x_m * s
        for y in (oy - AXIS_BUBBLE_OFFSET, oy + wh + AXIS_BUBBLE_OFFSET):
            circle_mm(x, y, AXIS_BUBBLE_RADIUS, width_px=1)
            text_mm(label, x, y, font_small)
    for label, y_m in zip(spec["workshop"]["axis_y"]["labels"], spec["workshop"]["axis_y"]["positions_m"]):
        y = oy + y_m * s
        for x in (ox - AXIS_BUBBLE_OFFSET, ox + ww + AXIS_BUBBLE_OFFSET):
            circle_mm(x, y, AXIS_BUBBLE_RADIUS, width_px=1)
            text_mm(label, x, y, font_small)

    positions_x = spec["workshop"]["axis_x"]["positions_m"]
    for dim_y, direction, ext_y0 in ((oy + wh + DIM_LINE_OFFSET, 1, oy + wh), (oy - DIM_LINE_OFFSET, -1, oy)):
        line_mm(ox, dim_y, ox + ww, dim_y, width_px=1)
        for x_m in positions_x:
            x = ox + x_m * s
            line_mm(x, dim_y - 2.5, x, dim_y + 2.5, width_px=1)
            line_mm(x, ext_y0, x, dim_y, fill=(90, 90, 90), width_px=1)
        for idx in range(len(positions_x) - 1):
            x1 = ox + positions_x[idx] * s
            x2 = ox + positions_x[idx + 1] * s
            text_mm(str(int((positions_x[idx + 1] - positions_x[idx]) * 1000)), (x1 + x2) / 2, dim_y + direction * 4, font_tiny)
        text_mm("70000", ox + ww / 2, dim_y + direction * 9, font_small)

    positions_y = spec["workshop"]["axis_y"]["positions_m"]
    for dim_x, direction, angle, ext_x0 in ((ox - DIM_LINE_OFFSET, -1, 90, ox), (ox + ww + DIM_LINE_OFFSET, -0.55, -90, ox + ww)):
        line_mm(dim_x, oy, dim_x, oy + wh, width_px=1)
        for y_m in positions_y:
            y = oy + y_m * s
            line_mm(dim_x - 2.5, y, dim_x + 2.5, y, width_px=1)
            line_mm(ext_x0, y, dim_x, y, fill=(90, 90, 90), width_px=1)
        for idx in range(len(positions_y) - 1):
            y1 = oy + positions_y[idx] * s
            y2 = oy + positions_y[idx + 1] * s
            rotated_text_mm(str(int((positions_y[idx + 1] - positions_y[idx]) * 1000)), dim_x + direction * 6, (y1 + y2) / 2, angle, font_tiny)
        rotated_text_mm("40000", dim_x + direction * 12, oy + wh / 2, angle, font_small)

    # Doors with white gaps in the preview.
    for door in spec["doors"]:
        x, y = sheet_xy(spec, door["x_m"], door["y_m"])
        d = door["width_m"] * s
        if door["orientation"] == "horizontal":
            sign = 1 if door["y_m"] <= spec["workshop"]["height_m"] / 2 else -1
            line_mm(x - d / 2, y, x + d / 2, y, fill="white", width_px=5)
            line_mm(x - d / 2, y, x - d / 2, y + sign * d, width_px=1)
            arc_mm(x - d / 2, y, d, 0 if sign > 0 else -90, 90 if sign > 0 else 0)
        else:
            sign = 1 if door["x_m"] <= spec["workshop"]["width_m"] / 2 else -1
            line_mm(x, y - d / 2, x, y + d / 2, fill="white", width_px=5)
            line_mm(x, y - d / 2, x + sign * d, y - d / 2, width_px=1)
            arc_mm(x, y - d / 2, d, 0 if sign > 0 else 90, 90 if sign > 0 else 180)

    for idx, item in enumerate(spec["equipment"], start=1):
        if item["type"] == "tank":
            x, y = sheet_xy(spec, item["x_m"], item["y_m"])
            r = item["radius_m"] * s
            circle_mm(x, y, r, width_px=2)
            text_mm(str(idx), x, y, font_small)
        else:
            cx, cy = sheet_xy(spec, item["x_m"], item["y_m"])
            rw = item["width_m"] * s
            rh = item["height_m"] * s
            rect_mm(cx - rw / 2, cy - rh / 2, rw, rh, width_px=2)
            text_mm(str(idx), cx, cy + rh / 2 + 2.2, font_tiny)

    draw_title_block_preview(draw, spec, ppm, height, font, font_small, font_tiny)
    image.save(out_path)
    image.save(pdf_path, "PDF", resolution=300)


def draw_equipment_table_preview(draw, spec, ppm, height, font_small, font_tiny):
    def mm_to_px(x: float, y: float) -> tuple[int, int]:
        return int(round(x * ppm)), int(round(height - y * ppm))

    def line_mm(x1, y1, x2, y2, width_px=1):
        draw.line([mm_to_px(x1, y1), mm_to_px(x2, y2)], fill="black", width=width_px)

    def rect_mm(x, y, w, h, width_px=1):
        x0, y0 = mm_to_px(x, y + h)
        x1, y1 = mm_to_px(x + w, y)
        draw.rectangle([x0, y0, x1, y1], outline="black", width=width_px)

    def text_mm(text, x, y, fnt=font_tiny, anchor="mm"):
        draw.text(mm_to_px(x, y), text, font=fnt, fill="black", anchor=anchor)

    rows = build_equipment_rows(spec)
    x, y = 284.0, 75.0
    row_h, header_h = 5.2, 7.0
    widths = [10.0, 36.0, 23.0, 40.0, 12.0]
    total_w = sum(widths)
    total_h = header_h + row_h * (len(rows) + 1)
    rect_mm(x, y, total_w, total_h, width_px=2)
    cursor = x
    for col_w in widths[:-1]:
        cursor += col_w
        line_mm(cursor, y, cursor, y + total_h)
    for idx in range(len(rows) + 2):
        yy = y + idx * row_h
        if yy <= y + total_h:
            line_mm(x, yy, x + total_w, yy)
    headers = ["序号", "设备名称", "型号", "尺寸(mm)", "台数"]
    cursor = x
    for header, col_w in zip(headers, widths):
        text_mm(header, cursor + col_w / 2, y + total_h - 4.2, font_small)
        cursor += col_w
    for ridx, row in enumerate(rows):
        cy = y + total_h - header_h - row_h * (ridx + 0.55)
        values = [str(row["seq"]), row["name"], row["model"], row["size"], str(row["count"])]
        cursor = x
        for value, col_w in zip(values, widths):
            text_mm(value, cursor + col_w / 2, cy, font_tiny)
            cursor += col_w


def draw_title_block_preview(draw, spec, ppm, height, font, font_small, font_tiny):
    def mm_to_px(x: float, y: float) -> tuple[int, int]:
        return int(round(x * ppm)), int(round(height - y * ppm))

    def line_mm(x1, y1, x2, y2, width_px=1):
        draw.line([mm_to_px(x1, y1), mm_to_px(x2, y2)], fill="black", width=width_px)

    def rect_mm(x, y, w, h, width_px=1):
        x0, y0 = mm_to_px(x, y + h)
        x1, y1 = mm_to_px(x + w, y)
        draw.rectangle([x0, y0, x1, y1], outline="black", width=width_px)

    def text_mm(text, x, y, fnt=font_tiny, anchor="mm"):
        draw.text(mm_to_px(x, y), text, font=fnt, fill="black", anchor=anchor)

    x, y, w, h = TITLE_BLOCK_X, TITLE_BLOCK_Y, TITLE_BLOCK_W, TITLE_BLOCK_H
    rect_mm(x, y, w, h, width_px=2)
    for yy in [y + 8, y + 16, y + 25, y + 34]:
        line_mm(x, yy, x + w, yy)
    for xx in [x + 18, x + 38, x + 65, x + 98, x + 128]:
        line_mm(xx, y, xx, y + 25)
    text_mm("内蒙古农业大学", x + w - 8, y + 39, font, anchor="rt")
    text_mm("日产18吨低糖低脂干噎酸奶工厂设计", x + w - 8, y + 30, font_small, anchor="rt")
    text_mm("生产车间工艺平面布置图", x + 67, y + 30, font, anchor="mm")
    text_mm("标记", x + 9, y + 20.5, font_tiny)
    text_mm("处数", x + 28, y + 20.5, font_tiny)
    text_mm("分区", x + 51, y + 20.5, font_tiny)
    text_mm("更改文件号", x + 81, y + 20.5, font_tiny)
    text_mm("签名", x + 113, y + 20.5, font_tiny)
    text_mm("年、月、日", x + 150, y + 20.5, font_tiny)
    text_mm("设计", x + 9, y + 11.5, font_tiny)
    text_mm("校对", x + 9, y + 4, font_tiny)
    text_mm("阶段标记", x + 80, y + 11.5, font_tiny)
    text_mm("重量", x + 113, y + 11.5, font_tiny)
    text_mm("比例", x + 141, y + 11.5, font_tiny)
    text_mm(spec["sheet"]["scale_text"], x + 143, y + 4, font_small)
    text_mm(spec["drawing_id"], x + 132, y + 20.5, font_small)


def write_svg(spec: dict[str, Any], path: Path):
    sheet = spec["sheet"]
    s = sheet["scale_mm_per_m"]
    ox, oy = sheet["drawing_origin_mm"]
    ww = spec["workshop"]["width_m"] * s
    wh = spec["workshop"]["height_m"] * s
    width = sheet["width_mm"]
    height = sheet["height_mm"]

    def yflip(y: float) -> float:
        return height - y

    def rect(x: float, y: float, w: float, h: float, cls="thin") -> str:
        return f'<rect class="{cls}" x="{x:.3f}" y="{yflip(y + h):.3f}" width="{w:.3f}" height="{h:.3f}" />'

    def line(x1: float, y1: float, x2: float, y2: float, cls="thin") -> str:
        return f'<line class="{cls}" x1="{x1:.3f}" y1="{yflip(y1):.3f}" x2="{x2:.3f}" y2="{yflip(y2):.3f}" />'

    def circle(cx: float, cy: float, r: float, cls="thin") -> str:
        return f'<circle class="{cls}" cx="{cx:.3f}" cy="{yflip(cy):.3f}" r="{r:.3f}" />'

    def text(label: str, x: float, y: float, size=3.0, cls="text", anchor="middle", angle: float = 0) -> str:
        if angle:
            return f'<text class="{cls}" transform="translate({x:.3f} {yflip(y):.3f}) rotate({-angle})" font-size="{size:.2f}" text-anchor="{anchor}" dominant-baseline="middle">{escape(label)}</text>'
        return f'<text class="{cls}" x="{x:.3f}" y="{yflip(y):.3f}" font-size="{size:.2f}" text-anchor="{anchor}">{escape(label)}</text>'

    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}mm" height="{height}mm" viewBox="0 0 {width} {height}">',
        "<style>",
        ".thin{fill:none;stroke:#000;stroke-width:0.22}.wall{fill:none;stroke:#000;stroke-width:0.58}.grid{fill:none;stroke:#777;stroke-width:0.13;stroke-dasharray:2,1}.dim{fill:none;stroke:#000;stroke-width:0.18}.text{font-family:SimHei,SimSun,sans-serif;fill:#000}.title{font-family:SimHei,SimSun,sans-serif;font-weight:bold;fill:#000}",
        "</style>",
        rect(0, 0, width, height, "wall"),
        rect(10, 8, width - 20, height - 16, "thin"),
        text(APPENDIX_TITLE, 20, height - 8, 3.0, "title", "start"),
        rect(ox, oy, ww, wh, "wall"),
        rect(ox + 1.2, oy + 1.2, ww - 2.4, wh - 2.4, "thin"),
    ]
    note_lines = [
        "外墙厚：500mm",
        "内墙厚：240mm",
        "单开门：宽900mm",
        "双开门：宽1800mm",
    ]
    for idx, note_line in enumerate(note_lines):
        parts.append(text(note_line, 378, height - 12 - idx * 5.2, 2.2, "text", "end"))
    for room in spec["rooms"]:
        x = ox + room["x_m"] * s
        y = oy + room["y_m"] * s
        rw = room["width_m"] * s
        rh = room["height_m"] * s
        parts.append(rect(x, y, rw, rh, "thin"))
        labels = split_label(room["name"])
        for idx, label in enumerate(labels):
            yy = y + rh / 2 + (len(labels) - idx - 1) * 3.3 - 2.0
            parts.append(text(label, x + rw / 2, yy, 2.3))
    for label, x_m in zip(spec["workshop"]["axis_x"]["labels"], spec["workshop"]["axis_x"]["positions_m"]):
        x = ox + x_m * s
        for y in (oy - AXIS_BUBBLE_OFFSET, oy + wh + AXIS_BUBBLE_OFFSET):
            parts.append(circle(x, y, AXIS_BUBBLE_RADIUS))
            parts.append(text(label, x, y, AXIS_TEXT_SIZE))
    for label, y_m in zip(spec["workshop"]["axis_y"]["labels"], spec["workshop"]["axis_y"]["positions_m"]):
        y = oy + y_m * s
        for x in (ox - AXIS_BUBBLE_OFFSET, ox + ww + AXIS_BUBBLE_OFFSET):
            parts.append(circle(x, y, AXIS_BUBBLE_RADIUS))
            parts.append(text(label, x, y, AXIS_TEXT_SIZE))
    for idx, item in enumerate(spec["equipment"], start=1):
        if item["type"] == "tank":
            x, y = sheet_xy(spec, item["x_m"], item["y_m"])
            parts.append(circle(x, y, item["radius_m"] * s))
            parts.append(text(str(idx), x, y, 2.4))
        else:
            cx, cy = sheet_xy(spec, item["x_m"], item["y_m"])
            rw = item["width_m"] * s
            rh = item["height_m"] * s
            parts.append(rect(cx - rw / 2, cy - rh / 2, rw, rh))
            parts.append(text(str(idx), cx, cy + rh / 2 + 2.2, 2.0))
    append_svg_dimensions(parts, spec, ox, oy, ww, wh, s, text, line)
    append_svg_title(parts, spec, text, line, rect)
    parts.append("</svg>")
    path.write_text("\n".join(parts), encoding="utf-8")


def append_svg_dimensions(parts, spec, ox, oy, ww, wh, s, text_fn, line_fn):
    positions_x = spec["workshop"]["axis_x"]["positions_m"]
    for dim_y, direction, ext_y0 in ((oy + wh + DIM_LINE_OFFSET, 1, oy + wh), (oy - DIM_LINE_OFFSET, -1, oy)):
        parts.append(line_fn(ox, dim_y, ox + ww, dim_y, "dim"))
        for x_m in positions_x:
            x = ox + x_m * s
            parts.append(line_fn(x, dim_y - 2.5, x, dim_y + 2.5, "dim"))
            parts.append(line_fn(x, ext_y0, x, dim_y, "dim"))
        for idx in range(len(positions_x) - 1):
            x1 = ox + positions_x[idx] * s
            x2 = ox + positions_x[idx + 1] * s
            parts.append(text_fn(str(int((positions_x[idx + 1] - positions_x[idx]) * 1000)), (x1 + x2) / 2, dim_y + direction * 4, DIM_TOTAL_TEXT_SIZE - 0.4))
        parts.append(text_fn("70000", ox + ww / 2, dim_y + direction * 9, DIM_TOTAL_TEXT_SIZE))
    positions_y = spec["workshop"]["axis_y"]["positions_m"]
    for dim_x, direction, angle, ext_x0 in ((ox - DIM_LINE_OFFSET, -1, 90, ox), (ox + ww + DIM_LINE_OFFSET, -0.55, -90, ox + ww)):
        parts.append(line_fn(dim_x, oy, dim_x, oy + wh, "dim"))
        for y_m in positions_y:
            y = oy + y_m * s
            parts.append(line_fn(dim_x - 2.5, y, dim_x + 2.5, y, "dim"))
            parts.append(line_fn(ext_x0, y, dim_x, y, "dim"))
        for idx in range(len(positions_y) - 1):
            y1 = oy + positions_y[idx] * s
            y2 = oy + positions_y[idx + 1] * s
            parts.append(text_fn(str(int((positions_y[idx + 1] - positions_y[idx]) * 1000)), dim_x + direction * 6, (y1 + y2) / 2, DIM_TOTAL_TEXT_SIZE - 0.4, "text", "middle", angle))
        parts.append(text_fn("40000", dim_x + direction * 12, oy + wh / 2, DIM_TOTAL_TEXT_SIZE, "text", "middle", angle))


def append_svg_table(parts, spec, text_fn, line_fn, rect_fn):
    rows = build_equipment_rows(spec)
    x, y = 284.0, 75.0
    row_h, header_h = 5.2, 7.0
    widths = [10.0, 36.0, 23.0, 40.0, 12.0]
    total_w = sum(widths)
    total_h = header_h + row_h * (len(rows) + 1)
    parts.append(rect_fn(x, y, total_w, total_h))
    cursor = x
    for col_w in widths[:-1]:
        cursor += col_w
        parts.append(line_fn(cursor, y, cursor, y + total_h))
    for idx in range(len(rows) + 2):
        yy = y + idx * row_h
        if yy <= y + total_h:
            parts.append(line_fn(x, yy, x + total_w, yy))
    headers = ["序号", "设备名称", "型号", "尺寸(mm)", "台数"]
    cursor = x
    for header, col_w in zip(headers, widths):
        parts.append(text_fn(header, cursor + col_w / 2, y + total_h - 4.2, 2.3, "title"))
        cursor += col_w
    for ridx, row in enumerate(rows):
        cy = y + total_h - header_h - row_h * (ridx + 0.55)
        values = [str(row["seq"]), row["name"], row["model"], row["size"], str(row["count"])]
        cursor = x
        for value, col_w in zip(values, widths):
            parts.append(text_fn(value, cursor + col_w / 2, cy, 1.8))
            cursor += col_w


def append_svg_title(parts, spec, text_fn, line_fn, rect_fn):
    x, y, w, h = TITLE_BLOCK_X, TITLE_BLOCK_Y, TITLE_BLOCK_W, TITLE_BLOCK_H
    parts.append(rect_fn(x, y, w, h))
    for yy in [y + 8, y + 16, y + 25, y + 34]:
        parts.append(line_fn(x, yy, x + w, yy))
    for xx in [x + 18, x + 38, x + 65, x + 98, x + 128]:
        parts.append(line_fn(xx, y, xx, y + 25))
    parts.append(text_fn("内蒙古农业大学", x + w - 8, y + 39, TITLE_SCHOOL_SIZE, "title", "end"))
    parts.append(text_fn("日产18吨低糖低脂干噎酸奶工厂设计", x + w - 8, y + 30, TITLE_PROJECT_SIZE, "text", "end"))
    parts.append(text_fn("生产车间工艺平面布置图", x + 67, y + 30, TITLE_DRAWING_SIZE, "title"))
    parts.append(text_fn(spec["sheet"]["scale_text"], x + 143, y + 4, TITLE_VALUE_SIZE))
    parts.append(text_fn(spec["drawing_id"], x + 132, y + 20.5, TITLE_VALUE_SIZE))


def main():
    parser = argparse.ArgumentParser(description="Build v20 left-focus FreeCAD workshop layout outputs without room hatch lines or internal grid lines.")
    parser.add_argument("--spec", type=Path, default=DEFAULT_SPEC)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    build(args.spec, args.out)


if __name__ == "__main__":
    main()
