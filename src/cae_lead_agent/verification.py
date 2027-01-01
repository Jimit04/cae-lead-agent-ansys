"""Deterministic Verification & Validation (V&V) audit checks (`STRICT_REAL_SOLVE`)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from cae_lead_agent.models import (
    TrustStatus,
    VerificationCheck,
    VerificationCriteria,
    VerificationReport,
)

MAPDL_ERROR_PATTERN = re.compile(r"\*\*\*\s*ERROR\s*\*\*\*")
MAPDL_WARNING_PATTERN = re.compile(r"\*\*\*\s*WARNING\s*\*\*\*")


def scan_mapdl_log(log_path: Path) -> dict[str, Any]:
    """Parse real MAPDL `.out`/`.err` text logs for error/warning markers."""
    if not log_path.is_file():
        return {"exists": False, "errors": [], "warnings": []}
    text = log_path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    errors = [line.strip() for line in lines if MAPDL_ERROR_PATTERN.search(line)]
    warnings = [line.strip() for line in lines if MAPDL_WARNING_PATTERN.search(line)]
    return {"exists": True, "errors": errors[:25], "warnings": warnings[:25], "line_count": len(lines)}


def run_vv_audit(
    criteria: VerificationCriteria,
    metrics: dict[str, Any] | None = None,
    solver_log_path: Path | None = None,
    has_real_solve: bool = False,
) -> VerificationReport:
    """Evaluate solver-agnostic `fea_trust` checks strictly from real metrics/logs."""
    data = metrics or {}
    checks: list[VerificationCheck] = []

    if not has_real_solve:
        return VerificationReport(
            trust_status=TrustStatus.NOT_RUN,
            strict_real_solve=True,
            checks=[
                VerificationCheck(
                    name="real_solve_executed",
                    passed=False,
                    severity="info",
                    measured="not_run",
                    threshold="real solver exit_code == 0",
                    message=(
                        "No live ANSYS solve was executed (dry-run or pre-solve stage). "
                        "Results are intentionally NOT fabricated."
                    ),
                )
            ],
            summary="V&V audit deferred: no real solver output available yet.",
        )

    # 1. Clean solver exit
    exit_code = data.get("solver_exit_code")
    if criteria.require_clean_solver_exit:
        passed = exit_code == 0
        checks.append(
            VerificationCheck(
                name="solver_exit_code",
                passed=passed,
                severity="blocker",
                measured=str(exit_code),
                threshold="0",
                message="Clean solver termination." if passed else "Solver did not exit cleanly.",
            )
        )

    # 2. MAPDL log scan if supplied
    if solver_log_path is not None:
        log_info = scan_mapdl_log(solver_log_path)
        if log_info["exists"]:
            err_count = len(log_info["errors"])
            checks.append(
                VerificationCheck(
                    name="mapdl_log_errors",
                    passed=err_count == 0,
                    severity="blocker",
                    measured=f"{err_count} errors",
                    threshold="0 errors",
                    message="No *** ERROR *** lines found." if err_count == 0 else log_info["errors"][0],
                )
            )
            warn_count = len(log_info["warnings"])
            if warn_count > 0:
                checks.append(
                    VerificationCheck(
                        name="mapdl_log_warnings",
                        passed=True,
                        severity="warning",
                        measured=f"{warn_count} warnings",
                        threshold="review warnings",
                        message=log_info["warnings"][0],
                    )
                )

    # 3. Reaction-force equilibrium check
    applied_force = data.get("applied_force_n")
    reaction_force = data.get("reaction_force_n")
    if criteria.require_equilibrium_check and applied_force is not None and reaction_force is not None:
        denom = max(abs(float(applied_force)), 1e-12)
        err_pct = abs(abs(float(reaction_force)) - abs(float(applied_force))) / denom * 100.0
        passed = err_pct <= criteria.max_reaction_error_pct
        checks.append(
            VerificationCheck(
                name="reaction_force_equilibrium",
                passed=passed,
                severity="blocker",
                measured=f"{err_pct:.4f}%",
                threshold=f"<= {criteria.max_reaction_error_pct:.3f}%",
                message=(
                    "Reaction force balances applied load."
                    if passed
                    else "Force equilibrium mismatch — inspect BCs, contacts, or rigid-body modes."
                ),
            )
        )

    # 4. Mesh quality checks
    max_skew = data.get("max_skewness")
    if max_skew is not None:
        passed = float(max_skew) <= criteria.max_skewness
        checks.append(
            VerificationCheck(
                name="mesh_max_skewness",
                passed=passed,
                severity="warning",
                measured=f"{float(max_skew):.3f}",
                threshold=f"<= {criteria.max_skewness:.3f}",
                message="Skewness within limit." if passed else "High element skewness — refine or repair mesh.",
            )
        )

    min_ortho = data.get("min_orthogonal_quality")
    if min_ortho is not None:
        passed = float(min_ortho) >= criteria.min_orthogonal_quality
        checks.append(
            VerificationCheck(
                name="mesh_min_orthogonal_quality",
                passed=passed,
                severity="warning",
                measured=f"{float(min_ortho):.3f}",
                threshold=f">= {criteria.min_orthogonal_quality:.3f}",
                message="Orthogonal quality within limit." if passed else "Low orthogonal quality — inspect worst elements.",
            )
        )

    # 5. Factor of Safety check (explicit or computed from yield / max_seqv_mpa)
    fos = data.get("factor_of_safety")
    if fos is None and criteria.yield_strength_mpa and data.get("max_seqv_mpa"):
        seqv = float(data["max_seqv_mpa"])
        if seqv > 0.0:
            fos = float(criteria.yield_strength_mpa) / seqv
    if fos is not None:
        fos_val = float(fos)
        passed = fos_val >= criteria.min_factor_of_safety
        severity = "blocker" if fos_val < 1.0 else "warning"
        checks.append(
            VerificationCheck(
                name="factor_of_safety",
                passed=passed,
                severity=severity,
                measured=f"{fos_val:.2f}",
                threshold=f">= {criteria.min_factor_of_safety:.2f}",
                message=(
                    "Minimum Factor of Safety target satisfied."
                    if passed
                    else ("Structural yield/failure (FoS < 1.0)!" if fos_val < 1.0 else "FoS below target — review stress concentration.")
                ),
            )
        )

    has_blocker_failure = any(not c.passed and c.severity == "blocker" for c in checks)
    has_warning = any(not c.passed and c.severity == "warning" for c in checks)

    if has_blocker_failure:
        trust = TrustStatus.UNTRUSTED
        summary = "V&V FAILED: one or more blocker checks failed."
    elif has_warning:
        trust = TrustStatus.WARNING
        summary = "V&V WARNING: solver checks passed, but warnings require engineering review."
    else:
        trust = TrustStatus.TRUSTED
        summary = f"V&V PASSED: all {len(checks)} checks satisfied."

    return VerificationReport(
        trust_status=trust,
        strict_real_solve=True,
        checks=checks,
        summary=summary,
    )
