"""`evobench run` picks each task's next step from the files already on disk (so a stopped run resumes)."""

import json
import os

from evobench.orchestrator import next_step


def _touch(path, text="{}", age=0):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    t = 1_700_000_000 - age
    os.utime(path, (t, t))


def test_next_step_follows_the_saved_state(tmp_path):
    task, packed = tmp_path / "t", tmp_path / "out" / "t"
    assert next_step(task, packed) == ["build", "--roles", "developer,alt_developer,tester"]
    for role in ("developer", "alt_developer", "tester"):
        _touch(task / role / "result.json", age=100)
    assert next_step(task, packed) == ["evaluate"]
    _touch(task / "evaluation.json", json.dumps({"verdict": "evolve"}), age=50)
    assert next_step(task, packed) == ["repair"]
    # a repair round still pending does not make the evaluation old
    pending = {"rounds": [{"wording": {"status": "done"}, "tests": {"status": "pending"}}]}
    _touch(task / "repair-history.json", json.dumps(pending), age=10)
    assert next_step(task, packed) == ["repair"]
    # a finished round does: evaluate again
    done = {"rounds": [{"wording": {"status": "skipped"}, "tests": {"status": "done"}}]}
    _touch(task / "repair-history.json", json.dumps(done), age=10)
    assert next_step(task, packed) == ["evaluate"]
    _touch(task / "evaluation.json", json.dumps({"verdict": "strong"}), age=0)
    assert next_step(task, packed) == ["mutate"]                    # never packed without planted mistakes
    missed = json.dumps({"findings": [{"route": "add-test"}]})
    _touch(task / "mutation.json", missed, age=-10)
    assert next_step(task, packed) == ["repair"]
    _touch(task / "known-gaps.json", "[]", age=-20)                 # the rest is listed openly
    assert next_step(task, packed) == ["judge", "--no-harbor"]
    _touch(task / "mutation.json", json.dumps({"findings": [{"route": "note"}]}), age=-30)
    assert next_step(task, packed) == ["judge", "--no-harbor"]
    packed.mkdir(parents=True)                                       # packing stopped midway: not packed yet
    assert next_step(task, packed) == ["judge", "--no-harbor"]
    (packed / "MANIFEST.sha256").write_text("x", encoding="utf-8")   # the seal is written last
    assert next_step(task, packed) == "packed"


def test_end_states(tmp_path):
    task = tmp_path / "t"
    for role in ("developer", "alt_developer", "tester"):
        _touch(task / role / "result.json", age=100)
    _touch(task / "evaluation.json", json.dumps({"verdict": "rejected"}))
    assert next_step(task, tmp_path / "none") == "rejected"
    _touch(task / "DISCARDED.json")
    assert next_step(task, tmp_path / "none") == "discarded"
