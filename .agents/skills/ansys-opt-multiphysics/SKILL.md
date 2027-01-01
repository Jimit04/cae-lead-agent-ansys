---
name: ansys-opt-multiphysics
description: >-
  Configures ANSYS 2026 R1 optimization/DoE (optiSLang), Workbench parametric
  studies, ACP composite layups, Motion dynamics, and System Coupling multiphysics
  workflows. Use when automating design sweeps, robustness studies, or coupled
  simulations.
---

# Optimization, DoE & Multiphysics (`ANSYS 2026 R1`)

## Installed Tools (`D:\ANSYS Inc\v261`)

- **optiSLang**: `optiSLang\optislang.exe`, `optiSLang\optislang-python.cmd` (`ansys-optislang-core`)
- **Workbench**: `Framework\bin\Win64\RunWB2.exe` (`ansys-workbench-core`)
- **ACP (Composites)**: `ACP\ACP.exe`, `ACP\acp_grpcserver.exe` (`ansys-acp-core`)
- **System Coupling**: `SystemCoupling\bin\systemcoupling.bat` (`ansys-systemcoupling-core`)
- **Motion**: `Motion\` (`ansys.motion` if configured)

## Procedure

1. Validate a **single baseline design point** end-to-end with `ansys-fea-structural-thermal` + `ansys-post-vv` before attempting sweeps.
2. Confirm parameter ranges, failure constraints, and expected compute/license cost.
3. **Approval gates**: require `parametric_sweep_launch` before optiSLang/Workbench DoE sweeps, and `system_coupling_launch` before coupled runs.
4. Store all candidate outputs inside `runs/<run_id>/artifacts/` and re-audit the winning candidate via `ansys-post-vv`.
