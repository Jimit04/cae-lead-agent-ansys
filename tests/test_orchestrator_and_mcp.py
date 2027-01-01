"""End-to-end tests for CAEOrchestrator dry-run, pause/resume gates, and MCP registry."""

from __future__ import annotations

import asyncio
import tempfile
import unittest
from pathlib import Path

from cae_lead_agent.config import AgentSettings
from cae_lead_agent.mcp_registry import build_default_registry
from cae_lead_agent.models import StageStatus, TrustStatus, WorkflowSpec, WorkflowStageSpec
from cae_lead_agent.orchestrator import CAEOrchestrator


class TestOrchestratorAndMCP(unittest.TestCase):
    def test_dry_run_full_workflow(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            settings = AgentSettings(
                repo_root=AgentSettings().repo_root,
                workspace_runs_dir=tmp_path / "runs",
                llm_provider="none",
            )
            spec = WorkflowSpec.from_yaml(
                settings.repo_root / "workflows" / "examples" / "static_structural_bracket.yaml"
            )
            orch = CAEOrchestrator(settings)
            state = asyncio.run(orch.run_workflow(spec, dry_run=True))

            self.assertEqual(state.status, StageStatus.COMPLETED)
            self.assertEqual(len(state.stage_results), len(spec.stages))
            self.assertEqual(state.verification.trust_status, TrustStatus.NOT_RUN)
            self.assertIsNotNone(state.report_path)
            self.assertTrue(Path(state.report_path).is_file())

    def test_live_gate_pause_and_resume(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            settings = AgentSettings(
                repo_root=AgentSettings().repo_root,
                workspace_runs_dir=tmp_path / "runs",
                approval_policy="gated",
                llm_provider="none",
            )
            spec = WorkflowSpec(
                name="gate_resume_test",
                stages=[
                    WorkflowStageSpec(
                        id="step_geom",
                        title="Prep geometry",
                        domain="geometry",
                        requires_gate="destructive_geometry_edit",
                    ),
                    WorkflowStageSpec(
                        id="step_post",
                        title="Post VV",
                        domain="post_vv",
                    ),
                ],
            )
            orch = CAEOrchestrator(settings)
            paused = asyncio.run(orch.run_workflow(spec, dry_run=False, non_interactive=True))
            self.assertEqual(paused.status, StageStatus.AWAITING_APPROVAL)
            self.assertEqual(paused.current_stage_index, 0)

            resumed = asyncio.run(
                orch.resume_run(
                    Path(paused.run_dir),
                    approve_current_stage=True,
                    non_interactive=True,
                )
            )
            self.assertEqual(resumed.status, StageStatus.COMPLETED)
            self.assertEqual(resumed.current_stage_index, 2)

    def test_mcp_registry_descriptors(self) -> None:
        settings = AgentSettings()
        reg = build_default_registry(settings)
        self.assertEqual(set(reg.keys()), {"ansys-mechanical", "ansys-mapdl", "ansys-geometry"})
        self.assertFalse(reg["ansys-mechanical"].launches_backend_on_startup)
        self.assertFalse(reg["ansys-mapdl"].launches_backend_on_startup)
        self.assertTrue(reg["ansys-geometry"].launches_backend_on_startup)


if __name__ == "__main__":
    unittest.main()
