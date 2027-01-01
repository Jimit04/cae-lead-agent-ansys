# CAE Lead Agent — ANSYS 2026 R1

Hybrid agentic CAE workflow system combining:
1. **Antigravity-native customizations**: Always-on workspace rules ([AGENTS.md](./AGENTS.md)), progressive-disclosure domain skills (`.agents/skills/`), and ready-to-merge PyAnsys MCP configuration ([configs/mcp_config.json](./configs/mcp_config.json)).
2. **Standalone Python multi-agent orchestrator (`cae-lead`)**: Declarative YAML workflows, isolated SHA-256 verified working copies, human-in-the-loop safety gates with pause/resume, provider-agnostic LLM planning (`none` / `openai` / `openai_compatible` / `gemini` / `anthropic`), real stdio MCP handshakes, deterministic `STRICT_REAL_SOLVE` V&V audits, and Markdown/JSON engineering dossiers.

## Installed ANSYS 2026 R1 Stack Verified

- Root: `D:\ANSYS Inc\v261` (`AWP_ROOT261`)
- Verified components: MAPDL, Mechanical (`AnsysWBU.exe`), Workbench (`RunWB2.exe`), SpaceClaim, Geometry Core Service (`Presentation.ApiServerCoreService.exe`), DPF (`Ans.Dpf.Grpc.bat`), optiSLang, ACP, Motion, System Coupling
- `.venv` PyAnsys MCP servers:
  - `ansys-mechanical-mcp.exe` (30 tools)
  - `ansys-mapdl-mcp.exe` (17 tools)
  - `pyansys-geometry-mcp.exe` (20 tools — **launches GeometryService on startup** unless `--connect-to-existing-service` is set)

## Quickstart

```powershell
# 1. Install package in editable mode inside the existing .venv (no extra deps needed)
.\.venv\Scripts\python.exe -m pip install -e . --no-build-isolation --no-deps

# 2. Audit ANSYS 2026 R1 binaries, .venv MCP executables, and license server
.\.venv\Scripts\cae-lead.exe doctor

# 3. Run real MCP stdio handshakes (safe servers: mechanical & mapdl)
.\.venv\Scripts\cae-lead.exe mcp-probe --server all-safe

# 4. Inspect an example workflow plan
.\.venv\Scripts\cae-lead.exe plan workflows\examples\static_structural_bracket.yaml

# 5. Execute a dry-run (generates runnable PyAnsys scripts + Markdown/JSON report)
.\.venv\Scripts\cae-lead.exe run workflows\examples\static_structural_bracket.yaml

# 6. Execute live with gated pauses (resumes via `cae-lead resume`)
.\.venv\Scripts\cae-lead.exe run workflows\examples\static_structural_bracket.yaml --live --non-interactive
.\.venv\Scripts\cae-lead.exe resume runs\<run_id> --approve-stage
```

## Optional LLM Configuration

Copy `.env.example` to `.env` (never commit `.env`) and set `CAE_LLM_PROVIDER` (`gemini`, `openai`, `anthropic`, or `openai_compatible` for Ollama/vLLM), `CAE_LLM_MODEL`, and the matching API key. Leaving `CAE_LLM_PROVIDER=none` runs cleanly in deterministic offline mode.

## Antigravity MCP Setup

Merge the entries from [configs/mcp_config.json](./configs/mcp_config.json) into your Antigravity global MCP configuration (`~/.gemini/config/mcp_config.json`) via the Plugins/MCP Servers UI to expose the three PyAnsys MCP servers directly to Antigravity sessions.
