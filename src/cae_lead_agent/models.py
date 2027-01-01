"""Typed Pydantic models for workflow specs, agent outputs, gates, and V&V audits."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, Field

DomainName = Literal[
    "geometry",
    "structural_thermal",
    "post_vv",
    "opt_multiphysics",
]

GateAction = Literal[
    "destructive_geometry_edit",
    "project_overwrite",
    "solver_launch",
    "parametric_sweep_launch",
    "system_coupling_launch",
]


class StageStatus(str, Enum):
    PENDING = "pending"
    AWAITING_APPROVAL = "awaiting_approval"
    RUNNING = "running"
    COMPLETED = "completed"
    SKIPPED = "skipped"
    BLOCKED = "blocked"
    FAILED = "failed"


class TrustStatus(str, Enum):
    TRUSTED = "trusted"
    WARNING = "warning"
    UNTRUSTED = "untrusted"
    NOT_RUN = "not_run"


class WorkflowStageSpec(BaseModel):
    """Single stage in a declarative CAE workflow specification."""

    id: str
    title: str
    domain: DomainName
    description: str = ""
    mcp_server: str | None = None
    requires_gate: GateAction | None = None
    inputs: dict[str, Any] = Field(default_factory=dict)
    expected_outputs: list[str] = Field(default_factory=list)


class VerificationCriteria(BaseModel):
    """Engineering acceptance criteria enforced by the Post & V&V agent."""

    min_factor_of_safety: float = Field(default=1.5, gt=0.0)
    max_reaction_error_pct: float = Field(default=1.0, gt=0.0)
    max_skewness: float = Field(default=0.90, gt=0.0, le=1.0)
    min_orthogonal_quality: float = Field(default=0.15, ge=0.0, le=1.0)
    require_clean_solver_exit: bool = True
    require_equilibrium_check: bool = True
    yield_strength_mpa: float | None = None


class WorkflowSpec(BaseModel):
    """Declarative CAE workflow definition loaded from YAML or created by CAE Lead."""

    name: str
    description: str = ""
    source_files: list[str] = Field(default_factory=list)
    physics: str = "static_structural"
    solver_target: Literal["mechanical", "mapdl", "workbench", "optislang", "acp", "system_coupling"] = "mechanical"
    nproc: int = Field(default=4, ge=1)
    verification: VerificationCriteria = Field(default_factory=VerificationCriteria)
    stages: list[WorkflowStageSpec] = Field(default_factory=list)

    @classmethod
    def from_yaml(cls, path: Path) -> "WorkflowSpec":
        """Load and validate a workflow specification from a YAML file."""
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ValueError(f"Workflow YAML must define a mapping: {path}")
        return cls.model_validate(raw)


class GateDecision(BaseModel):
    """Recorded human-in-the-loop gate decision."""

    stage_id: str
    action: GateAction
    approved: bool
    decided_by: str = "user"
    reason: str = ""
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class VerificationCheck(BaseModel):
    """Individual deterministic V&V check result."""

    name: str
    passed: bool
    severity: Literal["info", "warning", "blocker"] = "blocker"
    measured: str = ""
    threshold: str = ""
    message: str = ""


class VerificationReport(BaseModel):
    """Solver-agnostic V&V / `fea_trust` audit summary."""

    trust_status: TrustStatus = TrustStatus.NOT_RUN
    strict_real_solve: bool = True
    checks: list[VerificationCheck] = Field(default_factory=list)
    summary: str = ""

    @property
    def passed(self) -> bool:
        return self.trust_status == TrustStatus.TRUSTED


class AgentResult(BaseModel):
    """Standardized output contract returned by every specialist agent."""

    stage_id: str
    agent_name: str
    domain: DomainName
    status: StageStatus
    summary: str
    mcp_server: str | None = None
    recommended_mcp_tools: list[str] = Field(default_factory=list)
    generated_scripts: list[str] = Field(default_factory=list)
    artifacts: list[str] = Field(default_factory=list)
    metrics: dict[str, Any] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    error: str | None = None
    dry_run: bool = True
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class RunState(BaseModel):
    """Persistent state of a single orchestrator run, enabling pause/resume."""

    run_id: str
    workflow_name: str
    run_dir: str
    approval_policy: str
    dry_run: bool = True
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    current_stage_index: int = 0
    status: StageStatus = StageStatus.PENDING
    working_copies: dict[str, str] = Field(default_factory=dict)
    stage_results: list[AgentResult] = Field(default_factory=list)
    gate_decisions: list[GateDecision] = Field(default_factory=list)
    verification: VerificationReport = Field(default_factory=VerificationReport)
    report_path: str | None = None
    llm_plan_notes: str | None = None

    def touch(self) -> None:
        self.updated_at = datetime.now(timezone.utc).isoformat()
