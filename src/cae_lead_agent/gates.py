"""Human-in-the-loop safety gates for destructive edits, overwrites, and solver launches."""

from __future__ import annotations

from typing import Callable

from cae_lead_agent.config import ApprovalPolicy
from cae_lead_agent.models import GateAction, GateDecision, WorkflowStageSpec

DEFAULT_GATED_ACTIONS: set[GateAction] = {
    "destructive_geometry_edit",
    "project_overwrite",
    "solver_launch",
    "parametric_sweep_launch",
    "system_coupling_launch",
}

GatePromptFn = Callable[[WorkflowStageSpec, GateAction], tuple[bool, str]]


def default_console_prompt(stage: WorkflowStageSpec, action: GateAction) -> tuple[bool, str]:
    """Prompt the engineer interactively on stdin before crossing a gated stage."""
    print(f"\n[APPROVAL GATE] Stage '{stage.id}' ({stage.title})")
    print(f"  Domain: {stage.domain}")
    print(f"  Protected action: {action}")
    if stage.description:
        print(f"  Detail: {stage.description}")
    reply = input("  Approve execution? [y/N]: ").strip().lower()
    if reply in ("y", "yes"):
        return True, "approved interactively by engineer"
    return False, "declined interactively by engineer"


class GateController:
    """Evaluates whether a stage requires approval and records the decision."""

    def __init__(
        self,
        policy: ApprovalPolicy = "gated",
        auto_approve_actions: set[GateAction] | None = None,
        prompt_fn: GatePromptFn | None = None,
        non_interactive: bool = False,
    ) -> None:
        self.policy = policy
        self.auto_approve_actions = auto_approve_actions or set()
        self.prompt_fn = prompt_fn or default_console_prompt
        self.non_interactive = non_interactive

    def evaluate(self, stage: WorkflowStageSpec, dry_run: bool = False) -> GateDecision | None:
        """Return a `GateDecision` if this stage has a gate, else `None`."""
        action = stage.requires_gate
        if action is None:
            return None

        if dry_run:
            return GateDecision(
                stage_id=stage.id,
                action=action,
                approved=True,
                decided_by="dry_run_policy",
                reason="dry-run plan only; no solver or mutating CAD command executed",
            )

        if self.policy == "advisory":
            return GateDecision(
                stage_id=stage.id,
                action=action,
                approved=False,
                decided_by="advisory_policy",
                reason="advisory policy blocks mutating/solver actions pending explicit gated run",
            )

        if self.policy == "autonomous_working_copy":
            return GateDecision(
                stage_id=stage.id,
                action=action,
                approved=True,
                decided_by="autonomous_working_copy",
                reason="auto-approved inside isolated working copy with post-solve V&V audit",
            )

        # Default: gated policy
        if action in self.auto_approve_actions:
            return GateDecision(
                stage_id=stage.id,
                action=action,
                approved=True,
                decided_by="cli_preapproval",
                reason=f"pre-approved action '{action}'",
            )

        if self.non_interactive:
            return GateDecision(
                stage_id=stage.id,
                action=action,
                approved=False,
                decided_by="non_interactive_gate",
                reason="paused awaiting human approval (run `cae-lead resume --approve-stage`)",
            )

        approved, reason = self.prompt_fn(stage, action)
        return GateDecision(
            stage_id=stage.id,
            action=action,
            approved=approved,
            decided_by="user",
            reason=reason,
        )
