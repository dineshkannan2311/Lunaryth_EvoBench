"""DeepSeek adapter, reached through an Azure gateway that speaks the OpenAI chat format.

Keys and address come only from the environment (usually `.env`):
  DEEPSEEK_KEY       the key
  DEEPSEEK_ENDPOINT  the gateway address, e.g. https://<name>.azurewebsites.net/

The `model` in config/models*.yaml is the deployment name (e.g. DeepSeek-V4-Pro or DeepSeek-V4-Flash).
The gateway puts the deployment in the address: <endpoint>/openai/deployments/<deployment>.
"""

from __future__ import annotations

import os

from evobench.shared.config import MissingKeyError, api_key
from evobench.shared.llm.base import LLMResult


def deepseek_endpoint() -> str:
    endpoint = os.environ.get("DEEPSEEK_ENDPOINT", "").strip().strip('"')
    if not endpoint:
        raise MissingKeyError("DEEPSEEK_ENDPOINT is not set (needed for provider 'deepseek'). Add it to .env.")
    return endpoint.rstrip("/")


def _http_client():
    """Trust the same certificates as the operating system (needed on networks that check secure
    traffic with their own certificate). Falls back to the default list if truststore is not installed."""
    import httpx

    try:
        import ssl

        import truststore
    except ImportError:
        return None
    return httpx.Client(verify=truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT), timeout=600)


class DeepSeekClient:
    provider = "deepseek"

    def __init__(self, model: str, temperature: float = 0.2, effort: str | None = None):
        import openai

        self.model = model
        self.temperature = temperature
        self.effort = effort
        base = f"{deepseek_endpoint()}/openai/deployments/{model}"
        self._client = openai.OpenAI(
            base_url=base, api_key=api_key("deepseek").strip('"'), http_client=_http_client()
        )
        self._json_mode = True  # switched off once if the gateway refuses response_format

    def complete(self, prompt: str, *, system: str = "", json_schema: dict | None = None,
                 cache_at: tuple[int, ...] = ()) -> LLMResult:
        import openai

        messages = ([{"role": "system", "content": system}] if system else []) + [
            {"role": "user", "content": prompt}
        ]
        extra = {"response_format": {"type": "json_object"}} if (json_schema and self._json_mode) else {}
        # The gateway also serves OpenAI reasoning models (gpt-5, gpt-6.2-sol): only the default temperature.
        thinks = self.model.lower().startswith(("gpt-5", "gpt-6", "o1", "o3", "o4"))
        temp = {} if thinks else {"temperature": self.temperature}
        if thinks and self.effort:
            temp["reasoning_effort"] = self.effort      # how long it thinks first (tested 3 Dec: low 2x faster)
        try:
            resp = self._client.chat.completions.create(model=self.model, messages=messages, **temp, **extra)
        except openai.BadRequestError:
            if not extra:
                raise
            # Some gateways do not accept JSON mode. The prompt already asks for JSON, so retry without it.
            self._json_mode = False
            resp = self._client.chat.completions.create(model=self.model, messages=messages, **temp)
        usage = resp.usage
        return LLMResult(
            text=resp.choices[0].message.content or "",
            provider=self.provider,
            model=self.model,
            input_tokens=getattr(usage, "prompt_tokens", 0) or 0,
            output_tokens=getattr(usage, "completion_tokens", 0) or 0,
        )
