"""Tasks are packed on Windows but graded on Linux: only tests that pass on Linux may be in pass_to_pass."""

import json
import sys

from evobench.m4_verification import finalize
from evobench.shared.config import PROJECT_ROOT
from evobench.shared.target import load_target


def test_windows_only_tests_are_left_out(monkeypatch):
    monkeypatch.setenv("EVOBENCH_SANDBOX", "local")         # the opt-in no-Docker mode
    monkeypatch.setattr(sys, "platform", "win32")
    target = load_target(PROJECT_ROOT / "config" / "target.click-8.5.1.yaml")
    target = target.model_copy(update={"local_path": "C:/click"})
    linux = finalize.linux_tests(target)
    assert len(linux) == 2434
    good = sorted(linux)[0]
    tests = {good, "tests/test_termui.py::test_getchar_windows[False- ]", "tests/test_task_feature.py::test_same"}
    kept, note = finalize.keep_linux_safe(target, tests, ["tests/test_task_feature.py::test_same"])
    assert kept == sorted([good, "tests/test_task_feature.py::test_same"]) and "1 tests" in note


def test_every_packed_click_task_lists_only_linux_tests():
    linux = set(json.loads((PROJECT_ROOT / "config/linux-tests/click-cf19179e8e2f.json").read_text(encoding="utf-8")))
    for p in (PROJECT_ROOT / "tasks").glob("*/tests/pass_to_pass.json"):
        listed = {t for t in json.loads(p.read_text(encoding="utf-8")) if "test_task_feature" not in t}
        assert listed <= linux, p.parent.parent.name
