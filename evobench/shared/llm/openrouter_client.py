"""OpenRouter adapter: one key (OPENROUTER_KEY in .env) reaches the models of many AI companies.

The `model` in config/models*.yaml is OpenRouter's id, "<company>/<model>", e.g. google/gemini-4-hydrogen. The part
before the slash says which AI company answered (evaluate.vendor uses it for cross-vendor evidence).
"""

from __future__ import annotations

from evobench.shared.config import api_key
from evobench.shared.llm.base import LLMResult

BASE_URL = "https://openrouter.ai/api/v1"
# OpenRouter sets credit aside for the longest possible answer, so without a limit a small credit fails.
MAX_OUTPUT = 32_000
ONLY_DEFAULT_TEMPERATURE = ("anthropic/", "openai/gpt-5", "openai/gpt-6", "openai/o")


class OpenRouterClient:
    provider = "openrouter"

    def __init__(self, model: str, temperature: float = 0.2, effort: str | None = None):
        import openai

        from evobench.shared.llm.deepseek_client import _http_client

        self.model = model
        self.temperature = temperature
        self.effort = effort
        # max_retries=0: errors.with_retry decides what is worth a retry (free models have a small daily limit).
        self._client = openai.OpenAI(base_url=BASE_URL, api_key=api_key("openrouter").strip('"'), max_retries=0,
                                     http_client=_http_client())

    def request(self, prompt: str, system: str, json_schema: dict | None) -> dict:
        messages = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
        out: dict = {"model": self.model, "messages": messages, "max_tokens": MAX_OUTPUT}
        if json_schema:
            out["response_format"] = {"type": "json_object"}
        if not self.model.startswith(ONLY_DEFAULT_TEMPERATURE):
            out["temperature"] = self.temperature
        if self.effort:
            out["extra_body"] = {"reasoning": {"effort": self.effort}}
        return out

    def complete(self, prompt: str, *, system: str = "", json_schema: dict | None = None,
                 cache_at: tuple[int, ...] = ()) -> LLMResult:
        resp = self._client.chat.completions.create(**self.request(prompt, system, json_schema))
        if not resp.choices:       # OpenRouter can report a provider's error inside a normal (200) answer
            raise RuntimeError(f"OpenRouter gave no answer: {getattr(resp, 'error', None)}")
        usage = resp.usage
        return LLMResult(text=resp.choices[0].message.content or "", provider=self.provider, model=self.model,
                         input_tokens=getattr(usage, "prompt_tokens", 0) or 0,
                         output_tokens=getattr(usage, "completion_tokens", 0) or 0)
