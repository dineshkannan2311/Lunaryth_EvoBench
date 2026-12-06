"""Files EvoBench writes must work inside the Linux container, even when written on Windows."""

import os
import subprocess
import sys
from pathlib import Path

from evobench.m6_package_and_judge.package import TaskSpec, write_task
from evobench.shared.target import load_target
from evobench.shared.textio import read_text, write_text

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "examples" / "percent-type"


def test_write_text_uses_lf_and_utf8(tmp_path):
    f = tmp_path / "x.sh"
    write_text(f, "echo héllo → done\nexit 0\n")
    raw = f.read_bytes()
    assert b"\r\n" not in raw
    assert raw.decode("utf-8") == "echo héllo → done\nexit 0\n"


def test_packed_task_has_no_crlf(tmp_path):
    target = load_target()
    spec = TaskSpec(
        task_id="percent-type",
        title="Add a percentage parameter type",
        instruction=read_text(EXAMPLE / "instruction.md") + "\nUnicode check: 45 % → 0.45 — ok\n",
        solution_patch=read_text(EXAMPLE / "solution.patch"),
        feature_test=read_text(EXAMPLE / "test_task_feature.py"),
        fail_to_pass=["tests/test_task_feature.py::test_name_and_repr"],
        pass_to_pass=["tests/test_basic.py::test_basic_functionality"],
    )
    task = write_task(spec, target, tmp_path)
    files = [p for p in task.rglob("*") if p.is_file()]
    assert len(files) >= 10
    for p in files:
        assert b"\r\n" not in p.read_bytes(), f"{p.relative_to(task)} has Windows line endings"
    assert "→ 0.45 —" in read_text(task / "instruction.md")
    # The answer key written to the task folder is byte-for-byte the example patch.
    assert (task / "solution" / "solution.patch").read_bytes() == (EXAMPLE / "solution.patch").read_bytes()


def test_settings_found_from_any_folder(tmp_path):
    """`load_settings()` must find config/models.yaml even when started from another folder."""
    code = "from evobench.shared.config import load_settings; print(load_settings(require_keys=False).default.provider)"
    # Only the WORKING folder is foreign; the package itself is found through PYTHONPATH (it need not be
    # pip-installed, e.g. on the office laptop). What is tested: the settings file is found from the package.
    env = {**os.environ, "PYTHONPATH": str(ROOT)}
    res = subprocess.run([sys.executable, "-c", code], cwd=tmp_path, capture_output=True, text=True, env=env)
    assert res.returncode == 0, res.stderr
    assert res.stdout.strip() in {"gemini", "claude", "openai", "deepseek", "openrouter", "manual"}
