"""Groq LLM client for CompareBite."""

from __future__ import annotations

import logging
import os
from typing import Optional

from dotenv import load_dotenv
from groq import Groq

from src.llm.prompts import SYSTEM_PROMPT

load_dotenv()
logger = logging.getLogger(__name__)

DEFAULT_MODEL = "llama-3.1-8b-instant"


class LLMClientError(RuntimeError):
    """Raised when a configured LLM request cannot be completed."""


class GroqLLMClient:
    """Wrapper around Groq chat completions with environment-based API key loading."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = DEFAULT_MODEL,
        client: Optional[Groq] = None,
    ) -> None:
        self.model = model
        self._api_key = api_key or os.getenv("GROQ_API_KEY")
        if client is not None:
            self._client: Optional[Groq] = client
        elif self._api_key:
            self._client = Groq(api_key=self._api_key)
        else:
            self._client = None
            logger.warning("GROQ_API_KEY is not set. LLM calls will return a fallback message.")

    @property
    def is_available(self) -> bool:
        """Return True if the Groq client is configured."""
        return self._client is not None

    def generate(
        self,
        user_prompt: str,
        system_prompt: str = SYSTEM_PROMPT,
        temperature: float = 0.2,
        max_tokens: int = 1024,
    ) -> str:
        """Generate a grounded response from Groq, or a safe fallback if unavailable."""
        if self._client is None:
            return (
                "LLM service is currently unavailable (missing GROQ_API_KEY). "
                "Please review the retrieved customer snippets and restaurant metadata directly."
            )

        try:
            response = self._client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=temperature,
                max_tokens=max_tokens,
            )
            return response.choices[0].message.content or ""
        except Exception as exc:
            logger.error("Groq API error: %s", exc)
            return (
                "LLM service is temporarily unavailable. "
                "Please review the retrieved customer snippets and restaurant metadata directly."
            )

    def generate_json(
        self,
        user_prompt: str,
        system_prompt: str,
        max_tokens: int = 400,
    ) -> str:
        """Return a JSON-mode completion or raise an explicit provider error."""
        if self._client is None:
            raise LLMClientError("GROQ_API_KEY is not configured.")

        try:
            response = self._client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0,
                max_tokens=max_tokens,
                response_format={"type": "json_object"},
            )
        except Exception as exc:
            logger.exception("Groq JSON completion failed")
            raise LLMClientError("The AI provider could not complete the request.") from exc

        content = response.choices[0].message.content
        if not content:
            raise LLMClientError("The AI provider returned an empty response.")
        return content
