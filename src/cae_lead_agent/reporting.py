"""Engineering dossier report generator (Markdown + JSON) for orchestrator runs."""

from __future__ import annotations

from pathlib import Path

from cae_lead_agent.models import RunState, WorkflowSpec


def generate_markdown_report(state: RunState, spec: WorkflowSpec) -> str:
    """Render a concise, auditable CAE Lead engineering report in Markdown."""
    lines: list[str] = [
        f"# CAE Lead Run Report: {spec.name}",
        "",
        f"- **Run ID**: `{state.run_id}`",
        f"- **Status**: `{state.status.value}`",
        f"- **Mode**: `{'dry-run' if state.dry_run else 'live'}`",
        f"- **Approval Policy**: `{state.approval_policy}`",
        f"- **Physics / Solver**: `{spec.physics}` / `{spec.solver_target}` (`{spec.nproc}` cores)",
        f"- **V&V Trust Status**: `{state.verification.trust_status.value}`",
        f"- **Run Directory**: `{state.run_dir}`",
        "",
    ]

    if state.llm_plan_notes:
        lines.extend(["## CAE Lead Planning Notes", "", state.llm_plan_notes.strip(), ""])

    if state.working_copies:
        lines.extend(["## Working Copies (Source Protection)", ""])
        for src, dst in state.working_copies.items():
            lines.append(f"- `{src}` -> `{dst}`")
        lines.append("")

    lines.extend(["## Stage Execution Summary", ""])
    lines.append("| Stage | Domain | Agent | Status | MCP Server | Summary |")
    lines.append("| :--- | :--- | :--- | :--- | :--- | :--- |")
    for res in state.stage_results:
        mcp = res.mcp_server or "local/pyansys"
        summary = res.summary.replace("|", "/").replace("\n", " ")
        lines.append(f"| `{res.stage_id}` | `{res.domain}` | {res.agent_name} | `{res.status.value}` | `{mcp}` | {summary} |")
    lines.append("")

    if state.gate_decisions:
        lines.extend(["## Human-in-the-Loop Gate Audit Log", ""])
        lines.append("| Stage | Action | Approved | Decided By | Reason |")
        lines.append("| :--- | :--- | :--- | :--- | :--- |")
        for gd in state.gate_decisions:
            lines.append(
                f"| `{gd.stage_id}` | `{gd.action}` | `{gd.approved}` | `{gd.decided_by}` | {gd.reason} |"
            )
        lines.append("")

    scripts = [s for res in state.stage_results for s in res.generated_scripts]
    if scripts:
        lines.extend(["## Generated Scripts & Artifacts", ""])
        for s in scripts:
            lines.append(f"- `{s}`")
        lines.append("")

    lines.extend(["## Verification & Validation (`STRICT_REAL_SOLVE`)", ""])
    lines.append(state.verification.summary or "Not evaluated.")
    lines.append("")
    if state.verification.checks:
        lines.append("| Check | Passed | Severity | Measured | Threshold | Message |")
        lines.append("| :--- | :--- | :--- | :--- | :--- | :--- |")
        for chk in state.verification.checks:
            lines.append(
                f"| `{chk.name}` | `{chk.passed}` | `{chk.severity}` | `{chk.measured}` | `{chk.threshold}` | {chk.message} |"
            )
        lines.append("")

    return "\n".join(lines)


def write_run_reports(state: RunState, spec: WorkflowSpec) -> tuple[Path, Path]:
    """Write Markdown and JSON dossiers inside `<run_dir>/reports/`."""
    reports_dir = Path(state.run_dir) / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    md_path = reports_dir / "cae_report.md"
    json_path = reports_dir / "cae_report.json"
    md_path.write_text(generate_markdown_report(state, spec), encoding="utf-8")
    json_path.write_text(state.model_dump_json(indent=2), encoding="utf-8")
    return md_path, json_path
