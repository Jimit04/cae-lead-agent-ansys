"""Geometry Prep & Repair specialist agent (`ansys-geometry-mcp` / SpaceClaim / GeometryService)."""

from __future__ import annotations

from cae_lead_agent.agents.base import BaseSpecialistAgent
from cae_lead_agent.models import AgentResult, RunState, StageStatus, WorkflowSpec, WorkflowStageSpec

GEOMETRY_MCP_TOOLS = [
    "get_backend_status",
    "file_operation",
    "inspect_geometry",
    "repair_geometry",
    "list_entities",
    "select_entities",
    "create_named_selection",
    "visualize",
]


def _render_geometry_script(stage: WorkflowStageSpec, working_copy: str | None) -> str:
    cad_path = working_copy or stage.inputs.get("cad_file", "<path_to_step_or_scdoc>")
    named_selections = stage.inputs.get("named_selections", ["FixedSupport", "LoadFace"])
    return f'''"""Generated PyAnsys Geometry prep & repair script for stage '{stage.id}'."""

from pathlib import Path
from ansys.geometry.core import launch_modeler

CAD_FILE = Path(r"{cad_path}")
NAMED_SELECTIONS = {named_selections!r}


def main() -> None:
    modeler = launch_modeler(mode="core_service")
    try:
        design = modeler.open_file(CAD_FILE)
        print(f"Opened design: {{design.name}}, bodies={{len(design.bodies)}}")

        # Inspect & repair workflow should be executed against the working copy only.
        # Add domain-specific repair, defeature, or boolean operations here.
        for ns_name in NAMED_SELECTIONS:
            print(f"TODO: assign geometry entities to Named Selection '{{ns_name}}'")

        out_path = CAD_FILE.with_name(f"{{CAD_FILE.stem}}_prepped.pmdb")
        design.export_to_pmdb(out_path.parent)
        print(f"Exported prepped geometry alongside: {{out_path}}")
    finally:
        modeler.close()


if __name__ == "__main__":
    main()
'''


class GeometryPrepAgent(BaseSpecialistAgent):
    name = "Geometry Prep Agent"
    domain = "geometry"
    default_mcp_server = "ansys-geometry"

    async def execute(
        self,
        spec: WorkflowSpec,
        stage: WorkflowStageSpec,
        state: RunState,
        dry_run: bool = True,
    ) -> AgentResult:
        working_copy = next(iter(state.working_copies.values()), None)
        script_path = self.write_stage_script(
            state,
            stage,
            f"{stage.id}_geometry.py",
            _render_geometry_script(stage, working_copy),
        )
        warnings: list[str] = []
        if not dry_run:
            warnings.append(
                "pyansys-geometry-mcp launches GeometryService immediately on startup; "
                "use it interactively via Antigravity MCP or execute the generated script after review."
            )
        return AgentResult(
            stage_id=stage.id,
            agent_name=self.name,
            domain=self.domain,
            status=StageStatus.COMPLETED,
            summary=(
                "Prepared GeometryService/SpaceClaim prep & repair script and MCP tool plan "
                f"(target: {working_copy or 'TBD CAD file'})."
            ),
            mcp_server=stage.mcp_server or self.default_mcp_server,
            recommended_mcp_tools=GEOMETRY_MCP_TOOLS,
            generated_scripts=[str(script_path)],
            metrics={"named_selections_planned": len(stage.inputs.get("named_selections", []))},
            warnings=warnings,
            dry_run=dry_run,
        )
