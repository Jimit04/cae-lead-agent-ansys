"""CAE Lead Agent: coordinates planning, domain routing, optional LLM review, and safety policy."""

from __future__ import annotations

from cae_lead_agent.agents.base import BaseSpecialistAgent
from cae_lead_agent.config import AgentSettings
from cae_lead_agent.llm import LLMClient
from cae_lead_agent.models import DomainName, WorkflowSpec

LEAD_SYSTEM_PROMPT = """You are the CAE Lead Agent for ANSYS 2026 R1 (D:\\ANSYS Inc\\v261).
You supervise four specialist engineering domains:
1. geometry (GeometryService / SpaceClaim / ansys-geometry-mcp)
2. structural_thermal (Mechanical / MAPDL / ansys-mechanical-mcp / ansys-mapdl-mcp)
3. post_vv (DPF-Core / DPF-Post / PyVista / strict V&V equilibrium & FoS audits)
4. opt_multiphysics (optiSLang / Workbench / ACP / Motion / System Coupling)

Safety rules:
- Never overwrite source CAD/project files; always operate on working copies.
- Never fabricate solver outputs, stresses, displacements, or convergence metrics.
- Highlight risks, missing boundary conditions, mesh/contact sensitivities, and gate checkpoints concisely.
"""


class CAELeadAgent:
    """Supervises specialist agents and optionally generates an LLM planning review."""

    def __init__(
        self,
        settings: AgentSettings,
        specialists: dict[DomainName, BaseSpecialistAgent],
    ) -> None:
        self.settings = settings
        self.specialists = specialists
        self.llm = LLMClient(settings)

    def route_specialist(self, domain: DomainName) -> BaseSpecialistAgent:
        if domain not in self.specialists:
            raise KeyError(f"No specialist registered for domain '{domain}'")
        return self.specialists[domain]

    async def review_plan(self, spec: WorkflowSpec) -> str | None:
        """If an LLM provider is configured, request a concise risk & stage review."""
        if not self.llm.enabled:
            return None
        stage_lines = [
            f"- {s.id} [{s.domain}] gate={s.requires_gate or 'none'}: {s.title}"
            for s in spec.stages
        ]
        user_prompt = (
            f"Workflow: {spec.name}\n"
            f"Physics: {spec.physics} | Solver: {spec.solver_target} | Cores: {spec.nproc}\n"
            f"Min FoS: {spec.verification.min_factor_of_safety} | "
            f"Max Reaction Error: {spec.verification.max_reaction_error_pct}%\n"
            f"Stages:\n" + "\n".join(stage_lines) + "\n\n"
            "Provide a concise 4-6 bullet CAE Lead checklist covering assumptions, risks, and gate focus."
        )
        response = await self.llm.complete(LEAD_SYSTEM_PROMPT, user_prompt)
        return response.text
