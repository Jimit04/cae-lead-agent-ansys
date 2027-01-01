"""Typer + Rich CLI for the ANSYS 2026 R1 Hybrid CAE Lead Agent."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from cae_lead_agent.config import AgentSettings
from cae_lead_agent.env_check import audit_environment
from cae_lead_agent.mcp_registry import build_default_registry, probe_mcp_server
from cae_lead_agent.models import GateAction, WorkflowSpec
from cae_lead_agent.orchestrator import CAEOrchestrator
from cae_lead_agent.workspace import list_runs

app = typer.Typer(
    name="cae-lead",
    help="Hybrid agentic CAE workflow orchestrator for ANSYS 2026 R1 & PyAnsys MCP servers.",
    no_args_is_help=True,
)
console = Console()


@app.command()
def doctor(
    no_license_probe: bool = typer.Option(False, "--no-license-probe", help="Skip TCP probe of FlexLM server."),
    json_output: bool = typer.Option(False, "--json", help="Print JSON report."),
) -> None:
    """Audit ANSYS 2026 R1 binaries, `.venv` MCP servers, PyAnsys packages, and license server."""
    settings = AgentSettings()
    report = audit_environment(settings, probe_license=not no_license_probe)
    if json_output:
        typer.echo(report.model_dump_json(indent=2))
        return

    console.print(f"[bold]ANSYS Root:[/bold] {report.ansys_root} (exists={report.ansys_root_exists})")
    console.print(f"[bold]License Env:[/bold] {report.license_env or '<unset>'}")
    console.print(f"[bold]LLM Provider:[/bold] {report.llm_provider} (configured={report.llm_configured})")

    bin_table = Table(title="ANSYS 2026 R1 Binaries")
    bin_table.add_column("Component")
    bin_table.add_column("Status")
    bin_table.add_column("Path")
    for name, info in report.binaries.items():
        status = "[green]OK[/green]" if info["exists"] else "[yellow]MISSING[/yellow]"
        bin_table.add_row(name, status, info["path"])
    console.print(bin_table)

    mcp_table = Table(title="PyAnsys MCP Executables (.venv)")
    mcp_table.add_column("Server")
    mcp_table.add_column("Status")
    mcp_table.add_column("Path")
    for name, info in report.mcp_executables.items():
        status = "[green]OK[/green]" if info["exists"] else "[red]MISSING[/red]"
        mcp_table.add_row(name, status, info["path"])
    console.print(mcp_table)

    pkg_table = Table(title="Key PyAnsys / MCP Packages")
    pkg_table.add_column("Package")
    pkg_table.add_column("Version")
    for pkg, ver in report.packages.items():
        pkg_table.add_row(pkg, f"[green]{ver}[/green]" if ver else "[red]NOT INSTALLED[/red]")
    console.print(pkg_table)

    if report.license_probes:
        lic_table = Table(title="FlexLM License Probes")
        lic_table.add_column("Endpoint")
        lic_table.add_column("Reachable")
        lic_table.add_column("Detail")
        for lp in report.license_probes:
            lic_table.add_row(lp.spec, "[green]YES[/green]" if lp.reachable else "[yellow]NO[/yellow]", lp.detail)
        console.print(lic_table)


@app.command("mcp-probe")
def mcp_probe(
    server: str = typer.Option(
        "ansys-mechanical",
        "--server",
        help="Server to probe: ansys-mechanical | ansys-mapdl | ansys-geometry | all-safe",
    ),
    timeout_s: float = typer.Option(25.0, "--timeout", help="Handshake timeout in seconds."),
) -> None:
    """Run a real MCP `initialize` + `list_tools` handshake over stdio."""
    settings = AgentSettings()
    registry = build_default_registry(settings)

    if server == "all-safe":
        targets = [desc for desc in registry.values() if not desc.launches_backend_on_startup]
    elif server in registry:
        targets = [registry[server]]
    else:
        raise typer.BadParameter(f"Unknown server '{server}'. Valid: {', '.join(registry.keys())}, all-safe")

    async def _run_all() -> None:
        table = Table(title="PyAnsys MCP Stdio Handshake")
        table.add_column("Server")
        table.add_column("OK")
        table.add_column("Tools")
        table.add_column("Detail")
        for desc in targets:
            res = await probe_mcp_server(desc, settings, timeout_s=timeout_s)
            if res["ok"]:
                preview = ", ".join(res["tools"][:8])
                if res["tool_count"] > 8:
                    preview += f", ... (+{res['tool_count'] - 8})"
                table.add_row(desc.name, "[green]YES[/green]", str(res["tool_count"]), preview)
            else:
                table.add_row(desc.name, "[red]NO[/red]", "0", res.get("error", ""))
        console.print(table)

    asyncio.run(_run_all())


@app.command()
def plan(workflow: Path = typer.Argument(..., exists=True, help="Path to workflow YAML file.")) -> None:
    """Validate and display the stage-gated execution plan for a workflow YAML."""
    spec = WorkflowSpec.from_yaml(workflow)
    console.print(f"[bold]Workflow:[/bold] {spec.name}")
    console.print(f"[bold]Physics / Solver:[/bold] {spec.physics} / {spec.solver_target} ({spec.nproc} cores)")
    console.print(
        f"[bold]V&V Targets:[/bold] FoS >= {spec.verification.min_factor_of_safety}, "
        f"Reaction Error <= {spec.verification.max_reaction_error_pct}%"
    )
    table = Table(title="Planned Stages")
    table.add_column("#")
    table.add_column("ID")
    table.add_column("Domain")
    table.add_column("Gate")
    table.add_column("MCP Server")
    table.add_column("Title")
    for idx, st in enumerate(spec.stages, start=1):
        table.add_row(
            str(idx),
            st.id,
            st.domain,
            st.requires_gate or "-",
            st.mcp_server or "-",
            st.title,
        )
    console.print(table)


@app.command()
def run(
    workflow: Path = typer.Argument(..., exists=True, help="Path to workflow YAML file."),
    live: bool = typer.Option(False, "--live", help="Enable live MCP preflight checks (default is dry-run)."),
    non_interactive: bool = typer.Option(False, "--non-interactive", help="Pause at gates instead of prompting."),
    approve: Optional[list[str]] = typer.Option(None, "--approve", help="Pre-approve specific gate action(s)."),
) -> None:
    """Run a declarative CAE workflow inside an isolated run directory."""
    settings = AgentSettings()
    spec = WorkflowSpec.from_yaml(workflow)
    orchestrator = CAEOrchestrator(settings)
    auto_actions: set[GateAction] = set(approve or [])  # type: ignore[arg-type]

    state = asyncio.run(
        orchestrator.run_workflow(
            spec,
            dry_run=not live,
            auto_approve_actions=auto_actions,
            non_interactive=non_interactive,
        )
    )
    console.print(f"[bold]Run ID:[/bold] {state.run_id}")
    console.print(f"[bold]Status:[/bold] {state.status.value}")
    console.print(f"[bold]V&V Status:[/bold] {state.verification.trust_status.value}")
    console.print(f"[bold]Report:[/bold] {state.report_path}")


@app.command()
def resume(
    run_dir: Path = typer.Argument(..., exists=True, file_okay=False, help="Path to a paused run directory."),
    approve_stage: bool = typer.Option(False, "--approve-stage", help="Approve the currently paused gate stage."),
    non_interactive: bool = typer.Option(False, "--non-interactive", help="Pause at subsequent gates."),
) -> None:
    """Resume a paused workflow run from its saved `state.json`."""
    settings = AgentSettings()
    orchestrator = CAEOrchestrator(settings)
    state = asyncio.run(
        orchestrator.resume_run(
            run_dir=run_dir,
            approve_current_stage=approve_stage,
            non_interactive=non_interactive,
        )
    )
    console.print(f"[bold]Run ID:[/bold] {state.run_id}")
    console.print(f"[bold]Status:[/bold] {state.status.value}")
    console.print(f"[bold]Report:[/bold] {state.report_path}")


@app.command("list-runs")
def list_runs_cmd() -> None:
    """List previous orchestrator runs stored in the runs directory."""
    settings = AgentSettings()
    runs = list_runs(settings)
    if not runs:
        console.print("No runs recorded yet.")
        return
    table = Table(title=f"Runs ({settings.resolved_runs_dir})")
    table.add_column("Run ID")
    table.add_column("Workflow")
    table.add_column("Mode")
    table.add_column("Status")
    table.add_column("V&V")
    for r in runs:
        table.add_row(
            r.run_id,
            r.workflow_name,
            "dry-run" if r.dry_run else "live",
            r.status.value,
            r.verification.trust_status.value,
        )
    console.print(table)


if __name__ == "__main__":
    app()
