---
name: cae-lead-orchestrator
description: >-
  Orchestrates end-to-end ANSYS 2026 R1 multi-domain CAE workflows as the CAE Lead
  Agent, routing tasks across geometry, structural/thermal FEA, DPF post-processing
  V&V, and optimization/multiphysics while enforcing working-copy isolation and gated
  human approvals. Use when planning, running, or resuming CAE workflows in this repo.
---

# CAE Lead Orchestrator (`ANSYS 2026 R1`)

## Workflow

1. **Audit Environment**: Run `.venv\Scripts\cae-lead.exe doctor` (or `.venv\Scripts\python.exe -m cae_lead_agent.cli doctor`) to verify `D:\ANSYS Inc\v261` binaries, `.venv` MCP executables, and license reachability.
2. **Validate MCP Servers (non-destructive)**: Run `cae-lead mcp-probe --server all-safe` to test `ansys-mechanical` and `ansys-mapdl` stdio handshakes without launching licensed solvers.
3. **Plan Before Execution**: Run `cae-lead plan workflows/examples/<workflow>.yaml` and review gates (`destructive_geometry_edit`, `project_overwrite`, `solver_launch`, `parametric_sweep_launch`, `system_coupling_launch`).
4. **Delegate by Domain**:
   - Geometry cleanup & Named Selections -> activate `ansys-geometry-prep`
   - Mechanical / MAPDL setup & gated solve -> activate `ansys-fea-structural-thermal`
   - Result extraction & V&V (`fea_trust`) -> activate `ansys-post-vv`
   - optiSLang DoE / Workbench / ACP / Motion / System Coupling -> activate `ansys-opt-multiphysics`
5. **Run & Resume**:
   - Dry-run (script generation + plan): `cae-lead run <workflow.yaml>`
   - Live non-interactive (pauses at gates): `cae-lead run <workflow.yaml> --live --non-interactive`
   - Resume after review: `cae-lead resume <run_dir> --approve-stage`
6. **Review Dossier**: Inspect `<run_dir>/reports/cae_report.md` and confirm V&V `trust_status` before claiming completion.
