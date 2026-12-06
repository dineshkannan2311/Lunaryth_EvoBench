"""Runs several tasks AT THE SAME TIME: one process per task, each with its own chain of evobench steps.

Steps of one task run in order; different tasks run in parallel. Safe because local test runs no longer
install anything into the shared venv (sandbox: PYTHONPATH per run) and the AI cache waits for its lock.

Usage:
  python scripts/run_parallel.py PLAN.json [--models config/models.mixed.yaml] [--target config/target.click-main.yaml]

PLAN.json: {"<slug>": [["build", "--roles", "alt_developer", "--fresh", "alt_developer"],
                        ["evaluate"], ["repair"]], ...}
The slug is added after each step's command. A chain stops at the first step that fails (exit code not 0).
Logs: .cache/logs/parallel/<slug>.log; a summary is printed at the end.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from evobench.shared.textio import read_text  # noqa: E402

COMMANDS_WITH_SLUG = {"build", "evaluate", "repair", "mutate", "judge"}


def run_chain(slug: str, steps: list[list[str]], models: str, target: str, logs: Path) -> tuple[str, list[str]]:
    log = logs / f"{slug}.log"
    done: list[str] = []
    with open(log, "a", encoding="utf-8") as fh:
        for step in steps:
            cmd = [sys.executable, "-m", "evobench.cli", "--models", models, "--target", target, step[0]]
            if step[0] in COMMANDS_WITH_SLUG:
                cmd.append(slug)
            cmd += step[1:]
            fh.write(f"\n===== {time.strftime('%H:%M:%S')} {' '.join(step)}\n")
            fh.flush()
            start = time.time()
            # UTF-8 output: on Windows the default (cp1252) cannot print some characters (e.g. "Ω") and crashes.
            env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
            res = subprocess.run(cmd, cwd=ROOT, stdout=fh, stderr=subprocess.STDOUT, text=True,
                                 encoding="utf-8", errors="replace", env=env)
            done.append(f"{step[0]}: exit {res.returncode} ({time.time() - start:.0f}s)")
            fh.write(f"===== exit {res.returncode}\n")
            fh.flush()
            if res.returncode != 0:
                break
    return slug, done


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("plan")
    ap.add_argument("--models", default="config/models.mixed.yaml")
    ap.add_argument("--target", default="config/target.click-main.yaml")
    args = ap.parse_args()
    plan: dict[str, list[list[str]]] = json.loads(read_text(Path(args.plan)))
    logs = ROOT / ".cache" / "logs" / "parallel"
    logs.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=len(plan)) as ex:
        futures = [ex.submit(run_chain, slug, steps, args.models, args.target, logs) for slug, steps in plan.items()]
        for f in futures:
            slug, done = f.result()
            print(f"{slug}: " + " | ".join(done), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
