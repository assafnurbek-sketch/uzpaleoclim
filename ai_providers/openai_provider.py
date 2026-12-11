"""OpenAI Responses API adapter for UzPaC.

The adapter uses only server-side environment configuration and Python's
standard library. It performs no request until generate() is explicitly called.
"""

from __future__ import annotations

import json
import os
from typing import Optional
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .base import AIProvider, load_provider_config
from .limits import (
    load_generation_limits,
    validate_generation_input,
    validate_output_token_limit,
)


class OpenAIProvider(AIProvider):
    """Synchronous OpenAI adapter implementing the shared AIProvider contract."""

    provider_name = "openai"
    endpoint = "https://api.openai.com/v1/responses"

    def __init__(
        self,
        *,
        model: Optional[str] = None,
        timeout: Optional[float] = None,
        environ=None,
    ) -> None:
        env = os.environ if environ is None else environ
        config = load_provider_config(env)
        if config.provider != self.provider_name:
            raise RuntimeError("AI_PROVIDER must be set to 'openai'.")
        if not config.configured or not config.api_key:
            raise RuntimeError("OpenAI provider is not configured: API key is missing.")

        self._api_key = config.api_key
        self.model = (model or env.get("OPENAI_MODEL", "gpt-4.1-mini")).strip()
        if not self.model:
            raise ValueError("OPENAI_MODEL must not be empty.")

        self.limits = load_generation_limits(env)
        try:
            self.timeout = float(
                timeout if timeout is not None else self.limits.timeout_seconds
            )
        except (TypeError, ValueError):
            raise ValueError("timeout must be a positive number.") from None
        if not 1.0 <= self.timeout <= 180.0:
            raise ValueError("timeout must be between 1 and 180 seconds.")

    def generate(
        self,
        prompt: str,
        *,
        system_instruction: str = "",
        max_output_tokens: Optional[int] = None,
    ) -> str:
        """Send a bounded prompt to Responses API and return generated text."""
        validate_generation_input(
            prompt, system_instruction=system_instruction, limits=self.limits
        )
        output_limit = validate_output_token_limit(
            self.limits.max_output_tokens
            if max_output_tokens is None
            else max_output_tokens,
            limits=self.limits,
        )

        payload = {
            "model": self.model,
            "input": prompt,
            "max_output_tokens": output_limit,
        }
        if system_instruction.strip():
            payload["instructions"] = system_instruction.strip()

        request_body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = Request(
            self.endpoint,
            data=request_body,
            headers={
                "Authorization": "Bearer " + self._api_key,
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            method="POST",
        )

        try:
            with urlopen(request, timeout=self.timeout) as response:
                response_data = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            raise RuntimeError(
                "OpenAI API request failed with HTTP status {}.".format(exc.code)
            ) from None
        except URLError:
            raise RuntimeError("Could not connect to the OpenAI API.") from None
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise RuntimeError("OpenAI API returned an invalid JSON response.") from None

        output_text = response_data.get("output_text")
        if isinstance(output_text, str) and output_text.strip():
            return output_text.strip()

        chunks = []
        for item in response_data.get("output", []):
            if not isinstance(item, dict):
                continue
            for part in item.get("content", []):
                if (
                    isinstance(part, dict)
                    and part.get("type") == "output_text"
                    and isinstance(part.get("text"), str)
                ):
                    chunks.append(part["text"])

        result = "\n".join(chunk for chunk in chunks if chunk.strip()).strip()
        if not result:
            raise RuntimeError("OpenAI API response contained no generated text.")
        return result
