---
name: ansys-post-vv
description: >-
  Post-processes ANSYS 2026 R1 `.rst`/`.rth` result files with `ansys-dpf-core`,
  `ansys-dpf-post`, and `pyvista`, and executes strict V&V equilibrium, mesh,
  solver-log, and Factor of Safety audits. Use after any solve or when reviewing
  FEA result trustworthiness.
---

# Post-Processing & Verification/Validation (`DPF-Core` / `STRICT_REAL_SOLVE`)

## Required Checks (`fea_trust`)

1. **Solver Exit & Logs**: Verify clean exit code (`0`) and zero `*** ERROR ***` lines in MAPDL `.out`/`.err` logs (use `cae_lead_agent.verification.scan_mapdl_log`). Review all warnings.
2. **Reaction-Force Equilibrium**: Compare total reaction force (`model.results.reaction_force.eval()`) against applied load; require error `<= 1.0%` unless workflow specifies otherwise.
3. **Mesh Quality**: Check maximum skewness (`<= 0.90`) and minimum orthogonal quality (`>= 0.15`), especially at high-stress regions and fillets.
4. **Factor of Safety**: Compute `FoS = yield_strength_mpa / max_seqv_mpa` (checking for singularities at point loads / sharp corners). Flag `FoS < 1.0` as a blocker.
5. **Honest Reporting**: If no real solve ran, report `trust_status = not_run`. Never fabricate or interpolate missing metrics.
