"""Registry and stdio MCP client bridge for the installed PyAnsys MCP servers."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from cae_lead_agent.config import AgentSettings


@dataclass(frozen=True)
class MCPServerDescriptor:
    """Metadata describing a local PyAnsys MCP server."""

    name: str
    executable: str
    default_args: list[str] = field(default_factory=list)
    launches_backend_on_startup: bool = False
    description: str = ""


def build_default_registry(settings: AgentSettings) -> dict[str, MCPServerDescriptor]:
    """Return descriptors for the three runnable PyAnsys MCP servers in `.venv`."""
    scripts = settings.venv_scripts_dir

    def _exe(name: str) -> str:
        win = scripts / f"{name}.exe"
        if win.exists():
            return str(win)
        posix = scripts / name
        return str(posix if posix.exists() else win)

    return {
        "ansys-mechanical": MCPServerDescriptor(
            name="ansys-mechanical",
            executable=_exe("ansys-mechanical-mcp"),
            default_args=["--transport", "stdio"],
            launches_backend_on_startup=False,
            description="PyMechanical MCP server (model tree, scripts, solve, export, logs).",
        ),
        "ansys-mapdl": MCPServerDescriptor(
            name="ansys-mapdl",
            executable=_exe("ansys-mapdl-mcp"),
            default_args=["--transport", "stdio"],
            launches_backend_on_startup=False,
            description="PyMAPDL MCP server (APDL commands, launch/connect, results, plots).",
        ),
        "ansys-geometry": MCPServerDescriptor(
            name="ansys-geometry",
            executable=_exe("pyansys-geometry-mcp"),
            default_args=["--transport", "stdio", "--mode", "core_service"],
            launches_backend_on_startup=True,
            description=(
                "PyAnsys Geometry MCP server (CAD repair, booleans, named selections). "
                "Note: launches GeometryService on startup unless --connect-to-existing-service is passed."
            ),
        ),
    }


def make_stdio_params(
    descriptor: MCPServerDescriptor,
    settings: AgentSettings,
    extra_args: list[str] | None = None,
) -> StdioServerParameters:
    """Build `StdioServerParameters` with ANSYS 2026 R1 environment variables."""
    args = list(descriptor.default_args)
    if extra_args:
        args.extend(extra_args)
    env = settings.ansys_env()
    env.setdefault("FASTMCP_CHECK_FOR_UPDATES", "off")
    env.setdefault("FASTMCP_SHOW_SERVER_BANNER", "false")
    return StdioServerParameters(
        command=descriptor.executable,
        args=args,
        env=env,
    )


async def probe_mcp_server(
    descriptor: MCPServerDescriptor,
    settings: AgentSettings,
    timeout_s: float = 20.0,
    extra_args: list[str] | None = None,
) -> dict[str, Any]:
    """Perform a real MCP `initialize` + `list_tools` handshake over stdio."""
    params = make_stdio_params(descriptor, settings, extra_args=extra_args)

    async def _run() -> dict[str, Any]:
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                init_result = await session.initialize()
                tools_result = await session.list_tools()
                tool_names = [t.name for t in tools_result.tools]
                server_info = getattr(init_result, "server_info", None) or getattr(
                    init_result, "serverInfo", None
                )
                protocol_ver = getattr(init_result, "protocol_version", None) or getattr(
                    init_result, "protocolVersion", ""
                )
                return {
                    "server": descriptor.name,
                    "ok": True,
                    "server_name": getattr(server_info, "name", ""),
                    "protocol_version": str(protocol_ver or ""),
                    "tool_count": len(tool_names),
                    "tools": tool_names,
                }

    try:
        return await asyncio.wait_for(_run(), timeout=timeout_s)
    except Exception as exc:
        return {
            "server": descriptor.name,
            "ok": False,
            "error": f"{type(exc).__name__}: {exc}",
            "tool_count": 0,
            "tools": [],
        }


async def call_mcp_tool_once(
    descriptor: MCPServerDescriptor,
    settings: AgentSettings,
    tool_name: str,
    arguments: dict[str, Any] | None = None,
    timeout_s: float = 60.0,
    extra_args: list[str] | None = None,
) -> dict[str, Any]:
    """Open a short-lived stdio MCP session and call a single tool safely."""
    params = make_stdio_params(descriptor, settings, extra_args=extra_args)

    async def _run() -> dict[str, Any]:
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                result = await session.call_tool(tool_name, arguments=arguments or {})
                content_blocks = []
                for item in getattr(result, "content", []) or []:
                    text = getattr(item, "text", None)
                    content_blocks.append(text if text is not None else str(item))
                is_err = bool(getattr(result, "is_error", False) or getattr(result, "isError", False))
                return {
                    "ok": not is_err,
                    "is_error": is_err,
                    "content": content_blocks,
                }

    return await asyncio.wait_for(_run(), timeout=timeout_s)
