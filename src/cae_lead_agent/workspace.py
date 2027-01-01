"""Isolated run workspace management and non-destructive working-copy utilities."""

from __future__ import annotations

import hashlib
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path

from cae_lead_agent.config import AgentSettings
from cae_lead_agent.models import RunState, WorkflowSpec

STATE_FILENAME = "state.json"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def create_run_id(workflow_name: str) -> str:
    slug = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in workflow_name.lower())
    slug = slug.strip("_")[:32] or "cae_run"
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    short = uuid.uuid4().hex[:6]
    return f"{ts}_{slug}_{short}"


def init_run_workspace(
    settings: AgentSettings,
    spec: WorkflowSpec,
    dry_run: bool = True,
) -> RunState:
    """Create an isolated run folder with working copies of all existing source files."""
    run_id = create_run_id(spec.name)
    run_dir = settings.resolved_runs_dir / run_id
    for sub in ("inputs", "scripts", "artifacts", "logs", "reports"):
        (run_dir / sub).mkdir(parents=True, exist_ok=True)

    working_copies: dict[str, str] = {}
    for src_str in spec.source_files:
        src = Path(src_str)
        if not src.is_absolute():
            src = (settings.repo_root / src).resolve()
        if src.is_file():
            dst = run_dir / "inputs" / src.name
            shutil.copy2(src, dst)
            if _sha256(src) != _sha256(dst):
                raise IOError(f"Working-copy hash mismatch for {src} -> {dst}")
            working_copies[str(src)] = str(dst)

    state = RunState(
        run_id=run_id,
        workflow_name=spec.name,
        run_dir=str(run_dir),
        approval_policy=settings.approval_policy,
        dry_run=dry_run,
        working_copies=working_copies,
    )
    save_run_state(state)
    (run_dir / "workflow_spec.json").write_text(spec.model_dump_json(indent=2), encoding="utf-8")
    return state


def save_run_state(state: RunState) -> Path:
    """Persist `state.json` atomically inside the run directory."""
    state.touch()
    run_dir = Path(state.run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    target = run_dir / STATE_FILENAME
    tmp = run_dir / f"{STATE_FILENAME}.tmp"
    tmp.write_text(state.model_dump_json(indent=2), encoding="utf-8")
    tmp.replace(target)
    return target


def load_run_state(run_dir: Path) -> RunState:
    """Load persisted run state from a run directory."""
    state_path = run_dir / STATE_FILENAME
    if not state_path.is_file():
        raise FileNotFoundError(f"Run state not found: {state_path}")
    return RunState.model_validate_json(state_path.read_text(encoding="utf-8"))


def load_workflow_spec(run_dir: Path) -> WorkflowSpec:
    """Load the snapshot workflow spec saved at run initialization."""
    spec_path = run_dir / "workflow_spec.json"
    if not spec_path.is_file():
        raise FileNotFoundError(f"Workflow spec snapshot not found: {spec_path}")
    return WorkflowSpec.model_validate_json(spec_path.read_text(encoding="utf-8"))


def list_runs(settings: AgentSettings) -> list[RunState]:
    """Return all recorded runs ordered newest first."""
    runs_dir = settings.resolved_runs_dir
    if not runs_dir.is_dir():
        return []
    items: list[RunState] = []
    for child in runs_dir.iterdir():
        state_file = child / STATE_FILENAME
        if child.is_dir() and state_file.is_file():
            try:
                items.append(load_run_state(child))
            except Exception:
                continue
    items.sort(key=lambda s: s.created_at, reverse=True)
    return items
