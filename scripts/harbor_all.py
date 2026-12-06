"""Runs Harbor's official check on every finished click task: lint, then nop (must be 0.0) and oracle (must be 1.0).

    python scripts/harbor_all.py            needs Docker and harbor 0.25; no AI, no keys; about 2 minutes per task
    python scripts/harbor_all.py NAME ...   re-check only these tasks; the other saved results are kept

Results: evidence/harbor/results.json. The job folders get short names (jobs/h/<number>/...), because Windows cannot
open paths longer than 260 characters and Harbor adds a lot of its own (found 4 Dec).
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from evobench.shared.textio import read_text, write_text  # noqa: E402

HARBOR = shutil.which("harbor", path=str(Path(sys.executable).parent)) or "harbor"
OUT = ROOT / "evidence" / "harbor" / "results.json"


def run(task: Path, agent: str, out: Path) -> dict:
    out.mkdir(parents=True)
    start = time.time()
    res = subprocess.run([HARBOR, "run", "-p", str(task), "-a", agent, "-k", "1", "-o", str(out), "--no-delete", "-y"],
                         capture_output=True, text=True, encoding="utf-8", errors="replace")
    write_text(out / "log.txt", res.stdout + res.stderr)
    reward = next(iter(out.rglob("reward.txt")), None)
    row = {"reward": float(read_text(reward).strip()) if reward else None, "seconds": round(time.time() - start)}
    grading = next(iter(out.rglob("grading.json")), None)
    if grading:
        d = json.loads(read_text(grading))
        row["new_tests"] = f"{d['feature_tests_passed']}/{d['feature_tests_total']}"
        row["old_tests"] = f"{d['regression_tests_total'] - d['regression_tests_failed_count']}/" \
                           f"{d['regression_tests_total']}"
    return row


def main(only: list[str] | None = None) -> int:
    """only: task names to (re)check; their rows replace the saved ones and every other saved row is kept."""
    tasks = [t for t in sorted((ROOT / "tasks").iterdir()) if (t / "task.toml").exists()]
    kept: list[dict] = []
    if only:
        unknown = set(only) - {t.name for t in tasks}
        if unknown:
            print(f"Unknown task(s): {', '.join(sorted(unknown))}")
            return 2
        tasks = [t for t in tasks if t.name in only]
        if OUT.exists():
            kept = [r for r in json.loads(read_text(OUT))["tasks"] if r["task"] not in only]
    stamp, rows = time.strftime("%m%d%H%M"), []
    for i, task in enumerate(tasks, 1):
        lint = subprocess.run([HARBOR, "lint", "--select", "ALL", str(task)], capture_output=True)
        row = {"task": task.name, "lint_clean": lint.returncode == 0}
        for agent in ("nop", "oracle"):
            row[agent] = run(task, agent, ROOT / "jobs" / "h" / f"{stamp}-{i}" / agent)
        row["passed"] = row["lint_clean"] and row["nop"]["reward"] == 0.0 and row["oracle"]["reward"] == 1.0
        rows.append(row)
        OUT.parent.mkdir(parents=True, exist_ok=True)
        write_text(OUT, json.dumps({"run": stamp, "harbor": "0.25.0", "tasks": kept + rows}, indent=1))
        print(f"{'PASS' if row['passed'] else 'FAIL'}  {task.name}: nop {row['nop']['reward']}, oracle "
              f"{row['oracle']['reward']}, new tests {row['oracle'].get('new_tests')}, old tests "
              f"{row['oracle'].get('old_tests')}, lint {'clean' if row['lint_clean'] else 'PROBLEMS'}", flush=True)
    good = sum(r["passed"] for r in rows)
    print(f"{good} of {len(rows)} tasks pass. Saved: {OUT.relative_to(ROOT)}")
    return 0 if good == len(rows) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:] or None))
