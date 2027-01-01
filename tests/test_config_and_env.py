"""Tests for AgentSettings, YAML workflow parsing, and environment audit."""

from __future__ import annotations

import unittest
from pathlib import Path

from cae_lead_agent.config import AgentSettings
from cae_lead_agent.env_check import audit_environment
from cae_lead_agent.models import WorkflowSpec


class TestConfigAndEnv(unittest.TestCase):
    def setUp(self) -> None:
        self.settings = AgentSettings(llm_provider="none")

    def test_example_workflows_parse(self) -> None:
        examples_dir = self.settings.repo_root / "workflows" / "examples"
        yaml_files = sorted(examples_dir.glob("*.yaml"))
        self.assertGreaterEqual(len(yaml_files), 2)
        for yf in yaml_files:
            spec = WorkflowSpec.from_yaml(yf)
            self.assertTrue(spec.name)
            self.assertGreater(len(spec.stages), 0)

    def test_audit_environment_detects_installed_stack(self) -> None:
        report = audit_environment(self.settings, probe_license=False)
        self.assertTrue(report.ansys_root_exists)
        self.assertTrue(report.binaries["mapdl"]["exists"])
        self.assertTrue(report.binaries["mechanical"]["exists"])
        self.assertTrue(report.binaries["workbench"]["exists"])
        self.assertTrue(report.mcp_executables["ansys-mechanical"]["exists"])
        self.assertTrue(report.mcp_executables["ansys-mapdl"]["exists"])
        self.assertTrue(report.mcp_executables["ansys-geometry"]["exists"])
        self.assertTrue(report.ready_for_fea)


if __name__ == "__main__":
    unittest.main()
