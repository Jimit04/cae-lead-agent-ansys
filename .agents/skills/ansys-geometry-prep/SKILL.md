---
name: ansys-geometry-prep
description: >-
  Prepares, inspects, repairs, and tags CAD geometry for ANSYS 2026 R1 using
  PyAnsys Geometry (`ansys-geometry-mcp`), Geometry Core Service, or SpaceClaim.
  Use when importing STEP/SCDOC files, repairing topology, running booleans, or
  creating Named Selections for FEA.
---

# ANSYS Geometry Prep & Repair (`ansys-geometry-mcp`)

## Key Facts

- Installed backend: `D:\ANSYS Inc\v261\GeometryService\Presentation.ApiServerCoreService.exe` and `D:\ANSYS Inc\v261\scdm\SpaceClaim.exe`.
- MCP server: `pyansys-geometry-mcp.exe --transport stdio --mode core_service`.
- **Important**: `pyansys-geometry-mcp` starts `GeometryService` immediately on startup unless `--connect-to-existing-service` is passed.

## Verified MCP Tool Sequence

1. `get_backend_status` — confirm live GeometryService connection.
2. `file_operation` — open the **working copy** inside `runs/<run_id>/inputs/`, never the source file.
3. `inspect_geometry` — detect gaps, slivers, non-manifold edges, or bad faces.
4. **Approval gate (`destructive_geometry_edit`)** before `repair_geometry` or `boolean_operation`.
5. `list_entities` -> `create_selection_builder` / `select_entities` / `filter_entities` -> `create_named_selection` (tag `FixedSupport`, `LoadFace`, contact regions, etc.).
6. `visualize` + `read_image_in_base64` — visually inspect repaired geometry and Named Selections before handing off to FEA.
7. `get_session_script` — save reproducible PyAnsys Geometry Python script to `runs/<run_id>/scripts/`.

## Verified Gotchas (ANSYS 2026 R1 `CORE_WINDOWS`)

- **Export formats**: `.scdocx` and `.x_t` (`parasolid_text`) export cleanly. `.step` throws `NotImplemented` and `.iges` is unsupported for export on `CORE_WINDOWS` GeometryService.
- **Named Selection handoff**: Verify `Model.NamedSelections is not None` after importing `.scdocx` into Mechanical; recreate Named Selections by face centroid/topology if empty.
- **Pint Quantities in `run_python`**: Bounding-box coordinates are Pint `Quantity` objects — convert via `float(val.to("m").magnitude)` before comparing against Python floats.
