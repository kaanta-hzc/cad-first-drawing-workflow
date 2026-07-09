# CAD-First Drawing Workflow

A reusable workflow skeleton for CAD-style engineering drawing delivery.

This repository is designed for jobs where the client gives Word files, reference images, screenshots, or revision notes, and the final output must be a reviewable engineering drawing rather than a purely decorative image.

## What This Repository Includes

- `core/`: common entry points and workflow runners
- `profiles/`: versioned drawing profiles
- `examples/`: public-safe preview examples
- `checklists/`: acceptance checklists
- `templates/`: canonical spec templates
- `skill/`: optional agent skill scaffolding
- `mcp/`: optional MCP packaging notes

## Current Default Profile

The default reusable profile is `profiles/v20`.
It preserves a stable set of drawing constraints:

- no hatch lines inside workshop rooms
- no internal full-span grid lines through the workshop area
- keep dimensions outside the main boundary
- keep axis bubbles tighter to the main geometry
- preserve `FCStd + DXF + SVG + PNG/PDF + build report + validation`

## Quick Start

```powershell
python .\core\scripts\run_profile_from_project_root.py --project-root "<project-root>" --profile v20
```

## Workflow Rules

1. AI organizes materials and constraints first; it does not decide final drawing details by intuition.
2. FreeCAD is the final drawing engine.
3. Validation comes before delivery.

## Public Boundary

This public repository contains only workflow skeletons, templates, and safe examples.
It does not include private client source materials or non-desensitized delivery files.

## More

- See [INSTALL.md](./INSTALL.md) for setup guidance.
- See [EXAMPLES.md](./EXAMPLES.md) for example usage.
