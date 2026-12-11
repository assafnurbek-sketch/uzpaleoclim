"""Request-size, output-token, and timeout safeguards for UzPaC AI calls.

This module is provider-neutral and makes no network requests. Provider adapters
can use these helpers before sending prompts to external AI services.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Mapping, Optional


@dataclass(frozen=True)
class GenerationLimits:
    max_prompt_chars: int = 30000
    max_output_tokens: int = 2048
    timeout_seconds: float = 45.0


def _read_int(
    env: Mapping[str, str],
    name: str,
    default: int,
    *,
    minimum: int,
    maximum: int,
) -> int:
    raw = str(env.get(name, default)).strip()
    try:
        value = int(raw)
    except (TypeError, ValueError):
        raise ValueError("{} must be an integer.".format(name)) from None
    if not minimum <= value <= maximum:
        raise ValueError(
            "{} must be between {} and {}.".format(name, minimum, maximum)
        )
    return value


def _read_timeout(
    env: Mapping[str, str],
    name: str = "AI_TIMEOUT_SECONDS",
    default: float = 45.0,
) -> float:
    raw = str(env.get(name, default)).strip()
    try:
        value = float(raw)
    except (TypeError, ValueError):
        raise ValueError("{} must be a positive number.".format(name)) from None
    if not 1.0 <= value <= 180.0:
        raise ValueError("{} must be between 1 and 180 seconds.".format(name))
    return value


def load_generation_limits(
    environ: Optional[Mapping[str, str]] = None,
) -> GenerationLimits:
    """Load bounded request limits from server environment variables.

    Supported settings:
      AI_MAX_PROMPT_CHARS: 1..200000 (default 30000)
      AI_MAX_OUTPUT_TOKENS: 1..8192 (default 2048)
      AI_TIMEOUT_SECONDS: 1..180 (default 45)
    """
    env = os.environ if environ is None else environ
    return GenerationLimits(
        max_prompt_chars=_read_int(
            env, "AI_MAX_PROMPT_CHARS", 30000, minimum=1, maximum=200000
        ),
        max_output_tokens=_read_int(
            env, "AI_MAX_OUTPUT_TOKENS", 2048, minimum=1, maximum=8192
        ),
        timeout_seconds=_read_timeout(env),
    )


def validate_generation_input(
    prompt: str,
    *,
    system_instruction: str = "",
    limits: Optional[GenerationLimits] = None,
) -> None:
    """Reject empty, malformed, or oversized prompt inputs before API calls."""
    active_limits = limits or load_generation_limits()

    if not isinstance(prompt, str):
        raise TypeError("prompt must be a string.")
    if not prompt.strip():
        raise ValueError("prompt must not be empty.")
    if not isinstance(system_instruction, str):
        raise TypeError("system_instruction must be a string.")

    total_chars = len(prompt) + len(system_instruction)
    if total_chars > active_limits.max_prompt_chars:
        raise ValueError(
            "Combined prompt and system instruction exceed the {} character limit."
            .format(active_limits.max_prompt_chars)
        )


def validate_output_token_limit(
    max_output_tokens: int,
    *,
    limits: Optional[GenerationLimits] = None,
) -> int:
    """Validate a requested output-token budget against the configured ceiling."""
    active_limits = limits or load_generation_limits()
    if isinstance(max_output_tokens, bool) or not isinstance(max_output_tokens, int):
        raise TypeError("max_output_tokens must be an integer.")
    if not 1 <= max_output_tokens <= active_limits.max_output_tokens:
        raise ValueError(
            "max_output_tokens must be between 1 and {}.".format(
                active_limits.max_output_tokens
            )
        )
    return max_output_tokens
