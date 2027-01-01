---
name: ansys-fea-structural-thermal
description: >-
  Sets up, validates, and runs gated structural and thermal FEA in ANSYS 2026 R1
  using `ansys-mechanical-mcp` and `ansys-mapdl-mcp`. Use for Mechanical/MAPDL
  meshing, material assignment, boundary conditions, script checks, gated solves,
  and solver log inspection.
---

# ANSYS Structural & Thermal FEA (`ansys-mechanical-mcp` / `ansys-mapdl-mcp`)

## Mechanical MCP Workflow (Preferred for Workbench/CAD Assemblies)

1. `check_mechanical_installed` & `check_mechanical_status` — verify binary & session state.
2. `list_mechanical_instances` -> `connect_to_mechanical` (if attaching to open session) or `launch_mechanical` (isolated batch run).
3. `open_project` — load working copy `.mechdb` only.
4. `get_model_info` & `find_objects` — inspect bodies, materials, contacts, mesh, and Named Selections.
5. `describe_api` & `check_script` — validate IronPython API names before executing scripts.
6. `preview_property_change` -> inspect diff -> `apply_property_change` (or `run_python_script`).
7. **Approval gate (`solver_launch`)** before calling `solve_analysis`.
8. `get_mechanical_logs`, `get_results_summary`, `screenshot`, and `export_results`.

## MAPDL MCP Workflow (Preferred for Direct APDL / Classic Decks)

1. `check_mapdl_installed` & `check_mapdl_status`.
2. `launch_mapdl_session` or `connect_to_mapdl`.
3. `upload_file` (working copy `.cdb`/`.inp`) -> `run_mapdl_command` / `run_multiple_mapdl_commands`.
4. **Approval gate (`solver_launch`)** before `SOLVE`.
5. `open_results`, `custom_plot`, `screenshot`, and `download_file`.
