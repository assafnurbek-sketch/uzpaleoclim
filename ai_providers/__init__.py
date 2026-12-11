"""Factory and public exports for UzPaC AI providers.

The factory performs configuration checks only. It does not call an AI API;
network access occurs only when the returned provider's generate() is called.
"""

from __future__ import annotations

from typing import Mapping, Optional

from .base import AIProvider, ProviderConfig, load_provider_config


def create_provider(environ: Optional[Mapping[str, str]] = None) -> Optional[AIProvider]:
    """Create the configured provider, or return None when AI is disabled.

    Set AI_PROVIDER to 'openai', 'gemini', or 'none'. Credentials are read
    only by the server-side configuration loader from environment variables.
    """
    config: ProviderConfig = load_provider_config(environ)

    if config.status == "not_configured":
        return None
    if config.status == "unsupported_provider":
        raise ValueError("Unsupported AI_PROVIDER value: {!r}.".format(config.provider))
    if config.status == "missing_api_key":
        raise RuntimeError(
            "AI provider {!r} is selected but its API key is missing.".format(
                config.provider
            )
        )
    if not config.configured:
        raise RuntimeError("AI provider configuration is not ready.")

    if config.provider == "openai":
        from .openai_provider import OpenAIProvider

        return OpenAIProvider(environ=environ)
    if config.provider == "gemini":
        from .gemini_provider import GeminiProvider

        return GeminiProvider(environ=environ)

    # Defensive fallback if a future provider is added to base.py but not here.
    raise ValueError("No adapter is registered for provider {!r}.".format(config.provider))


__all__ = [
    "AIProvider",
    "ProviderConfig",
    "load_provider_config",
    "create_provider",
]
