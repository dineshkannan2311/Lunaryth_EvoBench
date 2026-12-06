import json
import subprocess
import sys
from pathlib import Path

GRADE = Path(__file__).resolve().parent.parent / "evobench" / "m6_package_and_judge" / "templates" / "grade.py"


def grade(tmp_path, outcomes, f2p=("f1", "f2"), p2p=("p1",)):
    (tmp_path / "fail_to_pass.json").write_text(json.dumps(list(f2p)))
    (tmp_path / "pass_to_pass.json").write_text(json.dumps(list(p2p)))
    out = tmp_path / "outcomes.json"
    if outcomes is not None:
        out.write_text(json.dumps(outcomes))
    subprocess.run([sys.executable, str(GRADE), str(tmp_path), str(out), str(tmp_path / "v")], check=True,
                   capture_output=True)
    return float((tmp_path / "v" / "reward.txt").read_text())


def test_all_pass(tmp_path):
    assert grade(tmp_path, {"f1": "passed", "f2": "passed", "p1": "passed"}) == 1.0


def test_partial_feature(tmp_path):
    assert grade(tmp_path, {"f1": "passed", "f2": "failed", "p1": "passed"}) == 0.5


def test_any_regression_is_zero(tmp_path):
    assert grade(tmp_path, {"f1": "passed", "f2": "passed", "p1": "failed"}) == 0.0


def test_missing_results_is_zero(tmp_path):
    assert grade(tmp_path, None) == 0.0
