"""Provider-agnostic LLM adapter (Gemini, OpenAI, Anthropic, or OpenAI-compatible)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx

from cae_lead_agent.config import AgentSettings


@dataclass
class LLMResponse:
    """Normalized LLM completion output."""

    text: str
    provider: str
    model: str
    raw: dict[str, Any] | None = None


class LLMClient:
    """Minimal zero-extra-dependency HTTP adapter for pluggable LLM backends."""

    def __init__(self, settings: AgentSettings, timeout_s: float = 60.0) -> None:
        self.settings = settings
        self.timeout_s = timeout_s

    @property
    def enabled(self) -> bool:
        if self.settings.llm_provider == "none":
            return False
        if self.settings.llm_provider == "openai_compatible":
            return bool(self.settings.llm_base_url)
        return bool(self.settings.resolve_llm_api_key())

    async def complete(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        """Send a single-turn reasoning request to the configured LLM backend."""
        provider = self.settings.llm_provider
        if provider == "none":
            raise RuntimeError(
                "LLM provider is set to 'none'. Configure CAE_LLM_PROVIDER in .env "
                "or run in deterministic/offline mode."
            )
        if provider in ("openai", "openai_compatible"):
            return await self._call_openai_compat(system_prompt, user_prompt)
        if provider == "gemini":
            return await self._call_gemini(system_prompt, user_prompt)
        if provider == "anthropic":
            return await self._call_anthropic(system_prompt, user_prompt)
        raise ValueError(f"Unsupported LLM provider: {provider}")

    async def _call_openai_compat(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        api_key = self.settings.resolve_llm_api_key()
        base_url = (self.settings.llm_base_url or "https://api.openai.com/v1").rstrip("/")
        model = self.settings.llm_model or "gpt-4o-mini"
        headers: dict[str, str] = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.1,
        }
        async with httpx.AsyncClient(timeout=self.timeout_s) as client:
            resp = await client.post(f"{base_url}/chat/completions", headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
        text = data["choices"][0]["message"]["content"]
        return LLMResponse(text=text, provider=self.settings.llm_provider, model=model, raw=data)

    async def _call_gemini(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        api_key = self.settings.resolve_llm_api_key()
        if not api_key:
            raise RuntimeError("Missing GEMINI_API_KEY / GOOGLE_API_KEY / CAE_LLM_API_KEY.")
        model = self.settings.llm_model or "gemini-2.5-flash"
        base_url = (self.settings.llm_base_url or "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
        url = f"{base_url}/models/{model}:generateContent"
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"parts": [{"text": user_prompt}]}],
            "generationConfig": {"temperature": 0.1},
        }
        async with httpx.AsyncClient(timeout=self.timeout_s) as client:
            resp = await client.post(url, params={"key": api_key}, json=payload)
            resp.raise_for_status()
            data = resp.json()
        candidates = data.get("candidates", [])
        text = ""
        if candidates:
            parts = candidates[0].get("content", {}).get("parts", [])
            text = "".join(part.get("text", "") for part in parts)
        return LLMResponse(text=text, provider="gemini", model=model, raw=data)

    async def _call_anthropic(self, system_prompt: str, user_prompt: str) -> LLMResponse:
        api_key = self.settings.resolve_llm_api_key()
        if not api_key:
            raise RuntimeError("Missing ANTHROPIC_API_KEY / CAE_LLM_API_KEY.")
        model = self.settings.llm_model or "claude-sonnet-4-20250514"
        base_url = (self.settings.llm_base_url or "https://api.anthropic.com/v1").rstrip("/")
        headers = {
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        payload = {
            "model": model,
            "max_tokens": 2048,
            "system": system_prompt,
            "messages": [{"role": "user", "content": user_prompt}],
        }
        async with httpx.AsyncClient(timeout=self.timeout_s) as client:
            resp = await client.post(f"{base_url}/messages", headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
        content = data.get("content", [])
        text = "".join(block.get("text", "") for block in content if block.get("type") == "text")
        return LLMResponse(text=text, provider="anthropic", model=model, raw=data)
