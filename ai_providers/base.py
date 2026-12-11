"""Provider-neutral configuration and interface for UzPaC AI integrations.

This module deliberately makes no network requests. API credentials are read only
from server-side environment variables and are never included in status output.
"""

from __future__ import annotations

import os
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Mapping, Optional


_SUPPORTED_PROVIDERS = {
    "openai": "OPENAI_API_KEY",
    "gemini": "GEMINI_API_KEY",
}


@dataclass(frozen=True)
class ProviderConfig:
    """Safe provider configuration; the secret is excluded from repr."""

    provider: str
    configured: bool
    status: str
    api_key: Optional[str] = field(default=None, repr=False, compare=False)


def load_provider_config(
    environ: Optional[Mapping[str, str]] = None,
) -> ProviderConfig:
    """Read provider selection and its key from server environment variables.

    AI_PROVIDER may be 'openai', 'gemini', or unset/'none'. The API key is
    never read from request parameters, files, or frontend-provided values.
    """
    env = os.environ if environ is None else environ
    provider = str(env.get("AI_PROVIDER", "none")).strip().lower() or "none"

    if provider == "none":
        return ProviderConfig(
            provider="none",
            configured=False,
            status="not_configured",
        )

    key_name = _SUPPORTED_PROVIDERS.get(provider)
    if key_name is None:
        return ProviderConfig(
            provider=provider,
            configured=False,
            status="unsupported_provider",
        )

    api_key = str(env.get(key_name, "")).strip()
    if not api_key:
        return ProviderConfig(
            provider=provider,
            configured=False,
            status="missing_api_key",
        )

    return ProviderConfig(
        provider=provider,
        configured=True,
        status="ready",
        api_key=api_key,
    )


class AIProvider(ABC):
    """Common interface implemented by concrete provider adapters."""

    provider_name: str

    @abstractmethod
    def generate(self, prompt: str, *, system_instruction: str = "") -> str:
        """Generate text from a prompt using a configured provider."""
        raise NotImplementedError
