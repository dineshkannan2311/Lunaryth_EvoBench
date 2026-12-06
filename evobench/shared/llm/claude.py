"""Claude adapter (Anthropic key in ANTHROPIC_API_KEY).

Refusals: Anthropic's safety filters sometimes decline a harmless coding question (a false positive). For the models
that support it, the request asks Anthropic to answer a declined question with a fallback model inside the same call
(server-side fallback, `fallbacks: "default"`). The model that really answered is what this adapter reports, so the
run's record of models stays true. If every model declines, the error names the filter's category.
"""

from __future__ import annotations

import hashlib
import threading

from evobench.shared.config import api_key
from evobench.shared.llm.base import LLMResult

FALLBACK_BETA = "server-side-fallback-2026-07-01"
MIN_CACHE_CHARS = 2000      # shorter shared parts are not worth a mark (Anthropic caches 512 tokens and more)
KNOWN_MAX = 48              # first parts remembered per client
# Models that accept server-side fallback (Anthropic docs, Dec 2026). Others are asked without it.
FALLBACK_MODELS = ("claude-fable-5", "claude-mythos-5", "claude-opus-5", "claude-sonnet-5-5")


def supports_fallback(model: str) -> bool:
    return model.startswith(FALLBACK_MODELS)


class ClaudeDeclinedError(RuntimeError):
    """Every model asked declined the request (stop reason "refusal")."""


class ClaudeClient:
    provider = "claude"

    def __init__(self, model: str, temperature: float = 0.2):
        import anthropic

        self.model = model
        # Current Claude models reject custom sampling settings, so temperature is not sent.
        self.temperature = temperature
        self._client = anthropic.Anthropic(api_key=api_key("claude"))
        self._known: list[tuple[int, str]] = []      # (length, sha256) of first parts marked before
        self._lock = threading.Lock()

    def _content(self, prompt: str, cache_at: tuple[int, ...]):
        """Prompt caching (Anthropic docs, Dec 2026): the question is split into blocks where a shared part ends;
        the last such place gets the cache marker. A first part marked by an EARLIER question (the same long brief
        of a look-up round, now followed by other notes) is found again and split off too, so Anthropic's cache
        serves it at the cache price. Nothing else changes: the text sent is the same."""
        if not hasattr(self, "_lock"):             # (made without __init__, as in the tests)
            self._lock, self._known = threading.Lock(), []
        cuts = {n for n in cache_at if MIN_CACHE_CHARS <= n <= len(prompt)}
        with self._lock:
            known = list(self._known)
        for n, digest in known:
            if n <= len(prompt) and hashlib.sha256(prompt[:n].encode()).hexdigest() == digest:
                cuts.add(n)
        if not cuts:
            return prompt
        last, edges = max(cuts), sorted(cuts)
        with self._lock:
            entry = (last, hashlib.sha256(prompt[:last].encode()).hexdigest())
            if entry not in self._known:
                self._known = (self._known + [entry])[-KNOWN_MAX:]
        blocks, start = [], 0
        for n in edges + ([len(prompt)] if edges[-1] < len(prompt) else []):
            block = {"type": "text", "text": prompt[start:n]}
            if n == last:
                block["cache_control"] = {"type": "ephemeral"}
            blocks.append(block)
            start = n
        return blocks

    def complete(self, prompt: str, *, system: str = "", json_schema: dict | None = None,
                 cache_at: tuple[int, ...] = ()) -> LLMResult:
        kwargs = {"system": system} if system else {}
        request = dict(model=self.model, max_tokens=16000,
                       messages=[{"role": "user", "content": self._content(prompt, cache_at)}], **kwargs)
        if supports_fallback(self.model):
            resp = self._client.beta.messages.create(betas=[FALLBACK_BETA], fallbacks="default", **request)
        else:
            resp = self._client.messages.create(**request)
        if resp.stop_reason == "refusal":
            details = getattr(resp, "stop_details", None)
            category = getattr(details, "category", None) or "not given"
            raise ClaudeDeclinedError(f"Claude declined the request ({resp.model or self.model}; safety filter "
                                      f"category: {category}). Rewording the question or another AI may help.")
        text = "".join(b.text for b in resp.content if b.type == "text")
        return LLMResult(
            text=text,
            provider=self.provider,
            model=resp.model or self.model,       # the fallback model, if Anthropic used one
            input_tokens=resp.usage.input_tokens,
            output_tokens=resp.usage.output_tokens,
            cache_write_tokens=getattr(resp.usage, "cache_creation_input_tokens", 0) or 0,
            cache_read_tokens=getattr(resp.usage, "cache_read_input_tokens", 0) or 0,
        )
