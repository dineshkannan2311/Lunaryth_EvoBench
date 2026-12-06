"""Lessons of the calculator run of 3 Dec: probe results must never get lost or mixed between tasks."""

import json

import pytest

from evobench.m4_verification import evaluate, probe_runner
from evobench.shared.sandbox import SandboxError
from evobench.shared.target import Target
from evobench.shared.textio import write_text


def _target(**kw):
    return Target(**{"name": "calc", "repository": "local/calc", "repository_url": "", "base_tag": "1",
                     "base_commit": "a" * 40, "license": "x", "language": "python", "python_image": "python:3.12",
                     "test_dir": ".", "feature_test_file": "test_task_feature.py", "install": "x",
                     "local_path": "C:/calc", **kw})


def test_each_local_run_has_its_own_probe_folder(monkeypatch):
    monkeypatch.setenv("EVOBENCH_SANDBOX", "local")         # the opt-in no-Docker mode
    assert evaluate.probe_root(_target()).startswith("/work/")              # a new work folder for every run
    assert evaluate.probe_root(_target(local_path="")) == evaluate.PROBE_ROOT


def test_the_folder_name_does_not_make_equal_results_different(tmp_path):
    probes = tmp_path / "probes.py"
    write_text(probes, "import os\n\ndef probe_where():\n    print(os.getcwd())\n    return os.getcwd()\n")
    here = __import__("os").getcwd()
    got = []
    try:
        for name in ("run-a", "another-run"):
            out = tmp_path / f"{name}.json"
            probe_runner.main(str(probes), str(out), str(tmp_path / name))
            got.append(json.loads(out.read_text(encoding="utf-8")))
    finally:
        __import__("os").chdir(here)
    assert got[0] == got[1] and "<probe folder>" in got[0]["probe_where"]["stdout"]


def test_lost_results_are_tried_again_and_never_read_as_a_difference(monkeypatch):
    calls = []

    def flaky(image, work, script, timeout):
        calls.append(1)
        if len(calls) == 2:
            for i in range(2):
                write_text(work / f"out{i}.json", '{"probe_a": {"kind": "value"}}')
    monkeypatch.setattr(evaluate, "build_image", lambda t: "image")
    monkeypatch.setattr(evaluate, "run_script", flaky)
    assert evaluate.run_probes(_target(), "patch", "probes") == [{"probe_a": {"kind": "value"}}] * 2
    monkeypatch.setattr(evaluate, "run_script", lambda *a, **k: None)
    with pytest.raises(SandboxError, match="could not be compared"):
        evaluate.run_probes(_target(), "patch", "probes")


def test_the_new_names_of_the_idea_are_known(monkeypatch, tmp_path):
    from evobench.m3_forward_engineering import station

    monkeypatch.setattr(station, "specs_dir", lambda target, cache: tmp_path)
    (tmp_path / "remainder").mkdir()
    write_text(tmp_path / "remainder" / "spec.json", json.dumps(
        {"idea": {"id": "user-1", "idea": {"new_names": ["calc.remainder"]}}, "spec": {"new_names": []}}))
    assert evaluate.name_context(_target(), "remainder", tmp_path)["declared_names"] == ["remainder"]


def test_many_tasks_can_make_the_project_copy_at_the_same_time(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    from evobench.m1_reverse_engineering.source import git_snapshot

    project = tmp_path / "calc"
    project.mkdir()
    write_text(project / "calc.py", "x = 1\n")
    target, cache = _target(local_path=str(project)), tmp_path / "cache"
    (cache / "src" / f"calc-{'a' * 12}-local").mkdir(parents=True)     # the empty leftover of an earlier crash
    with ThreadPoolExecutor(6) as pool:
        got = list(pool.map(lambda _: git_snapshot(target, cache_dir=cache), range(6)))
    assert len(set(got)) == 1 and (got[0][0] / "calc.py").exists()
    assert [p.name for p in (cache / "src").iterdir() if p.is_dir()] == [got[0][0].name]
