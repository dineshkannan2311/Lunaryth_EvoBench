"""OpenAI adapter (key in OPENAI_API_KEY)."""

from __future__ import annotations

from evobench.shared.config import api_key
from evobench.shared.llm.base import LLMResult


class OpenAIClient:
    provider = "openai"

    def __init__(self, model: str, temperature: float = 0.2, effort: str | None = None):
        import openai

        from evobench.shared.llm.deepseek_client import _http_client

        self.model = model
        self.temperature = temperature
        self.effort = effort
        # The office network inspects TLS with its own certificate: use the Windows certificate store (truststore).
        self._client = openai.OpenAI(api_key=api_key("openai"), http_client=_http_client())

    def complete(self, prompt: str, *, system: str = "", json_schema: dict | None = None,
                 cache_at: tuple[int, ...] = ()) -> LLMResult:
        messages = ([{"role": "system", "content": system}] if system else []) + [
            {"role": "user", "content": prompt}
        ]
        extra = {"response_format": {"type": "json_object"}} if json_schema else {}
        # GPT-5 and the o-series are reasoning models: they accept only the default temperature.
        if not self.model.startswith(("gpt-5", "o1", "o3", "o4")):
            extra["temperature"] = self.temperature
        elif self.effort:
            extra["reasoning_effort"] = self.effort
        resp = self._client.chat.completions.create(model=self.model, messages=messages, **extra)
        usage = resp.usage
        return LLMResult(
            text=resp.choices[0].message.content or "",
            provider=self.provider,
            model=self.model,
            input_tokens=getattr(usage, "prompt_tokens", 0) or 0,
            output_tokens=getattr(usage, "completion_tokens", 0) or 0,
        )
