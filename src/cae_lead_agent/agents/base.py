"""Abstract base class for domain-specialist CAE agents."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from cae_lead_agent.config import AgentSettings
from cae_lead_agent.mcp_registry import MCPServerDescriptor
from cae_lead_agent.models import AgentResult, DomainName, RunState, WorkflowSpec, WorkflowStageSpec


class BaseSpecialistAgent(ABC):
    """Shared interface for all specialist agents operating inside a run workspace."""

    name: str
    domain: DomainName
    default_mcp_server: str | None = None

    def __init__(
        self,
        settings: AgentSettings,
        mcp_registry: dict[str, MCPServerDescriptor],
    ) -> None:
        self.settings = settings
        self.mcp_registry = mcp_registry

    def write_stage_script(self, state: RunState, stage: WorkflowStageSpec, filename: str, content: str) -> Path:
        """Save a generated PyAnsys script into `<run_dir>/scripts/`."""
        scripts_dir = Path(state.run_dir) / "scripts"
        scripts_dir.mkdir(parents=True, exist_ok=True)
        path = scripts_dir / filename
        path.write_text(content, encoding="utf-8")
        return path

    @abstractmethod
    async def execute(
        self,
        spec: WorkflowSpec,
        stage: WorkflowStageSpec,
        state: RunState,
        dry_run: bool = True,
    ) -> AgentResult:
        """Execute (or prepare in dry-run mode) one workflow stage."""
