"""Tests for strict V&V audits, MAPDL log scanning, and Markdown/JSON report generation."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from cae_lead_agent.models import (
    RunState,
    TrustStatus,
    VerificationCriteria,
    WorkflowSpec,
)
from cae_lead_agent.reporting import write_run_reports
from cae_lead_agent.verification import run_vv_audit, scan_mapdl_log


class TestVerificationAndReport(unittest.TestCase):
    def test_not_run_does_not_fabricate(self) -> None:
        criteria = VerificationCriteria()
        rep = run_vv_audit(criteria, metrics=None, has_real_solve=False)
        self.assertEqual(rep.trust_status, TrustStatus.NOT_RUN)
        self.assertTrue(rep.strict_real_solve)

    def test_trusted_solve_audit(self) -> None:
        criteria = VerificationCriteria(min_factor_of_safety=1.5, yield_strength_mpa=250.0)
        rep = run_vv_audit(
            criteria,
            metrics={
                "solver_exit_code": 0,
                "applied_force_n": 1000.0,
                "reaction_force_n": -998.5,
                "max_skewness": 0.65,
                "min_orthogonal_quality": 0.42,
                "max_seqv_mpa": 125.0,
            },
            has_real_solve=True,
        )
        self.assertEqual(rep.trust_status, TrustStatus.TRUSTED)
        self.assertTrue(rep.passed)

    def test_untrusted_on_equilibrium_and_fos_failure(self) -> None:
        criteria = VerificationCriteria(min_factor_of_safety=1.5, yield_strength_mpa=250.0)
        rep = run_vv_audit(
            criteria,
            metrics={
                "solver_exit_code": 0,
                "applied_force_n": 1000.0,
                "reaction_force_n": -850.0,
                "max_seqv_mpa": 300.0,
            },
            has_real_solve=True,
        )
        self.assertEqual(rep.trust_status, TrustStatus.UNTRUSTED)
        self.assertFalse(rep.passed)

    def test_mapdl_log_scanner_and_report_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            log_file = tmp_path / "solve.out"
            log_file.write_text(
                "ALL SOLUTION ITEMS WRITTEN\n*** WARNING *** Minor element distortion\n*** ERROR *** Solver pivot zero\n",
                encoding="utf-8",
            )
            scanned = scan_mapdl_log(log_file)
            self.assertEqual(len(scanned["errors"]), 1)
            self.assertEqual(len(scanned["warnings"]), 1)

            rep = run_vv_audit(
                VerificationCriteria(),
                metrics={"solver_exit_code": 0},
                solver_log_path=log_file,
                has_real_solve=True,
            )
            self.assertEqual(rep.trust_status, TrustStatus.UNTRUSTED)

            spec = WorkflowSpec(name="report_test", stages=[])
            state = RunState(
                run_id="test_001",
                workflow_name="report_test",
                run_dir=str(tmp_path),
                approval_policy="gated",
                verification=rep,
            )
            md_path, json_path = write_run_reports(state, spec)
            self.assertTrue(md_path.is_file())
            self.assertTrue(json_path.is_file())
            self.assertIn("untrusted", md_path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
