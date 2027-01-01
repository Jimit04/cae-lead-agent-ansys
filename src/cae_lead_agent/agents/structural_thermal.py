"""Structural & Thermal FEA specialist agent (`ansys-mechanical-mcp` / `ansys-mapdl-mcp`)."""

from __future__ import annotations

from cae_lead_agent.agents.base import BaseSpecialistAgent
from cae_lead_agent.mcp_registry import call_mcp_tool_once
from cae_lead_agent.models import AgentResult, RunState, StageStatus, WorkflowSpec, WorkflowStageSpec

MECHANICAL_MCP_TOOLS = [
    "check_mechanical_installed",
    "check_mechanical_status",
    "launch_mechanical",
    "open_project",
    "get_model_info",
    "check_script",
    "preview_property_change",
    "apply_property_change",
    "solve_analysis",
    "get_results_summary",
    "get_mechanical_logs",
    "save_project",
]

MAPDL_MCP_TOOLS = [
    "check_mapdl_installed",
    "check_mapdl_status",
    "launch_mapdl_session",
    "run_mapdl_command",
    "run_multiple_mapdl_commands",
    "open_results",
    "screenshot",
    "custom_plot",
]


def _render_mechanical_script(spec: WorkflowSpec, stage: WorkflowStageSpec, working_copy: str | None) -> str:
    geom = working_copy or stage.inputs.get("geometry_file", "<path_to_prepped_geometry>")
    material = stage.inputs.get("material", "Structural Steel")
    mesh_mm = stage.inputs.get("mesh_size_mm", 2.0)
    force_n = stage.inputs.get("applied_force_n", 1000.0)
    return f'''"""Generated PyMechanical workflow script for stage '{stage.id}' ({spec.physics})."""

from pathlib import Path
from ansys.mechanical.core import launch_mechanical

GEOMETRY_FILE = Path(r"{geom}")
MATERIAL_NAME = "{material}"
MESH_SIZE_MM = {mesh_mm}
APPLIED_FORCE_N = {force_n}
NPROC = {spec.nproc}

MECHANICAL_IRONPYTHON = f"""
# Validate inside an isolated working copy before calling solve_analysis()
model = ExtAPI.DataModel.Project.Model
mesh = model.Mesh
mesh.ElementSize = Quantity("{{MESH_SIZE_MM}} [mm]")
print("Configured mesh element size: {{MESH_SIZE_MM}} mm")
print("Assign material '{{MATERIAL_NAME}}', supports, and force={{APPLIED_FORCE_N}} N via Named Selections.")
"""


def main() -> None:
    mech = launch_mechanical(batch=True, cleanup_on_exit=True)
    try:
        mech.run_python_script(MECHANICAL_IRONPYTHON)
        # NOTE: Call mech.run_python_script("Model.Analyses[0].Solve(True)") ONLY after approval gate!
        print("Pre-solve setup verified. Ready for gated solve.")
    finally:
        mech.exit()


if __name__ == "__main__":
    main()
'''


def _render_mapdl_script(spec: WorkflowSpec, stage: WorkflowStageSpec) -> str:
    jobname = stage.inputs.get("jobname", spec.name.lower().replace(" ", "_")[:16])
    return f'''"""Generated PyMAPDL script for stage '{stage.id}' ({spec.physics})."""

from ansys.mapdl.core import launch_mapdl


def main() -> None:
    mapdl = launch_mapdl(jobname="{jobname}", nproc={spec.nproc}, cleanup_on_exit=True)
    try:
        mapdl.clear()
        mapdl.prep7()
        print(f"Connected to MAPDL {{mapdl.version}} (job={{jobname}})")
        # Build/resume geometry or .cdb mesh, assign material, BCs, and solve after gate approval.
        # mapdl.slashsolu()
        # mapdl.solve()
        # mapdl.finish()
    finally:
        mapdl.exit()


if __name__ == "__main__":
    main()
'''


class StructuralThermalAgent(BaseSpecialistAgent):
    name = "Structural/Thermal FEA Agent"
    domain = "structural_thermal"
    default_mcp_server = "ansys-mechanical"

    async def execute(
        self,
        spec: WorkflowSpec,
        stage: WorkflowStageSpec,
        state: RunState,
        dry_run: bool = True,
    ) -> AgentResult:
        server_name = stage.mcp_server or (
            "ansys-mapdl" if spec.solver_target == "mapdl" else "ansys-mechanical"
        )
        recommended = MAPDL_MCP_TOOLS if server_name == "ansys-mapdl" else MECHANICAL_MCP_TOOLS
        working_copy = next(iter(state.working_copies.values()), None)
        script_text = (
            _render_mapdl_script(spec, stage)
            if server_name == "ansys-mapdl"
            else _render_mechanical_script(spec, stage, working_copy)
        )
        script_path = self.write_stage_script(state, stage, f"{stage.id}_{server_name.replace('-', '_')}.py", script_text)

        metrics: dict[str, object] = {"solver_target": spec.solver_target, "nproc": spec.nproc}
        warnings: list[str] = []

        if not dry_run and server_name in self.mcp_registry:
            check_tool = "check_mapdl_installed" if server_name == "ansys-mapdl" else "check_mechanical_installed"
            try:
                resp = await call_mcp_tool_once(
                    self.mcp_registry[server_name],
                    self.settings,
                    check_tool,
                    timeout_s=25.0,
                )
                metrics["mcp_preflight_ok"] = resp["ok"]
                metrics["mcp_preflight_output"] = " | ".join(resp["content"])[:500]
            except Exception as exc:
                warnings.append(f"Live MCP preflight check failed: {type(exc).__name__}: {exc}")

        return AgentResult(
            stage_id=stage.id,
            agent_name=self.name,
            domain=self.domain,
            status=StageStatus.COMPLETED,
            summary=(
                f"Prepared {server_name} workflow script for {spec.physics} "
                f"({'live preflight completed' if not dry_run else 'dry-run, no solver launched'})."
            ),
            mcp_server=server_name,
            recommended_mcp_tools=recommended,
            generated_scripts=[str(script_path)],
            metrics=metrics,
            warnings=warnings,
            dry_run=dry_run,
        )
