"""Optimization, DoE & Multiphysics agent (optiSLang, Workbench, ACP, Motion, System Coupling)."""

from __future__ import annotations

from cae_lead_agent.agents.base import BaseSpecialistAgent
from cae_lead_agent.models import AgentResult, RunState, StageStatus, WorkflowSpec, WorkflowStageSpec


def _render_multiphysics_script(spec: WorkflowSpec, stage: WorkflowStageSpec) -> str:
    tool = str(stage.inputs.get("tool", spec.solver_target))
    if tool == "optislang":
        return f'''"""Generated PyOptiSLang DoE / Optimization setup for stage '{stage.id}'."""

from ansys.optislang.core import Optislang


def main() -> None:
    osl = Optislang(ini_timeout=60)
    try:
        print(f"Connected to optiSLang: {{osl.osl_version}}")
        # Define design variables, MOP / sensitivity DoE, and robustness criteria.
        # Run solver evaluations only after the CAE Lead parametric_sweep_launch gate.
    finally:
        osl.dispose()


if __name__ == "__main__":
    main()
'''
    if tool == "acp":
        return f'''"""Generated PyACP composite layup workflow skeleton for stage '{stage.id}'."""

from ansys.acp.core import launch_acp


def main() -> None:
    acp = launch_acp()
    try:
        print("Launched ACP gRPC server for composite modeling.")
        # Load mesh/model, define materials, fabrics, stackups, oriented selection sets, and plies.
    finally:
        acp.exit()


if __name__ == "__main__":
    main()
'''
    if tool == "system_coupling":
        return f'''"""Generated PySystemCoupling FSI / multiphysics skeleton for stage '{stage.id}'."""

import ansys.systemcoupling.core as pysyc


def main() -> None:
    syc = pysyc.launch()
    try:
        print("Launched System Coupling session.")
        # Register participant solvers, data transfers, coupling step controls, and solve after gate.
    finally:
        syc.exit()


if __name__ == "__main__":
    main()
'''
    return f'''"""Generated PyWorkbench orchestration script for stage '{stage.id}' ({tool})."""

from ansys.workbench.core import launch_workbench


def main() -> None:
    wb = launch_workbench()
    try:
        print("Launched Ansys Workbench 2026 R1.")
        # Run Workbench journal (.wbjn) inside isolated working copy only.
    finally:
        wb.exit()


if __name__ == "__main__":
    main()
'''


class OptMultiphysicsAgent(BaseSpecialistAgent):
    name = "Optimization & Multiphysics Agent"
    domain = "opt_multiphysics"
    default_mcp_server = None

    async def execute(
        self,
        spec: WorkflowSpec,
        stage: WorkflowStageSpec,
        state: RunState,
        dry_run: bool = True,
    ) -> AgentResult:
        tool = str(stage.inputs.get("tool", spec.solver_target))
        script_path = self.write_stage_script(
            state,
            stage,
            f"{stage.id}_{tool}.py",
            _render_multiphysics_script(spec, stage),
        )
        return AgentResult(
            stage_id=stage.id,
            agent_name=self.name,
            domain=self.domain,
            status=StageStatus.COMPLETED,
            summary=f"Prepared {tool} workflow script for optimization/multiphysics stage '{stage.id}'.",
            mcp_server=None,
            recommended_mcp_tools=[],
            generated_scripts=[str(script_path)],
            metrics={"tool": tool, "parameters": stage.inputs.get("parameters", [])},
            dry_run=dry_run,
        )
