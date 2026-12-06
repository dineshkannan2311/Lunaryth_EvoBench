"""Proof sheets show a missing result as "not run", never as a pass."""

import shutil

import pytest

from evobench.m6_package_and_judge import evidence
from evobench.m6_package_and_judge import size
from evobench.m6_package_and_judge.package import set_size
from evobench.m6_package_and_judge.seal import verify
from evobench.shared.config import PROJECT_ROOT
from evobench.shared.target import load_target


def test_missing_results_are_never_a_pass(tmp_path):
    task = PROJECT_ROOT / "tasks" / "ip-address-parameter-type"
    evidence.build(load_target(), [task], evidence=tmp_path, cache_dir=tmp_path)
    page = (tmp_path / "tasks" / "ip-address-parameter-type.md").read_text(encoding="utf-8")
    summary = (tmp_path / "README.md").read_text(encoding="utf-8")
    assert "no change / our answer | not run" in page and "Planted mistakes | not run" in page
    assert summary.count("not run") == 4


def test_difficulty_is_the_task_size_keeps_the_seal_and_refuses_edited_tasks(tmp_path):
    task = shutil.copytree(PROJECT_ROOT / "tasks" / "ip-address-parameter-type", tmp_path / "t")
    got = set_size(task)
    text = (task / "task.toml").read_text(encoding="utf-8")
    assert f'difficulty = "{got.label}"' in text and "difficulty_source" in text and not verify(task)
    assert text.count("difficulty_source") == 1 and set_size(task) == got          # running twice changes nothing
    (task / "instruction.md").write_text("edited", encoding="utf-8")
    with pytest.raises(ValueError):
        set_size(task)


def test_size_points_and_labels():
    assert size.Size(7, 1, 22, 15).label == "easy" and size.Size(7, 1, 22, 15).points == 0
    assert size.Size(11, 2, 53, 54).points == 4 and size.Size(11, 2, 53, 54).label == "medium"
    assert size.Size(12, 3, 58, 62).points == 7 and size.Size(12, 3, 58, 62).label == "hard"


def test_proof_survives_without_the_working_files(tmp_path):
    task = PROJECT_ROOT / "tasks" / "ip-address-parameter-type"
    shutil.copytree(PROJECT_ROOT / "evidence" / "work" / task.name, tmp_path / "work" / task.name)
    rows = evidence.build(load_target(), [task], evidence=tmp_path, cache_dir=tmp_path)
    assert rows[0]["mutation"]["cheats_failed"] == "2/2"
