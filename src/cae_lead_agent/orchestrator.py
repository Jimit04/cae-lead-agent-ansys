"""Stage-gated async orchestrator tying together CAE Lead, specialists, gates, and reports."""

from __future__ import annotations

from pathlib import Path

from cae_lead_agent.agents import (
    CAELeadAgent,
    GeometryPrepAgent,
    OptMultiphysicsAgent,
    PostVVAgent,
    StructuralThermalAgent,
)
from cae_lead_agent.config import AgentSettings
from cae_lead_agent.gates import GateController
from cae_lead_agent.mcp_registry import build_default_registry
from cae_lead_agent.models import (
    AgentResult,
    GateAction,
    RunState,
    StageStatus,
    WorkflowSpec,
)
from cae_lead_agent.reporting import write_run_reports
from cae_lead_agent.workspace import (
    init_run_workspace,
    load_run_state,
    load_workflow_spec,
    save_run_state,
)


class CAEOrchestrator:
    """Executes declarative CAE workflows with isolated working copies and pause/resume gates."""

    def __init__(self, settings: AgentSettings) -> None:
        self.settings = settings
        self.mcp_registry = build_default_registry(settings)
        self.specialists = {
            "geometry": GeometryPrepAgent(settings, self.mcp_registry),
            "structural_thermal": StructuralThermalAgent(settings, self.mcp_registry),
            "post_vv": PostVVAgent(settings, self.mcp_registry),
            "opt_multiphysics": OptMultiphysicsAgent(settings, self.mcp_registry),
        }
        self.lead = CAELeadAgent(settings, self.specialists)

    async def run_workflow(
        self,
        spec: WorkflowSpec,
        dry_run: bool = True,
        auto_approve_actions: set[GateAction] | None = None,
        non_interactive: bool = False,
        gate_controller: GateController | None = None,
    ) -> RunState:
        """Start and run a workflow from stage 0 until completion or a paused gate."""
        state = init_run_workspace(self.settings, spec, dry_run=dry_run)
        if not dry_run:
            try:
                state.llm_plan_notes = await self.lead.review_plan(spec)
            except Exception as exc:
                state.llm_plan_notes = f"LLM plan review skipped due to error: {type(exc).__name__}: {exc}"
        elif self.lead.llm.enabled:
            try:
                state.llm_plan_notes = await self.lead.review_plan(spec)
            except Exception as exc:
                state.llm_plan_notes = f"LLM plan review skipped due to error: {type(exc).__name__}: {exc}"

        controller = gate_controller or GateController(
            policy=self.settings.approval_policy,
            auto_approve_actions=auto_approve_actions,
            non_interactive=non_interactive,
        )
        return await self._execute_from_current(spec, state, controller)

    async def resume_run(
        self,
        run_dir: Path,
        approve_current_stage: bool = False,
        non_interactive: bool = False,
        auto_approve_actions: set[GateAction] | None = None,
    ) -> RunState:
        """Resume a paused run from its persisted `current_stage_index`."""
        state = load_run_state(run_dir)
        spec = load_workflow_spec(run_dir)
        effective_auto = set(auto_approve_actions or set())
        if approve_current_stage and state.current_stage_index < len(spec.stages):
            stage = spec.stages[state.current_stage_index]
            if stage.requires_gate is not None:
                effective_auto.add(stage.requires_gate)

        controller = GateController(
            policy=self.settings.approval_policy,
            auto_approve_actions=effective_auto,
            non_interactive=non_interactive,
        )
        return await self._execute_from_current(spec, state, controller)

    async def _execute_from_current(
        self,
        spec: WorkflowSpec,
        state: RunState,
        controller: GateController,
    ) -> RunState:
        state.status = StageStatus.RUNNING
        save_run_state(state)

        while state.current_stage_index < len(spec.stages):
            stage = spec.stages[state.current_stage_index]
            decision = controller.evaluate(stage, dry_run=state.dry_run)
            if decision is not None:
                state.gate_decisions.append(decision)
                if not decision.approved:
                    state.status = StageStatus.AWAITING_APPROVAL
                    state.stage_results.append(
                        AgentResult(
                            stage_id=stage.id,
                            agent_name="CAE Lead Gate",
                            domain=stage.domain,
                            status=StageStatus.AWAITING_APPROVAL,
                            summary=f"Paused at gate '{decision.action}': {decision.reason}",
                            mcp_server=stage.mcp_server,
                            dry_run=state.dry_run,
                        )
                    )
                    md_path, _ = write_run_reports(state, spec)
                    state.report_path = str(md_path)
                    save_run_state(state)
                    return state

            specialist = self.lead.route_specialist(stage.domain)
            try:
                result = await specialist.execute(spec, stage, state, dry_run=state.dry_run)
            except Exception as exc:
                result = AgentResult(
                    stage_id=stage.id,
                    agent_name=specialist.name,
                    domain=stage.domain,
                    status=StageStatus.FAILED,
                    summary=f"Stage failed with {type(exc).__name__}.",
                    error=str(exc),
                    dry_run=state.dry_run,
                )
                state.stage_results.append(result)
                state.status = StageStatus.FAILED
                md_path, _ = write_run_reports(state, spec)
                state.report_path = str(md_path)
                save_run_state(state)
                return state

            state.stage_results.append(result)
            state.current_stage_index += 1
            save_run_state(state)

        state.status = StageStatus.COMPLETED
        md_path, _ = write_run_reports(state, spec)
        state.report_path = str(md_path)
        save_run_state(state)
        return state
