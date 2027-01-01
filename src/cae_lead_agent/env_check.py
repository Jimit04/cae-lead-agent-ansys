"""Real ANSYS 2026 R1 installation, license endpoint, and PyAnsys package audit."""

from __future__ import annotations

import importlib.metadata
import socket
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from cae_lead_agent.config import AgentSettings

EXPECTED_PYANSYS_PACKAGES = [
    "ansys-common-mcp",
    "ansys-geometry-mcp",
    "ansys-mapdl-mcp",
    "ansys-mechanical-mcp",
    "ansys-geometry-core",
    "ansys-mechanical-core",
    "ansys-mapdl-core",
    "ansys-dpf-core",
    "ansys-dpf-post",
    "ansys-optislang-core",
    "ansys-workbench-core",
    "ansys-acp-core",
    "ansys-systemcoupling-core",
    "ansys-meshing-prime",
    "pyvista",
    "mcp",
    "fastmcp",
]

DEFAULT_BINARIES: dict[str, str] = {
    "mapdl": "ansys/bin/winx64/MAPDL.exe",
    "ansys_exec": "ansys/bin/winx64/ANSYS261.exe",
    "workbench": "Framework/bin/Win64/RunWB2.exe",
    "mechanical": "aisol/bin/winx64/AnsysWBU.exe",
    "spaceclaim": "scdm/SpaceClaim.exe",
    "geometry_service": "GeometryService/Presentation.ApiServerCoreService.exe",
    "dpf_grpc": "dpf/bin/winx64/Ans.Dpf.Grpc.bat",
    "optislang": "optiSLang/optislang.exe",
    "optislang_python": "optiSLang/optislang-python.cmd",
    "acp": "ACP/ACP.exe",
    "acp_grpc": "ACP/acp_grpcserver.exe",
    "system_coupling": "SystemCoupling/bin/systemcoupling.bat",
}


class LicenseEndpointStatus(BaseModel):
    spec: str
    reachable: bool
    detail: str = ""


class EnvironmentReport(BaseModel):
    ansys_root: str
    ansys_root_exists: bool
    ansys_version: str
    binaries: dict[str, dict[str, Any]] = Field(default_factory=dict)
    mcp_executables: dict[str, dict[str, Any]] = Field(default_factory=dict)
    packages: dict[str, str | None] = Field(default_factory=dict)
    license_env: str = ""
    license_probes: list[LicenseEndpointStatus] = Field(default_factory=list)
    llm_provider: str = "none"
    llm_configured: bool = False

    @property
    def ready_for_fea(self) -> bool:
        return (
            self.binaries.get("mapdl", {}).get("exists", False)
            and self.binaries.get("mechanical", {}).get("exists", False)
            and self.mcp_executables.get("ansys-mechanical", {}).get("exists", False)
            and self.mcp_executables.get("ansys-mapdl", {}).get("exists", False)
        )


def _probe_tcp(spec: str, timeout_s: float = 0.8) -> LicenseEndpointStatus:
    """Test TCP connectivity to a FlexLM `port@host` endpoint."""
    raw = spec.strip()
    if not raw:
        return LicenseEndpointStatus(spec=spec, reachable=False, detail="empty")
    if "@" not in raw:
        return LicenseEndpointStatus(spec=raw, reachable=False, detail="not host@port format")
    port_str, host = raw.split("@", 1)
    try:
        port = int(port_str)
    except ValueError:
        return LicenseEndpointStatus(spec=raw, reachable=False, detail=f"invalid port: {port_str}")
    try:
        with socket.create_connection((host, port), timeout=timeout_s):
            return LicenseEndpointStatus(spec=raw, reachable=True, detail="tcp_ok")
    except OSError as exc:
        return LicenseEndpointStatus(spec=raw, reachable=False, detail=str(exc))


def _get_pkg_version(name: str) -> str | None:
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return None


def audit_environment(settings: AgentSettings, probe_license: bool = True) -> EnvironmentReport:
    """Audit local ANSYS 2026 R1 installation, venv MCP servers, and license endpoints."""
    defaults = settings.load_defaults()
    binary_map = defaults.get("ansys", {}).get("binaries", DEFAULT_BINARIES)
    if not isinstance(binary_map, dict):
        binary_map = DEFAULT_BINARIES

    root = settings.ansys_root
    binaries: dict[str, dict[str, Any]] = {}
    for key, rel_path in binary_map.items():
        full_path = root / rel_path
        binaries[key] = {"path": str(full_path), "exists": full_path.exists()}

    scripts_dir = settings.venv_scripts_dir
    mcp_map = {
        "ansys-mechanical": "ansys-mechanical-mcp.exe",
        "ansys-mapdl": "ansys-mapdl-mcp.exe",
        "ansys-geometry": "pyansys-geometry-mcp.exe",
    }
    mcp_executables: dict[str, dict[str, Any]] = {}
    for key, exe_name in mcp_map.items():
        exe_path = scripts_dir / exe_name
        if not exe_path.exists():
            alt = Path(str(exe_path).removesuffix(".exe"))
            if alt.exists():
                exe_path = alt
        mcp_executables[key] = {"path": str(exe_path), "exists": exe_path.exists()}

    packages = {pkg: _get_pkg_version(pkg) for pkg in EXPECTED_PYANSYS_PACKAGES}

    license_probes: list[LicenseEndpointStatus] = []
    if probe_license and settings.license_file:
        for entry in settings.license_file.split(";"):
            if entry.strip():
                license_probes.append(_probe_tcp(entry.strip()))

    llm_configured = settings.llm_provider != "none" and (
        settings.llm_provider == "openai_compatible" or bool(settings.resolve_llm_api_key())
    )

    return EnvironmentReport(
        ansys_root=str(root),
        ansys_root_exists=root.is_dir(),
        ansys_version=settings.ansys_version,
        binaries=binaries,
        mcp_executables=mcp_executables,
        packages=packages,
        license_env=settings.license_file,
        license_probes=license_probes,
        llm_provider=settings.llm_provider,
        llm_configured=llm_configured,
    )
