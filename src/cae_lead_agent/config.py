"""Configuration and default policy loader for the ANSYS 2026 R1 CAE Lead Agent."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ApprovalPolicy = Literal["gated", "advisory", "autonomous_working_copy"]
LLMProvider = Literal["none", "openai", "openai_compatible", "gemini", "anthropic"]

DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[2]


class AgentSettings(BaseSettings):
    """Runtime settings loaded from environment variables and optional `.env` file."""

    model_config = SettingsConfigDict(
        env_prefix="CAE_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    repo_root: Path = Field(default=DEFAULT_REPO_ROOT)
    ansys_version: str = Field(default="261")
    ansys_root: Path = Field(default_factory=lambda: Path(os.environ.get("AWP_ROOT261", r"D:\ANSYS Inc\v261")))
    license_file: str = Field(default_factory=lambda: os.environ.get("ANSYSLMD_LICENSE_FILE", ""))

    workspace_runs_dir: Path = Field(default=Path("runs"))
    approval_policy: ApprovalPolicy = Field(default="gated")
    default_fos_target: float = Field(default=1.5, gt=0.0)
    equilibrium_tol_pct: float = Field(default=1.0, gt=0.0)
    max_solver_cores: int = Field(default=4, ge=1)

    mechanical_ip: str = Field(default="127.0.0.1")
    mechanical_port: int = Field(default=10000, ge=1, le=65535)
    mapdl_ip: str = Field(default="127.0.0.1")
    mapdl_port: int = Field(default=50052, ge=1, le=65535)
    geometry_host: str = Field(default="localhost")
    geometry_port: int = Field(default=50051, ge=1, le=65535)

    llm_provider: LLMProvider = Field(default="none")
    llm_model: str = Field(default="")
    llm_base_url: str = Field(default="")
    llm_api_key: str = Field(default="")

    @property
    def venv_scripts_dir(self) -> Path:
        """Return the Windows/POSIX virtual environment scripts directory."""
        win_scripts = self.repo_root / ".venv" / "Scripts"
        if win_scripts.exists():
            return win_scripts
        return self.repo_root / ".venv" / "bin"

    @property
    def resolved_runs_dir(self) -> Path:
        """Return absolute path to the runs directory."""
        if self.workspace_runs_dir.is_absolute():
            return self.workspace_runs_dir
        return (self.repo_root / self.workspace_runs_dir).resolve()

    @property
    def defaults_yaml_path(self) -> Path:
        """Return path to `configs/workflow_defaults.yaml`."""
        return self.repo_root / "configs" / "workflow_defaults.yaml"

    @property
    def mcp_config_path(self) -> Path:
        """Return path to `configs/mcp_config.json`."""
        return self.repo_root / "configs" / "mcp_config.json"

    def resolve_llm_api_key(self) -> str:
        """Resolve LLM API key without hardcoding secrets."""
        if self.llm_api_key:
            return self.llm_api_key
        if self.llm_provider in ("openai", "openai_compatible"):
            return os.environ.get("OPENAI_API_KEY", "")
        if self.llm_provider == "gemini":
            return os.environ.get("GEMINI_API_KEY", "") or os.environ.get("GOOGLE_API_KEY", "")
        if self.llm_provider == "anthropic":
            return os.environ.get("ANTHROPIC_API_KEY", "")
        return ""

    def load_defaults(self) -> dict[str, Any]:
        """Load YAML workflow defaults if present."""
        path = self.defaults_yaml_path
        if not path.is_file():
            return {}
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}

    def ansys_env(self) -> dict[str, str]:
        """Build environment mapping for spawning ANSYS MCP servers and tools."""
        env = dict(os.environ)
        env[f"AWP_ROOT{self.ansys_version}"] = str(self.ansys_root)
        if self.license_file:
            env["ANSYSLMD_LICENSE_FILE"] = self.license_file
        return env
