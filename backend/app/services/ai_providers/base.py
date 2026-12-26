from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
from pydantic import BaseModel


class AIProviderError(Exception):
    """Base error for AI provider failures."""


class AIProviderUnavailableError(AIProviderError):
    """Raised when no external/local LLM provider is configured."""


class AIProviderTimeoutError(AIProviderError):
    """Raised when the LLM provider times out."""


class AIMalformedResponseError(AIProviderError):
    """Raised when the LLM provider returns unparseable or invalid JSON."""


class AIProviderStatus(BaseModel):
    configured: bool
    provider: str
    model: str
    base_url_host: Optional[str] = None
    available: bool
    mode: str  # "llm_enhanced" | "deterministic_tools_only"
    detail: str


class BaseAIProvider(ABC):
    """Provider-independent interface for optional LLM planning and narrative generation."""

    @abstractmethod
    def get_status(self) -> AIProviderStatus:
        raise NotImplementedError

    @abstractmethod
    def complete_json(self, system_prompt: str, user_payload: Dict[str, Any]) -> Dict[str, Any]:
        """Request a structured JSON object from the provider, raising typed errors on failure."""
        raise NotImplementedError
