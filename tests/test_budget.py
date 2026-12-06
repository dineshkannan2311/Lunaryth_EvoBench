"""The shared token budget stops new AI calls; saved answers stay free."""

import pytest

from evobench.shared.llm.base import LLMResult
from evobench.shared.llm import cache
from evobench.shared.llm.cache import BudgetExhaustedError, CachedClient


class _Fake:
    def __init__(self):
        self.calls = 0

    def complete(self, prompt, *, system="", json_schema=None):
        self.calls += 1
        return LLMResult(text="ok", provider="fake", model="m", input_tokens=60, output_tokens=40)


def test_budget_stops_new_calls_but_not_saved_answers(tmp_path, monkeypatch):
    monkeypatch.setenv("EVOBENCH_TOKEN_BUDGET", "150")
    monkeypatch.setenv("EVOBENCH_BUDGET_ID", "t")
    monkeypatch.setattr(cache, "OUTPUT_RESERVE", 10)
    fake = _Fake()
    client = CachedClient(fake, "fake", "m", 0.2, db_path=tmp_path / "llm.sqlite", mode="live")
    client.complete("a")            # 100 used
    client.complete("b")            # 200 used: over the limit after this call
    with pytest.raises(BudgetExhaustedError):
        client.complete("c")
    assert client.complete("a").text == "ok"   # saved answer: free, still works
    assert fake.calls == 2
    # a second client (another parallel run) shares the same count
    other = CachedClient(_Fake(), "fake", "m", 0.2, db_path=tmp_path / "llm.sqlite", mode="live")
    with pytest.raises(BudgetExhaustedError):
        other.complete("d")


def test_no_budget_means_no_limit(tmp_path, monkeypatch):
    monkeypatch.delenv("EVOBENCH_TOKEN_BUDGET", raising=False)
    client = CachedClient(_Fake(), "fake", "m", 0.2, db_path=tmp_path / "llm.sqlite", mode="live")
    for i in range(5):
        client.complete(str(i))


def test_usage_ledger_names_run_agent_and_cached(tmp_path, monkeypatch):
    monkeypatch.setenv("EVOBENCH_RUN_ID", "r1")
    monkeypatch.setenv("EVOBENCH_USAGE_TAG", "task-a")
    client = CachedClient(_Fake(), "fake", "m", 0.2, db_path=tmp_path / "llm.sqlite", mode="live", agent="developer")
    client.complete("a")
    client.complete("a")   # saved answer
    rows = client._db.execute("SELECT run_id, tag, agent, input_tokens, output_tokens, cached FROM usage").fetchall()
    assert rows == [("r1", "task-a", "developer", 60, 40, 0), ("r1", "task-a", "developer", 60, 40, 1)]


def test_parallel_calls_cannot_all_start_under_the_limit(tmp_path, monkeypatch):
    """Lesson 3 Dec: 4 calls started at once and used 221k of a 150k limit. A call in flight now holds a
    reservation, so a second one that does not fit is refused before it starts."""
    monkeypatch.setenv("EVOBENCH_TOKEN_BUDGET", "100000")
    monkeypatch.setenv("EVOBENCH_BUDGET_ID", "p")
    one = CachedClient(_Fake(), "fake", "m", 0.2, db_path=tmp_path / "llm.sqlite", mode="live")
    two = CachedClient(_Fake(), "fake", "m", 0.2, db_path=tmp_path / "llm.sqlite", mode="live")
    one._reserve(60_000)                       # first big call is running
    with pytest.raises(BudgetExhaustedError):
        two._reserve(60_000)                   # would go over: refused
    assert two.budget_used() == 60_000


def test_jobs_run_at_the_same_time_but_never_more_than_the_limit(tmp_path):
    import threading
    import time

    from evobench.shared import parallel

    open_now, most, lock = 0, 0, threading.Lock()

    class Slow(_Fake):
        def complete(self, prompt, *, system="", json_schema=None):
            nonlocal open_now, most
            with lock:
                open_now += 1
                most = max(most, open_now)
            time.sleep(0.05)
            with lock:
                open_now -= 1
            if "bad" in prompt:
                raise ValueError("bad item")
            return super().complete(prompt, system=system, json_schema=json_schema)

    client = CachedClient(Slow(), "fake", "m", 0.2, db_path=tmp_path / "llm.sqlite", mode="live")
    items = [f"item {n}" for n in range(9)] + ["bad item"]
    got = parallel.for_each(client, items, lambda own, item: (item, own.complete(item).text))
    assert [g()[0] for g in got[:-1]] == items[:-1]          # the order stays
    with pytest.raises(ValueError):
        got[-1]()                                            # an error belongs to its own item
    assert 1 < most <= parallel.LIMIT


def test_thinking_effort_is_part_of_the_saved_answer_key(tmp_path):
    from evobench.shared.config import ModelChoice, PartialChoice, Settings

    settings = Settings(default=ModelChoice(provider="openai", model="gpt-5", effort="low"),
                        agents={"reviewer": PartialChoice(effort="medium")})
    assert (settings.for_agent("reader").effort, settings.for_agent("reviewer").effort) == ("low", "medium")
    keys = [CachedClient(None, "fake", "m", 0.2, db_path=tmp_path / "llm.sqlite", effort=e)._key("q", "", None)
            for e in (None, "low", "medium")]
    assert len(set(keys)) == 3          # an answer given after short thinking is never replayed for long thinking
    old = CachedClient(None, "fake", "m", 0.2, db_path=tmp_path / "llm.sqlite")
    assert old._key("q", "", None) == keys[0]      # without effort the saved answers keep working


def test_each_call_shows_its_tokens_and_cost(tmp_path, capsys):
    from evobench.shared.llm import prices

    assert prices.cost("gpt-5", 1_000_000, 100_000) == 1.25 + 1.0
    assert prices.cost("some-model", 10, 10) is None
    client = CachedClient(_Fake(), "fake", "gpt-5", 0.2, db_path=tmp_path / "llm.sqlite", mode="live", agent="reader")
    client.complete("hello")
    client.complete("hello")                       # a saved answer: free, no line
    err = capsys.readouterr().err
    assert err.count("AI call done") == 1 and "100 tokens (in 60, out 40), about $0.000" in err
