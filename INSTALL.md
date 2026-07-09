# Install

## Requirements

- Python 3.10+
- FreeCAD installed locally if you want to run the build scripts
- A project directory that follows the expected input/output structure

## Recommended Setup

1. Clone this repository.
2. Read the selected profile under `profiles/`.
3. Copy the relevant templates into your own project.
4. Adjust the spec JSON for your project.
5. Run the profile runner from the repository root.

## Example Command

```powershell
python .\core\scripts\run_profile_from_project_root.py --project-root "D:\\your-project" --profile v20
```

## Expected Project Side Inputs

At minimum, the project root should contain:

- your structured drawing spec
- reference style spec
- an output directory for generated artifacts

## Notes

- This repository is a workflow skeleton, not a plug-and-play GUI app.
- You are expected to adapt the spec and profile for each job.
