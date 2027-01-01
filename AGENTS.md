# ANSYS 2026 R1 CAE Lead Agent Workspace Rules

- **Environment**:
  - ANSYS 2026 R1 is installed at `D:\ANSYS Inc\v261` (`AWP_ROOT261`).
  - Installed components verified on disk: MAPDL (`ansys/bin/winx64/MAPDL.exe`), Mechanical (`aisol/bin/winx64/AnsysWBU.exe`), Workbench (`Framework/bin/Win64/RunWB2.exe`), SpaceClaim (`scdm/SpaceClaim.exe`), Geometry Core Service (`GeometryService/Presentation.ApiServerCoreService.exe`), DPF (`dpf/bin/winx64/Ans.Dpf.Grpc.bat`), optiSLang (`optiSLang/optislang.exe`), ACP (`ACP/ACP.exe`), Motion (`Motion/`), and System Coupling (`SystemCoupling/bin/systemcoupling.bat`).
  - Note: Fluent/CFX are not installed in `D:\ANSYS Inc\v261`.
  - Virtual environment: `.venv\Scripts\python.exe` with `ansys-geometry-mcp`, `ansys-mechanical-mcp`, `ansys-mapdl-mcp`, `pyansys==2026.1.3`, `ansys-dpf-core`, `ansys-dpf-post`, `ansys-optislang-core`, `ansys-workbench-core`, `ansys-acp-core`, `ansys-systemcoupling-core`, and `pyvista`.

- **Safety & Gated Approvals (Mandatory)**:
  - Operate on isolated working copies inside `runs/<run_id>/inputs/`. Never overwrite source CAD or `.wbpj`/`.mechdb` projects.
  - Pause for explicit user approval before: `destructive_geometry_edit`, `project_overwrite`, `solver_launch`, `parametric_sweep_launch`, or `system_coupling_launch`.
  - Never kill running ANSYS GUI sessions or launch duplicate copies of open projects.
  - Note on `pyansys-geometry-mcp`: it launches `GeometryService` immediately on startup unless `--connect-to-existing-service` is provided. Use `ansys-mechanical` and `ansys-mapdl` for lightweight startup probes.

- **Strict Real Solve & V&V**:
  - Never fabricate stress, displacement, temperature, convergence, or Factor of Safety numbers.
  - Always report real solver exit codes, log error scans (`*** ERROR ***`), reaction-force equilibrium error (target `<= 1.0%`), mesh quality (skewness `<= 0.90`, orthogonal quality `>= 0.15`), and FoS against the workflow target.
  - Use the workspace skills in `.agents/skills/` for domain-specific procedures.

- **Python / CLI**:
  - Always invoke Python through `.venv\Scripts\python.exe` (never bare `python` on Windows).
  - Never hardcode API keys or license tokens in code or commits; keep secrets in `.env` (gitignored).
