"""Google Gemini API adapter for UzPaC.

Uses the Gemini Developer API REST endpoint and server-side GEMINI_API_KEY.
No network request is made until generate() is explicitly called.
"""

from __future__ import annotations

import json
import os
from typing import Optional
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from .base import AIProvider, load_provider_config
from .limits import (
    load_generation_limits,
    validate_generation_input,
    validate_output_token_limit,
)


class GeminiProvider(AIProvider):
    """Synchronous Gemini adapter implementing the shared AIProvider contract."""

    provider_name = "gemini"
    endpoint_template = (
        "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    )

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
            raise RuntimeError("AI_PROVIDER must be set to 'gemini'.")
        if not config.configured or not config.api_key:
            raise RuntimeError("Gemini provider is not configured: API key is missing.")

        self._api_key = config.api_key
        self.model = (model or env.get("GEMINI_MODEL", "gemini-2.5-flash")).strip()
        if not self.model:
            raise ValueError("GEMINI_MODEL must not be empty.")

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
        """Send a bounded prompt to Gemini generateContent and return its text."""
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
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": prompt}],
                }
            ],
            "generationConfig": {
                "maxOutputTokens": output_limit,
            },
        }
        if system_instruction.strip():
            payload["systemInstruction"] = {
                "parts": [{"text": system_instruction.strip()}]
            }

        request_body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        endpoint = self.endpoint_template.format(model=quote(self.model, safe=""))
        request = Request(
            endpoint,
            data=request_body,
            headers={
                "x-goog-api-key": self._api_key,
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
                "Gemini API request failed with HTTP status {}.".format(exc.code)
            ) from None
        except URLError:
            raise RuntimeError("Could not connect to the Gemini API.") from None
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise RuntimeError("Gemini API returned an invalid JSON response.") from None

        candidates = response_data.get("candidates", [])
        chunks = []
        if isinstance(candidates, list):
            for candidate in candidates:
                if not isinstance(candidate, dict):
                    continue
                content = candidate.get("content", {})
                if not isinstance(content, dict):
                    continue
                parts = content.get("parts", [])
                if not isinstance(parts, list):
                    continue
                for part in parts:
                    if (
                        isinstance(part, dict)
                        and isinstance(part.get("text"), str)
                        and part["text"].strip()
                    ):
                        chunks.append(part["text"])

        result = "\n".join(chunks).strip()
        if not result:
            prompt_feedback = response_data.get("promptFeedback", {})
            block_reason = (
                prompt_feedback.get("blockReason")
                if isinstance(prompt_feedback, dict)
                else None
            )
            if block_reason:
                raise RuntimeError(
                    "Gemini did not generate text because the prompt was blocked."
                )
            raise RuntimeError("Gemini API response contained no generated text.")
        return result
