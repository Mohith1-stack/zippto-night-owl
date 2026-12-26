from __future__ import annotations

import json
from typing import Any, Dict, Optional
from urllib.parse import urlparse

import httpx

from app.core.config import settings
from app.services.ai_providers.base import (
    AIMalformedResponseError,
    AIProviderError,
    AIProviderStatus,
    AIProviderTimeoutError,
    AIProviderUnavailableError,
    BaseAIProvider,
)


class OpenAICompatibleProvider(BaseAIProvider):
    """
    OpenAI-compatible REST chat completions client configured via environment variables.
    Falls back cleanly when AI_PROVIDER=none or credentials are absent.
    """

    def __init__(
        self,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        timeout_seconds: Optional[int] = None,
        max_tokens: Optional[int] = None,
    ) -> None:
        self.provider = (provider if provider is not None else settings.AI_PROVIDER).strip().lower()
        self.model = (model if model is not None else settings.AI_MODEL).strip()
        self.base_url = (base_url if base_url is not None else settings.AI_BASE_URL).strip().rstrip("/")
        self.api_key = (api_key if api_key is not None else settings.AI_API_KEY).strip()
        self.timeout_seconds = int(timeout_seconds if timeout_seconds is not None else settings.AI_TIMEOUT_SECONDS)
        self.max_tokens = int(max_tokens if max_tokens is not None else settings.AI_MAX_TOKENS)

    def _is_enabled(self) -> tuple[bool, str]:
        if self.provider in {"", "none", "disabled", "deterministic"}:
            return (
                False,
                "AI_PROVIDER is not configured (set AI_PROVIDER=openai_compatible, AI_BASE_URL, AI_API_KEY, and AI_MODEL to enable LLM phrasing). Deterministic analytics tools remain active.",
            )
        if not self.base_url:
            return False, "AI_BASE_URL is empty. Deterministic analytics tools remain active."
        if self.provider in {"openai", "openai_compatible"} and not self.api_key:
            return (
                False,
                "AI_API_KEY is not configured. Set AI_API_KEY in environment variables for external inference; deterministic analytics tools remain active.",
            )
        return True, f"Configured {self.provider} provider ({self.model})."

    def get_status(self) -> AIProviderStatus:
        enabled, detail = self._is_enabled()
        host = urlparse(self.base_url).netloc or None if self.base_url else None
        return AIProviderStatus(
            configured=enabled,
            provider=self.provider or "none",
            model=self.model or "none",
            base_url_host=host,
            available=enabled,
            mode="llm_enhanced" if enabled else "deterministic_tools_only",
            detail=detail,
        )

    def complete_json(self, system_prompt: str, user_payload: Dict[str, Any]) -> Dict[str, Any]:
        enabled, detail = self._is_enabled()
        if not enabled:
            raise AIProviderUnavailableError(detail)

        headers: Dict[str, str] = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        body: Dict[str, Any] = {
            "model": self.model,
            "temperature": 0.0,
            "max_tokens": self.max_tokens,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)},
            ],
        }

        try:
            with httpx.Client(timeout=float(self.timeout_seconds), trust_env=False) as client:
                resp = client.post(f"{self.base_url}/chat/completions", headers=headers, json=body)
        except httpx.TimeoutException as exc:
            raise AIProviderTimeoutError(f"LLM request timed out after {self.timeout_seconds}s") from exc
        except httpx.HTTPError as exc:
            raise AIProviderError(f"LLM HTTP transport error: {exc}") from exc

        if resp.status_code >= 400:
            raise AIProviderError(f"LLM provider returned HTTP {resp.status_code}")

        try:
            raw = resp.json()
            content = raw["choices"][0]["message"]["content"]
            if not isinstance(content, str):
                raise ValueError("choices[0].message.content must be a string")
            parsed = json.loads(content)
            if not isinstance(parsed, dict):
                raise ValueError("Model JSON output must be an object")
            return parsed
        except (ValueError, KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
            raise AIMalformedResponseError(f"Malformed LLM JSON response: {exc}") from exc
