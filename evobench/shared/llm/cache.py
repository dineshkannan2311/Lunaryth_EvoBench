"""Replay cache: saves every AI answer so a run can be repeated without calling the AI.

Modes (env EVOBENCH_LLM_MODE):
  live    - always call the AI, and save answers (default)
  replay  - only use saved answers; fail if one is missing (judges can run this with no keys)

Token budget (optional, shared by all parallel runs through the same database):
  EVOBENCH_TOKEN_BUDGET=1000000  EVOBENCH_BUDGET_ID=<name>
Before every NEW AI call (saved answers are free) the tokens already used under that name are checked; at or
over the limit the call is refused with BudgetExhaustedError. Each finished call adds its input + output tokens.
Each new call first RESERVES its estimated size (prompt chars / 3 + OUTPUT_RESERVE), in one locked step; the
call is refused if the reservation does not fit. After the call the estimate is replaced by the real count.
(Lesson 3 Dec: checking only "used < limit" let 4 parallel calls start at once: 221k used of a 150k limit.)

Usage ledger (table `usage`): one row per call, saved answers included (cached=1, no money spent), with the
agent that asked, the model, the tokens, and the run (env EVOBENCH_RUN_ID) and tag (env EVOBENCH_USAGE_TAG,
for example the task slug). `evobench run` sums it per run into runs/<id>/usage.json.
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import time
from pathlib import Path

from evobench.shared.config import CACHE_DIR
from evobench.shared.llm.base import LLMClient, LLMResult, send
from evobench.shared.llm import prices
from evobench.shared.llm.errors import AIUnavailableError, with_retry
from evobench.shared.parallel import SLOTS


class ReplayMissError(RuntimeError):
    pass


class BudgetExhaustedError(AIUnavailableError):
    def __init__(self, budget_id: str, used: int, limit: int):
        super().__init__("token budget used up", f"budget '{budget_id}': {used:,} of {limit:,} tokens used; "
                         "no new AI calls (saved answers still work)", "")


class MoneyLimitError(AIUnavailableError):
    """The dollar limit (EVOBENCH_USD_BUDGET) of this budget id is reached; `evobench go` then asks the person."""

    def __init__(self, budget_id: str, used_usd: float, limit_usd: float):
        super().__init__("money limit reached", f"budget '{budget_id}': about ${used_usd:.2f} of ${limit_usd:.2f} "
                         "spent; no new AI calls (saved answers still work)", "")
        self.used_usd, self.limit_usd = used_usd, limit_usd


OUTPUT_RESERVE = 12_000   # tokens kept free for one answer
MICRO = 1_000_000         # the money budget is counted in millionths of a dollar (whole numbers in the database)


def money_used(budget_id: str, db_path: str | Path = CACHE_DIR / "llm.sqlite") -> float:
    """Dollars counted so far under a budget id (EVOBENCH_USD_BUDGET), saved answers excluded: they are free."""
    if not Path(db_path).exists():
        return 0.0
    db = sqlite3.connect(str(db_path), timeout=120)
    try:
        row = db.execute("SELECT used FROM budget WHERE id = ?", (budget_id + ":usd",)).fetchone()
    except sqlite3.OperationalError:
        row = None
    finally:
        db.close()
    return (row[0] if row else 0) / MICRO


def reuse_since() -> str:
    """Saved answers older than this are not used (env EVOBENCH_REUSE_SINCE, 'YYYY-MM-DD HH:MM:SS' in UTC, the
    database's own clock). `evobench go --fresh` sets it to its start: the AI is asked again, but an answer paid for
    in THIS run is still reused (a step that runs again after the money question pays nothing twice)."""
    return os.environ.get("EVOBENCH_REUSE_SINCE", "") or "0000"


def _usd(model: str, input_tokens: int, output_tokens: int, cache_write: int = 0, cache_read: int = 0) -> float:
    """A model with no listed price is counted at gpt-5's price, so the limit never lets it run free."""
    found = prices.cost(model, input_tokens, output_tokens, cache_write, cache_read)
    return found if found is not None else prices.cost("gpt-5", input_tokens, output_tokens, cache_write, cache_read)


def estimate_tokens(prompt: str, system: str, json_schema: dict | None) -> int:
    return (len(prompt) + len(system) + len(json.dumps(json_schema or {}))) // 3 + OUTPUT_RESERVE


class CachedClient:
    def __init__(self, inner: LLMClient | None, provider: str, model: str, temperature: float,
                 db_path: str | Path = CACHE_DIR / "llm.sqlite", mode: str | None = None, agent: str = "",
                 effort: str | None = None):
        self.inner = inner
        self.provider = provider
        self.model = model
        self.temperature = temperature
        self.agent = agent
        self.effort = effort
        self.family = ""   # set by ask_checked: all tries of one job share the key of the first try
        self.mode = mode or os.environ.get("EVOBENCH_LLM_MODE", "live")
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self.db_path = db_path
        self._db = sqlite3.connect(str(db_path), timeout=120)  # parallel runs: wait for the lock
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS calls (key TEXT PRIMARY KEY, provider TEXT, model TEXT, "
            "result TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP)"
        )
        self._db.execute("CREATE TABLE IF NOT EXISTS budget (id TEXT PRIMARY KEY, used INTEGER NOT NULL DEFAULT 0)")
        self._db.execute("CREATE TABLE IF NOT EXISTS families (family TEXT, key TEXT, PRIMARY KEY (family, key))")
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS usage (run_id TEXT, tag TEXT, agent TEXT, provider TEXT, model TEXT, "
            "input_tokens INTEGER, output_tokens INTEGER, cached INTEGER, created_at TEXT DEFAULT CURRENT_TIMESTAMP)")
        self.budget_limit = int(os.environ.get("EVOBENCH_TOKEN_BUDGET", "0") or 0)
        self.budget_id = os.environ.get("EVOBENCH_BUDGET_ID", "default")
        self.usd_limit = float(os.environ.get("EVOBENCH_USD_BUDGET", "0") or 0)

    def copy(self) -> CachedClient:
        """The same client for another thread."""
        return CachedClient(self.inner, self.provider, self.model, self.temperature, self.db_path, self.mode,
                            self.agent, self.effort)

    def budget_used(self) -> int:
        row = self._db.execute("SELECT used FROM budget WHERE id = ?", (self.budget_id,)).fetchone()
        return row[0] if row else 0

    def _add_used(self, n: int) -> None:
        self._db.execute(
            "INSERT INTO budget (id, used) VALUES (?, ?) ON CONFLICT(id) DO UPDATE SET used = used + excluded.used",
            (self.budget_id, n))

    def _reserve(self, estimate: int) -> int:
        """Check and reserve in one locked step, so parallel calls cannot all pass the check at once."""
        self._db.commit()
        self._db.execute("BEGIN IMMEDIATE")
        try:
            used = self.budget_used()
            if used + estimate > self.budget_limit:
                raise BudgetExhaustedError(self.budget_id, used, self.budget_limit)
            self._add_used(estimate)
            self._db.commit()
        except BaseException:
            self._db.rollback()
            raise
        return estimate

    def _reserve_money(self, micro: int) -> int:
        """The same locked check for the dollar limit (millionths of a dollar, row '<budget id>:usd')."""
        bid = self.budget_id + ":usd"
        self._db.commit()
        self._db.execute("BEGIN IMMEDIATE")
        try:
            row = self._db.execute("SELECT used FROM budget WHERE id = ?", (bid,)).fetchone()
            used = row[0] if row else 0
            if used + micro > self.usd_limit * MICRO:
                raise MoneyLimitError(self.budget_id, used / MICRO, self.usd_limit)
            self._add_money(micro)
            self._db.commit()
        except BaseException:
            self._db.rollback()
            raise
        return micro

    def _add_money(self, micro: int) -> None:
        self._db.execute(
            "INSERT INTO budget (id, used) VALUES (?, ?) ON CONFLICT(id) DO UPDATE SET used = used + excluded.used",
            (self.budget_id + ":usd", micro))

    def _log(self, result: LLMResult, cached: bool) -> None:
        self._db.execute(
            "INSERT INTO usage (run_id, tag, agent, provider, model, input_tokens, output_tokens, cached) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (os.environ.get("EVOBENCH_RUN_ID", ""), os.environ.get("EVOBENCH_USAGE_TAG", ""), self.agent,
             self.provider, self.model,
             (result.input_tokens or 0) + result.cache_write_tokens + result.cache_read_tokens,   # all input
             result.output_tokens or 0, int(cached)))
        self._db.commit()

    def family_answers(self, family: str, limit: int = 6) -> list[LLMResult]:
        """Saved answers of every try of one job (newest first): ask_checked re-checks them with today's rules
        before it pays for a new call (lesson 3 Dec: after a rule fix the good saved answer was out of reach)."""
        rows = self._db.execute(
            "SELECT c.result FROM families f JOIN calls c ON c.key = f.key WHERE f.family = ? AND c.created_at >= ? "
            "ORDER BY c.created_at DESC LIMIT ?", (family, reuse_since(), limit)).fetchall()
        return [LLMResult(**{**json.loads(r[0]), "cached": True}) for r in rows]

    def link(self, family: str, key: str) -> None:
        self._db.execute("INSERT OR IGNORE INTO families (family, key) VALUES (?, ?)", (family, key))
        self._db.commit()

    def _key(self, prompt: str, system: str, json_schema: dict | None) -> str:
        blob = json.dumps(
            [self.provider, self.model, self.temperature, system, prompt, json_schema]
            + ([self.effort] if self.effort else []), sort_keys=True      # no effort: the same keys as before
        )
        return hashlib.sha256(blob.encode()).hexdigest()

    def complete(self, prompt: str, *, system: str = "", json_schema: dict | None = None,
                 cache_at: tuple[int, ...] = ()) -> LLMResult:
        key = self._key(prompt, system, json_schema)
        if self.family:
            self.link(self.family, key)
        row = self._db.execute("SELECT result FROM calls WHERE key = ? AND created_at >= ?",
                               (key, reuse_since())).fetchone()
        if row:
            data = json.loads(row[0])
            data["cached"] = True
            result = LLMResult(**data)
            self._log(result, cached=True)
            _say(f"saved answer used: {self.agent or 'agent'} ({self.model}), no new AI call, free", "", self.agent)
            return result
        if self.mode == "replay" or self.inner is None:
            raise ReplayMissError(f"No saved answer for this {self.provider}/{self.model} call (replay mode).")
        with SLOTS:
            return self._call(key, prompt, system, json_schema, cache_at)

    def _call(self, key: str, prompt: str, system: str, json_schema: dict | None,
              cache_at: tuple[int, ...] = ()) -> LLMResult:
        estimate = estimate_tokens(prompt, system, json_schema)
        money = round(_usd(self.model, estimate - OUTPUT_RESERVE, OUTPUT_RESERVE) * MICRO) if self.usd_limit else 0
        if money:
            self._reserve_money(money)
        try:
            reserved = self._reserve(estimate) if self.budget_limit else 0
        except BaseException:
            if money:
                self._add_money(-money)
                self._db.commit()
            raise
        inner = self.inner
        started = time.time()
        ref = key[:12]
        _say(f"AI call started: {self.agent or 'agent'} ({self.model}) ...", ref, self.agent)
        try:
            result = with_retry(lambda: send(inner, prompt, system=system, json_schema=json_schema,
                                             cache_at=cache_at))
        except BaseException as err:
            _say(f"AI call failed:  {self.agent or 'agent'} ({self.model}) after {time.time() - started:.0f} s: "
                 f"{type(err).__name__}", ref, self.agent)
            if reserved:
                self._add_used(-reserved)
            if money:
                self._add_money(-money)
            self._db.commit()
            raise
        if money:     # the estimate is replaced by the real price of the call
            self._add_money(round(_usd(self.model, result.input_tokens or 0, result.output_tokens or 0,
                                       result.cache_write_tokens, result.cache_read_tokens) * MICRO) - money)
        # An older answer to the same question (only possible after `go --fresh`) is kept, never overwritten away.
        self._db.execute("CREATE TABLE IF NOT EXISTS calls_older AS SELECT * FROM calls WHERE 0")
        self._db.execute("INSERT INTO calls_older SELECT * FROM calls WHERE key = ?", (key,))
        self._db.execute(
            "INSERT OR REPLACE INTO calls (key, provider, model, result) VALUES (?, ?, ?, ?)",
            (key, self.provider, self.model, json.dumps(result.__dict__)),
        )
        if self.budget_limit:
            self._add_used((result.input_tokens or 0) + result.cache_write_tokens + result.cache_read_tokens
                           + (result.output_tokens or 0) - reserved)
        self._db.commit()
        self._log(result, cached=False)
        _say(f"AI call done:    {self.agent or 'agent'} ({self.model}) in {time.time() - started:.0f} s, "
             + prices.add(self.model, result.input_tokens or 0, result.output_tokens or 0,
                          result.cache_write_tokens, result.cache_read_tokens)
             + (f" · answered by the fallback model {result.model} (the first model declined)"
                if result.model and result.model != self.model else ""), ref, self.agent)
        return result


def _say(text: str, ref: str = "", agent: str = "") -> None:
    """One story line per new AI call, so a person sees what is happening (EVOBENCH_QUIET=1: no lines). `ref` links
    the start and the end of one call (the live page shows a running timer until the end arrives)."""
    from evobench.shared import story

    story.tell("ai", text, ref=ref, agent=agent)
