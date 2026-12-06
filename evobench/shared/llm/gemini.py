"""Gemini adapter (Google AI Studio key in GEMINI_API_KEY)."""

from __future__ import annotations

from evobench.shared.config import api_key
from evobench.shared.llm.base import LLMResult


class GeminiClient:
    provider = "gemini"

    def __init__(self, model: str, temperature: float = 0.2):
        from google import genai  # imported here so other providers work without this package

        self.model = model
        self.temperature = temperature
        self._genai = genai
        self._client = genai.Client(api_key=api_key("gemini"))

    def complete(self, prompt: str, *, system: str = "", json_schema: dict | None = None,
                 cache_at: tuple[int, ...] = ()) -> LLMResult:
        types = self._genai.types
        config = types.GenerateContentConfig(
            temperature=self.temperature,
            system_instruction=system or None,
            response_mime_type="application/json" if json_schema else None,
        )
        resp = self._client.models.generate_content(model=self.model, contents=prompt, config=config)
        usage = getattr(resp, "usage_metadata", None)
        return LLMResult(
            text=resp.text or "",
            provider=self.provider,
            model=self.model,
            input_tokens=getattr(usage, "prompt_token_count", 0) or 0,
            output_tokens=getattr(usage, "candidates_token_count", 0) or 0,
        )
