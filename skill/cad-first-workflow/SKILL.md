---
name: cad-first-workflow
description: Use when handling Word, reference images, and client edits that must become stable CAD-style engineering drawings through this workflow repository.
---

# CAD-first Workflow

Use this package when the task is a real engineering drawing workflow:

- AI extracts and整理约束
- FreeCAD generates the final drawing
- validate checks the output
- `profiles/v20` is the default verified profile

Recommended entry:

```powershell
python .\core\scripts\run_profile_from_project_root.py --project-root "<project-root>" --profile v20
```
