"""Post-Processing, V&V & Reporting specialist agent (DPF-Core / DPF-Post / PyVista)."""

from __future__ import annotations

from pathlib import Path

from cae_lead_agent.agents.base import BaseSpecialistAgent
from cae_lead_agent.models import AgentResult, RunState, StageStatus, WorkflowSpec, WorkflowStageSpec
from cae_lead_agent.verification import run_vv_audit


def _render_dpf_script(stage: WorkflowStageSpec, rst_path: str) -> str:
    return f'''"""Generated Ansys DPF-Core post-processing & equilibrium audit script for stage '{stage.id}'."""

from pathlib import Path
from ansys.dpf import core as dpf

RST_PATH = Path(r"{rst_path}")


def main() -> None:
    if not RST_PATH.is_file():
        raise FileNotFoundError(f"Result file not found: {{RST_PATH}}")

    model = dpf.Model(str(RST_PATH))
    print(model)

    disp = model.results.displacement.eval()
    seqv = model.results.stress.von_mises.eval()
    rf = model.results.reaction_force.eval()

    disp_norm = dpf.operators.math.norm_fc(disp).eval()
    max_u = float(disp_norm[0].data.max())
    max_seqv = float(seqv[0].data.max())
    rf_sum = rf[0].data.sum(axis=0)

    print(f"Max displacement magnitude: {{max_u:.6e}}")
    print(f"Max von Mises stress:       {{max_seqv:.6e}}")
    print(f"Total reaction force [X,Y,Z]: {{rf_sum}}")


if __name__ == "__main__":
    main()
'''


class PostVVAgent(BaseSpecialistAgent):
    name = "Post-Processing & V&V Agent"
    domain = "post_vv"
    default_mcp_server = None

    async def execute(
        self,
        spec: WorkflowSpec,
        stage: WorkflowStageSpec,
        state: RunState,
        dry_run: bool = True,
    ) -> AgentResult:
        rst_path = str(stage.inputs.get("rst_file", "<path_to_file.rst>"))
        script_path = self.write_stage_script(state, stage, f"{stage.id}_dpf_post.py", _render_dpf_script(stage, rst_path))

        log_path_str = stage.inputs.get("solver_log_file")
        log_path = Path(log_path_str) if log_path_str else None
        real_metrics = stage.inputs.get("measured_metrics")
        has_real_solve = bool(not dry_run and isinstance(real_metrics, dict) and "solver_exit_code" in real_metrics)

        vv_report = run_vv_audit(
            criteria=spec.verification,
            metrics=real_metrics if isinstance(real_metrics, dict) else None,
            solver_log_path=log_path,
            has_real_solve=has_real_solve,
        )
        state.verification = vv_report

        return AgentResult(
            stage_id=stage.id,
            agent_name=self.name,
            domain=self.domain,
            status=StageStatus.COMPLETED,
            summary=f"Generated DPF-Core post-processing script. {vv_report.summary}",
            mcp_server=None,
            recommended_mcp_tools=[],
            generated_scripts=[str(script_path)],
            metrics={"trust_status": vv_report.trust_status.value, "check_count": len(vv_report.checks)},
            dry_run=dry_run,
        )
