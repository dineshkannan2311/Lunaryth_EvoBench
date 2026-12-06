"""Runs Harbor's official checks on a task folder.

nop    = a solver that does nothing  -> must score 0.0 (the task really asks for new work)
oracle = applies the answer key      -> must score 1.0 (the task is solvable and tests are right)
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from evobench.shared.sandbox import build_image
from evobench.shared.target import Target
from evobench.shared.textio import read_text, write_text


@dataclass
class HarborResult:
    agent: str
    reward: float | None          # None = Harbor crashed / no reward written
    job_dir: Path
    log_tail: str


def _harbor_bin() -> str:
    # Next to the running Python first: works even when the virtual environment is not activated.
    here = shutil.which("harbor", path=str(Path(sys.executable).parent))
    return os.environ.get("EVOBENCH_HARBOR_BIN") or here or shutil.which("harbor") or "harbor"


def _find_reward(job_dir: Path) -> float | None:
    for path in sorted(job_dir.rglob("reward.txt")):
        try:
            return float(read_text(path, lenient=True).strip())
        except ValueError:
            continue
    for path in sorted(job_dir.rglob("result.json")):
        try:
            data = json.loads(read_text(path, lenient=True))
        except ValueError:
            continue
        rewards = (data.get("verifier_result") or {}).get("rewards") or {}
        if "reward" in rewards:
            return float(rewards["reward"])
    return None


def _prebuilt_copy(task_dir: Path, target: Target, workdir: Path) -> Path:
    """Copy of the task that uses our locally built image (for networks needing a proxy)."""
    copy = workdir / task_dir.name
    shutil.copytree(task_dir, copy)
    toml = copy / "task.toml"
    text = read_text(toml).replace(
        "[environment]\n", f'[environment]\ndocker_image = "{build_image(target)}"\n', 1
    )
    write_text(toml, text)
    return copy


def run_harbor(task_dir: str | Path, agent: str, out_dir: str | Path, *, target: Target | None = None,
               timeout: int = 3600) -> HarborResult:
    task_dir = Path(task_dir).resolve()
    out_dir = Path(out_dir).resolve() / agent
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)
    with tempfile.TemporaryDirectory() as tmp:
        path = task_dir
        if target is not None and os.environ.get("EVOBENCH_BUILD_CA"):
            path = _prebuilt_copy(task_dir, target, Path(tmp))
        cmd = [_harbor_bin(), "run", "-p", str(path), "-a", agent, "-k", "1",
               "-o", str(out_dir), "--no-delete", "-y"]
        res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                             timeout=timeout)
    log = (res.stdout + "\n" + res.stderr)[-4000:]
    return HarborResult(agent, _find_reward(out_dir), out_dir, log)


def nop_oracle(task_dir: str | Path, out_dir: str | Path, *, target: Target | None = None) -> dict:
    nop = run_harbor(task_dir, "nop", out_dir, target=target)
    oracle = run_harbor(task_dir, "oracle", out_dir, target=target)
    return {
        "nop_reward": nop.reward,
        "oracle_reward": oracle.reward,
        "passed": nop.reward == 0.0 and oracle.reward == 1.0,
        "nop_log": nop.log_tail if nop.reward != 0.0 else "",
        "oracle_log": oracle.log_tail if oracle.reward != 1.0 else "",
    }
