"""`evobench go`: one folder in, every step out; a dollar limit that asks before it spends more."""
import json

import pytest

from evobench import go
from evobench.m1_reverse_engineering import detect
from evobench.shared.llm import cache
from evobench.shared.llm.base import LLMResult
from evobench.shared.llm.cache import CachedClient, MoneyLimitError, money_used


class _Fake:
    def __init__(self):
        self.calls = 0

    def complete(self, prompt, *, system="", json_schema=None):
        self.calls += 1
        return LLMResult(text="ok", provider="fake", model="gpt-5", input_tokens=60, output_tokens=40)


def test_the_dollar_limit_stops_new_calls_but_not_saved_answers(tmp_path, monkeypatch):
    monkeypatch.setenv("EVOBENCH_USD_BUDGET", "0.0008")
    monkeypatch.setenv("EVOBENCH_BUDGET_ID", "g")
    monkeypatch.setattr(cache, "OUTPUT_RESERVE", 10)
    db = tmp_path / "llm.sqlite"
    client = CachedClient(_Fake(), "fake", "gpt-5", 0.2, db_path=db, mode="live")
    client.complete("a")                       # $0.000475 (60 in, 40 out at gpt-5 prices)
    client.complete("b")                       # $0.00095: over the limit after this call
    with pytest.raises(MoneyLimitError) as err:
        client.complete("c")
    assert err.value.reason == "money limit reached"
    assert client.complete("a").text == "ok"   # saved answer: free
    assert money_used("g", db) == pytest.approx(0.00095)


def _steps(monkeypatch, tmp_path, codes, spent):
    seen = []
    monkeypatch.setattr(go, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(detect, "detect", lambda folder: type("T", (), {"name": "calc"})())
    monkeypatch.setattr(detect, "save", lambda t: tmp_path / "target.calc.yaml")
    monkeypatch.setattr(go, "money_used", lambda run_id: spent[min(len(seen), len(spent)) - 1])
    monkeypatch.setattr(go, "run_tasks", lambda target, tasks, with_earlier: ["new-task"])   # what M2 chose
    for key in ("EVOBENCH_STORY", "EVOBENCH_RUN_ID", "EVOBENCH_BUDGET_ID", "EVOBENCH_USD_BUDGET",
                "EVOBENCH_REUSE_SINCE", "EVOBENCH_EFFORT"):
        monkeypatch.setenv(key, "")            # remembered, so go's changes are undone after the test

    def fake_main(argv):
        seen.append(argv[4:])
        return codes.pop(0)
    return seen, fake_main


def test_go_runs_every_step_in_order(tmp_path, monkeypatch):
    seen, main = _steps(monkeypatch, tmp_path, [0, 0, 1, 0], [0.0, 0.1, 0.5, 2.0])
    assert go.go('"C:\\some\\calc"', page=False, run_id="go-t", cli_main=main, ask=lambda q: False) == 0
    assert [s[0] for s in seen] == ["scan", "understand", "opportunity", "run"]
    assert seen[3] == ["run", "new-task", "--out", "tasks-calc", "--jobs", "3"]   # only the tasks of this run
    assert (tmp_path / "runs" / "go-t" / "story.jsonl").exists()


def test_go_asks_at_the_limit_and_goes_on_only_with_a_yes(tmp_path, monkeypatch):
    asked = []
    # understand stops at the limit (exit 2, $25 spent); yes -> it runs again with $50 and goes on
    seen, main = _steps(monkeypatch, tmp_path, [0, 2, 0, 0, 0], [0.0, 25.0, 26.0, 27.0, 28.0])
    assert go.go("calc", page=False, run_id="go-y", cli_main=main, ask=lambda q: asked.append(q) or True) == 0
    assert [s[0] for s in seen] == ["scan", "understand", "understand", "opportunity", "run"]
    assert len(asked) == 1 and "$25 limit is reached" in asked[0]
    assert go.os.environ["EVOBENCH_USD_BUDGET"] == "50.0"
    # no: it stops at once, nothing more is spent
    seen, main = _steps(monkeypatch, tmp_path, [0, 2], [0.0, 25.0])
    assert go.go("calc", page=False, run_id="go-n", cli_main=main, ask=lambda q: False) == 2
    assert [s[0] for s in seen] == ["scan", "understand"]


def _specs(tmp_path, monkeypatch, names, accepted):
    from evobench.m3_forward_engineering import station
    specs = tmp_path / "opp" / "specs"
    specs.mkdir(parents=True)
    for n in names:
        (specs / n).mkdir()
        (specs / n / "spec.json").write_text("{}", encoding="utf-8")
    (specs.parent / "requested.json").write_text(json.dumps({"tasks": 1, "accepted": accepted}), encoding="utf-8")
    monkeypatch.setattr(station, "specs_dir", lambda target: specs)
    monkeypatch.setenv("EVOBENCH_STORY", str(tmp_path / "story.jsonl"))


def test_a_run_works_on_its_own_new_tasks_only(tmp_path, monkeypatch):
    _specs(tmp_path, monkeypatch, ["old-1", "old-2", "new-1"], ["new-1"])
    assert go.run_tasks(None, 1, with_earlier=False) == ["new-1"]


def test_ticked_box_adds_every_task_of_earlier_runs(tmp_path, monkeypatch):
    _specs(tmp_path, monkeypatch, ["old-1", "old-2", "new-1"], ["new-1"])
    assert go.run_tasks(None, 1, with_earlier=True) == ["new-1", "old-1", "old-2"]
    assert go.run_tasks(None, 0, with_earlier=True) == ["new-1", "old-1", "old-2"]      # 0 new: only earlier ones


def test_nothing_to_build_and_nothing_asked(tmp_path, monkeypatch):
    _specs(tmp_path, monkeypatch, [], [])
    assert go.run_tasks(None, 1, with_earlier=False) is None
    seen, main = _steps(monkeypatch, tmp_path, [0], [0.0])
    assert go.go("calc", page=False, run_id="go-z", cli_main=main, tasks=0) == 1       # 0 new, box not ticked
    assert seen == []
