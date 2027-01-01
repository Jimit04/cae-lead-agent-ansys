"""Tests for isolated working-copy workspace management and human-in-the-loop gates."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from cae_lead_agent.config import AgentSettings
from cae_lead_agent.gates import GateController
from cae_lead_agent.models import WorkflowSpec, WorkflowStageSpec
from cae_lead_agent.workspace import init_run_workspace, list_runs, load_run_state


class TestGatesAndWorkspace(unittest.TestCase):
    def test_working_copy_preserves_source(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            src = tmp_path / "bracket.stp"
            src.write_text("ISO-10303-21; dummy test file", encoding="utf-8")

            settings = AgentSettings(repo_root=tmp_path, workspace_runs_dir=tmp_path / "runs")
            spec = WorkflowSpec(name="wc_test", source_files=[str(src)], stages=[])
            state = init_run_workspace(settings, spec, dry_run=True)

            self.assertIn(str(src), state.working_copies)
            wc = Path(state.working_copies[str(src)])
            self.assertTrue(wc.is_file())
            self.assertNotEqual(wc.resolve(), src.resolve())
            self.assertEqual(wc.read_text(encoding="utf-8"), src.read_text(encoding="utf-8"))

            loaded = load_run_state(Path(state.run_dir))
            self.assertEqual(loaded.run_id, state.run_id)
            self.assertEqual(len(list_runs(settings)), 1)

    def test_gate_policies(self) -> None:
        stage = WorkflowStageSpec(
            id="solve",
            title="Solve",
            domain="structural_thermal",
            requires_gate="solver_launch",
        )

        # Dry-run auto-passes safely
        dry_dec = GateController(policy="gated").evaluate(stage, dry_run=True)
        self.assertIsNotNone(dry_dec)
        self.assertTrue(dry_dec.approved)

        # Advisory blocks live solver
        adv_dec = GateController(policy="advisory").evaluate(stage, dry_run=False)
        self.assertIsNotNone(adv_dec)
        self.assertFalse(adv_dec.approved)

        # Gated non-interactive pauses
        ni_dec = GateController(policy="gated", non_interactive=True).evaluate(stage, dry_run=False)
        self.assertIsNotNone(ni_dec)
        self.assertFalse(ni_dec.approved)

        # Pre-approved action passes
        pre_dec = GateController(
            policy="gated",
            auto_approve_actions={"solver_launch"},
            non_interactive=True,
        ).evaluate(stage, dry_run=False)
        self.assertIsNotNone(pre_dec)
        self.assertTrue(pre_dec.approved)

        # Autonomous working copy approves automatically
        auto_dec = GateController(policy="autonomous_working_copy").evaluate(stage, dry_run=False)
        self.assertIsNotNone(auto_dec)
        self.assertTrue(auto_dec.approved)


if __name__ == "__main__":
    unittest.main()
