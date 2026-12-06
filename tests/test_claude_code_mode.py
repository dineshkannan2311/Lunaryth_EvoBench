"""Claude Code mode (provider "manual"): the factory lists the open work, says it is waiting, and the API mode is
unchanged. No AI, no Docker."""

import importlib.util
import json
import os
import time
from pathlib import Path

from evobench import go
from evobench.m1_reverse_engineering import detect
from evobench.shared import plain

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("claude_code_pending", ROOT / "scripts" / "claude_code_pending.py")
pending_mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pending_mod)


def _role(cache: Path, task: str, role: str) -> Path:
    folder = cache / "build" / "proj-abc" / task / role
    (folder / "out").mkdir(parents=True)
    (folder / "BRIEF.md").write_text("# brief\n", encoding="utf-8")
    (folder / "role.json").write_text("{}", encoding="utf-8")
    return folder


def test_open_questions_and_role_folders_are_listed_until_done(tmp_path):
    cache = tmp_path / ".cache"
    (cache / "handoff").mkdir(parents=True)
    (cache / "handoff" / "q1.prompt.md").write_text("question", encoding="utf-8")
    (cache / "handoff" / "q2.prompt.md").write_text("question", encoding="utf-8")
    (cache / "handoff" / "q2.answer.json").write_text("{}", encoding="utf-8")
    dev = _role(cache, "t1", "developer")
    tester = _role(cache, "t1", "tester")
    _role(cache, "t2", "developer")
    (cache / "build" / "proj-abc" / "t2" / "DISCARDED.json").write_text("{}", encoding="utf-8")

    ids = {i["id"] for i in pending_mod.pending(cache)}
    assert ids == {"q1", "t1/developer", "t1/tester"}          # answered q2 and the discarded task are not open

    (dev / "out" / "approach.md").write_text("note", encoding="utf-8")
    for name in ("test_task_feature.py", "probes.py", "ambiguities.json"):
        (tester / "out" / name).write_text("x", encoding="utf-8")
    assert {i["id"] for i in pending_mod.pending(cache)} == {"q1"}


def test_leftovers_from_before_the_session_do_not_count(tmp_path):
    cache = tmp_path / ".cache"
    old = _role(cache, "old-task", "developer")
    past = time.time() - 3600
    os.utime(old / "BRIEF.md", (past, past))
    pending_mod.begin(cache)
    _role(cache, "new-task", "developer")
    assert [i["id"] for i in pending_mod.pending(cache)] == ["new-task/developer"]


def test_go_says_it_waits_for_claude_code_and_stops(tmp_path, monkeypatch):
    monkeypatch.setattr(go, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(detect, "detect", lambda folder: type("T", (), {"name": "calc"})())
    monkeypatch.setattr(detect, "save", lambda t: tmp_path / "target.calc.yaml")
    monkeypatch.setattr(go, "money_used", lambda run_id: 0.0)
    for key in ("EVOBENCH_STORY", "EVOBENCH_RUN_ID", "EVOBENCH_BUDGET_ID", "EVOBENCH_USD_BUDGET",
                "EVOBENCH_REUSE_SINCE", "EVOBENCH_EFFORT"):
        monkeypatch.setenv(key, "")
    codes, seen = [0, 3], []

    def fake_main(argv):
        seen.append(argv[4])
        return codes.pop(0)

    code = go.go("calc", models="config/models.manual.yaml", page=False, run_id="go-w", cli_main=fake_main,
                 ask=lambda q: False)
    assert code == 3 and seen == ["scan", "understand"]       # stops at the waiting step, asks nothing about money
    lines = [json.loads(x) for x in (tmp_path / "runs" / "go-w" / "story.jsonl").read_text("utf-8").splitlines()]
    assert any(e["text"].startswith("waiting for Claude Code: step 2") for e in lines)


def test_waiting_lines_have_plain_words():
    assert plain.say({"kind": "skip", "text": "waiting for Claude Code: step 3 left work for separate Claude Code "
                                              "sessions; when it is done, the same command goes on from here"}) \
        .startswith("Part 3 is waiting for Claude Code")
    assert "tester" in plain.say({"kind": "skip", "text": "waiting for Claude Code: tester for ip-type"})


def test_manual_settings_file_is_not_an_api_button():
    text = (ROOT / "scripts" / "live.py").read_text("utf-8")
    assert 'if key in ("manual", "students")' in text     # no build button for Claude Code's or the students' file


def _live():
    s = importlib.util.spec_from_file_location("live_page", ROOT / "scripts" / "live.py")
    mod = importlib.util.module_from_spec(s)
    s.loader.exec_module(mod)
    return mod


def test_start_button_opens_claude_code_with_the_skill(tmp_path, monkeypatch):
    live = _live()
    started = []

    class _Proc:
        def __init__(self, cmd, **kw):
            started.append((cmd, kw["cwd"]))

        def poll(self):
            return None

    monkeypatch.setattr(live, "find_claude", lambda: "C:/x/claude.exe")
    monkeypatch.setattr(live, "busy", lambda: "")
    monkeypatch.setattr(live.subprocess, "Popen", _Proc)
    answer = live.start({"folder": str(tmp_path), "models": "claude-code", "tasks": 3, "fresh": True})
    assert answer["ok"]
    cmd, cwd = started[0]
    assert cmd == ["C:/x/claude.exe", f'/evobench "{tmp_path}" 3 (started from the live page) (start from first)']
    assert cwd == live.ROOT


def test_claude_code_button_checks_its_values(tmp_path, monkeypatch):
    live = _live()
    monkeypatch.setattr(live, "busy", lambda: "")
    monkeypatch.setattr(live, "find_claude", lambda: "")
    assert "not installed" in live.start({"folder": str(tmp_path), "models": "claude-code"})["error"]
    monkeypatch.setattr(live, "find_claude", lambda: "C:/x/claude.exe")
    assert "1 to 12" in live.start({"folder": str(tmp_path), "models": "claude-code", "tasks": 50})["error"]
    assert "does not exist" in live.start({"folder": str(tmp_path / "nope"), "models": "claude-code"})["error"]
    assert live.start({"folder": str(tmp_path), "models": "config/models.nope.yaml"})["error"] == \
        "unknown AI settings file"                               # API path: unchanged rules
