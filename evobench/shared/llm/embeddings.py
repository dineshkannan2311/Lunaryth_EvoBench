"""Embeddings (text -> a list of numbers; texts with a similar meaning get similar numbers).

Same rules as every other AI call (see cache.py): each answer is saved in llm.sqlite, so the same text is paid for
once; EVOBENCH_LLM_MODE=replay never calls the AI; the token budget is checked BEFORE a call and the real count is
written to the usage ledger. The model comes from `embedding:` in the settings file. No `embedding:` = not used.
"""

from __future__ import annotations

import hashlib
from array import array
from operator import mul
from pathlib import Path

from evobench.shared.config import CACHE_DIR, ModelChoice, api_key
from evobench.shared.llm.base import LLMResult
from evobench.shared.llm import prices
from evobench.shared.llm.cache import CachedClient, ReplayMissError, _say
from evobench.shared.llm.errors import with_retry

DIMENSIONS = 1024     # shorter lists: smaller cache, plain Python is fast enough
BATCH = 100


def similarity(a, b) -> float:
    return sum(map(mul, a, b))     # the vectors have length 1, so this is the cosine


def estimate_tokens(texts: list[str]) -> int:
    return sum(len(t) // 3 + 1 for t in texts)     # on the high side: code is about 3.5 characters per token


def _openai_client(choice: ModelChoice):
    import openai

    from evobench.shared.llm.deepseek_client import _http_client, deepseek_endpoint

    base = {"base_url": f"{deepseek_endpoint()}/openai/deployments/{choice.model}"} \
        if choice.provider == "deepseek" else {}
    return openai.OpenAI(api_key=api_key(choice.provider).strip('"'), http_client=_http_client(), **base)


class Embedder:
    def __init__(self, choice: ModelChoice, db_path: str | Path = CACHE_DIR / "llm.sqlite", call=None,
                 mode: str | None = None):
        self.choice = choice
        self._call = call          # tests pass a fake: list[str] -> (list of vectors, tokens)
        self._ledger = CachedClient(None, choice.provider, choice.model, 0.0, db_path, mode, agent="embedding")
        self._db = self._ledger._db
        self._db.execute("CREATE TABLE IF NOT EXISTS embeddings (key TEXT PRIMARY KEY, vector BLOB)")

    def _key(self, text: str) -> str:
        return hashlib.sha256(f"{self.choice.model}|{DIMENSIONS}|{text}".encode()).hexdigest()

    def _saved(self, text: str) -> array | None:
        row = self._db.execute("SELECT vector FROM embeddings WHERE key = ?", (self._key(text),)).fetchone()
        return array("f", row[0]) if row else None

    def missing(self, texts: list[str]) -> list[str]:
        return [t for t in dict.fromkeys(texts) if self._saved(t) is None]

    def _ask(self, texts: list[str]) -> tuple[list[list[float]], int]:
        if self._call is None:
            client = _openai_client(self.choice)

            def call(batch):
                r = client.embeddings.create(model=self.choice.model, input=batch, dimensions=DIMENSIONS,
                                             encoding_format="float")
                return [d.embedding for d in sorted(r.data, key=lambda d: d.index)], r.usage.total_tokens
            self._call = call
        return with_retry(lambda: self._call(texts))

    def embed(self, texts: list[str]) -> list[array]:
        todo = self.missing(texts)
        if todo and self._ledger.mode == "replay":
            raise ReplayMissError(f"{len(todo)} texts have no saved embedding (replay mode).")
        for i in range(0, len(todo), BATCH):
            batch = todo[i:i + BATCH]
            reserved = self._ledger._reserve(estimate_tokens(batch)) if self._ledger.budget_limit else 0
            try:
                vectors, tokens = self._ask(batch)
            except BaseException:
                if reserved:
                    self._ledger._add_used(-reserved)
                    self._db.commit()
                raise
            self._db.executemany("INSERT OR REPLACE INTO embeddings (key, vector) VALUES (?, ?)",
                                 [(self._key(t), array("f", v).tobytes())
                                  for t, v in zip(batch, vectors, strict=True)])
            if self._ledger.budget_limit:
                self._ledger._add_used(tokens - reserved)
            self._db.commit()
            self._ledger._log(LLMResult(text="", provider=self.choice.provider, model=self.choice.model,
                                        input_tokens=tokens, output_tokens=0), cached=False)
            _say(f"AI call done:    embedding of {len(batch)} text(s) ({self.choice.model}), "
                 + prices.add(self.choice.model, tokens, 0))
        return [self._saved(t) for t in texts]
