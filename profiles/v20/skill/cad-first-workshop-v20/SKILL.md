---
name: cad-first-workshop-v20
description: Use when reproducing or modifying the v20-style CAD-first workshop drawing workflow in this repository. Covers no hatch, no internal grid lines, external dimensions only, tighter axis bubbles, FreeCAD build/validate, and progress/log updates.
---

# CAD-first Workshop v20

Use this skill when the user wants the v20 stable drawing style or a close variant.

## Core rules

- Keep the spec as the source of truth.
- Do not draw hatch lines.
- Do not draw internal cross-grid lines through the workshop area.
- Keep dimensions outside the workshop boundary.
- Keep axis bubbles close to the workshop, relative to the previous version.
- Preserve `FCStd`, `DXF`, `SVG`, `PNG/PDF`, build report, and validation report.

## Workflow

1. Read the project `workshop_layout_spec.json` and `reference_style_spec.json`.
2. Build with the FreeCAD script for v20.
3. Validate the outputs.
4. Check the preview image for residual clutter.
5. Update project `进度.md` and `日志.md`.

## When to use MCP

Only if the user later wants persistent automation or external-system coupling. For this workflow, file-based spec + FreeCAD + validator is the stable path.
