"""`evobench run`: drives each task through build -> evaluate -> (repair -> evaluate)* -> judge, tasks in parallel.

Resumes from the files on disk: the next step of a task is read from what is already saved, so a stopped run
can be started again and it goes on where it stopped (saved AI answers are free; see llm/cache.py).

    no answer for a role (result.json)           -> build --roles <missing>
    evaluation.json missing or older than inputs -> evaluate
    verdict strong, mutation testing not done    -> mutate              (do the tests catch planted mistakes?)
    ... some mistakes missed                     -> repair              (stronger tests; own rounds, never discards)
    ... all caught, or the rest listed openly    -> judge --no-harbor   (then: packed, done)
    verdict evolve                               -> repair              (repair stops itself after max rounds)
    verdict rejected / DISCARDED.json            -> stop

Early stop: a step that fails and does not lead to an end state stops that task (no blind retries).
Each step runs as its own `python -m evobench.cli ...` process (a crash stays in one task).

Every run writes runs/<run-id>/: run.json (per task: steps, exit codes, end state), logs/<slug>.log and
usage.json (tokens per task, agent and model, from the usage ledger; cached = saved answers, no cost).
With --budget the run gets its own token budget (budget id = run id).
"""

from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from pathlib import Path

from evobench.shared.config import CACHE_DIR, PROJECT_ROOT
from evobench.shared.target import Target
from evobench.shared.textio import read_text, write_text

ROLES = ("developer", "alt_developer", "tester")
END_STATES = {"packed", "rejected", "discarded"}
MAX_STEPS = 12   # safety net: no task takes more steps than this in one run
WAITING_EXIT = 3  # a step's exit code in Claude Code mode when it left work for Claude Code sessions


@dataclass
class TaskRun:
    slug: str
    steps: list[dict] = field(default_factory=list)
    state: str = ""          # end state, or "stopped: <why>"


def _mtime(p: Path) -> float:
    return p.stat().st_mtime if p.exists() else 0.0


def next_step(task_dir: Path, packed_dir: Path) -> list[str] | str:
    """The next evobench command for one task (without the slug), or an end state as text."""
    if (packed_dir / "MANIFEST.sha256").exists():     # the seal is the last file written: a half-written folder
        return "packed"                                  # (packing stopped midway) is packed again
    if (task_dir / "DISCARDED.json").exists():
        return "discarded"
    missing = [r for r in ROLES if not (task_dir / r / "result.json").exists()]
    if missing:
        return ["build", "--roles", ",".join(missing)]
    ev = task_dir / "evaluation.json"
    inputs = max(_mtime(task_dir / r / "result.json") for r in ROLES)
    hist = task_dir / "repair-history.json"
    if hist.exists():
        rounds = json.loads(read_text(hist)).get("rounds", [])
        last = rounds[-1] if rounds else {}
        if last and all(last.get(k, {}).get("status") != "pending" for k in ("wording", "tests")):
            inputs = max(inputs, _mtime(hist))
    if not ev.exists() or _mtime(ev) < inputs:
        return ["evaluate"]
    verdict = json.loads(read_text(ev)).get("verdict", "")
    if verdict == "strong":
        mut, gaps = task_dir / "mutation.json", task_dir / "known-gaps.json"
        if _mtime(mut) < _mtime(ev):
            return ["mutate"]
        missed = [f for f in json.loads(read_text(mut)).get("findings", []) if f.get("route") == "add-test"]
        if missed and _mtime(gaps) < _mtime(mut):
            return ["repair"]
        return ["judge", "--no-harbor"]
    if verdict == "evolve":
        return ["repair"]
    return "rejected"


WHY_STEP = {   # why this step is next, for the story
    "build": "no answer yet from: {roles}. Each helper works blind: none sees the others' work",
    "evaluate": "there are new answers or repairs since the last check, so check again",
    "repair": "the last check said 'evolve': repair the part at fault (the task text or the tests)",
    "mutate": "the answers are good; now plant mistakes in them to see if the tests notice",
    "judge": "the last check said 'strong': pack the task and seal it",
}


STAGE_OF_STEP = {"build": "M3", "evaluate": "M4", "mutate": "M4", "repair": "M5", "judge": "M6"}


def _tell(kind: str, text: str, slug: str, more: str = "", stage: str = "") -> None:
    from evobench.shared import story

    story.tell(kind, text, more=more, task=slug, screen=False, stage=stage)  # the run's screen shows the story file


def _run_task(slug: str, build_root: Path, out: Path, cli: list[str], env: dict, log: Path,
              dry_run: bool) -> TaskRun:
    tr = TaskRun(slug)
    with open(log, "a", encoding="utf-8") as fh:
        for n in range(MAX_STEPS):
            step = next_step(build_root / slug, out / slug)
            if isinstance(step, str):
                tr.state = step
                if n == 0 and step == "packed":      # nothing to do in this run: say so, with its stage
                    _tell("done", "task finished: packed (already packed in an earlier run; kept as it is, no AI)",
                          slug, stage="M6")
                else:
                    _tell("done", f"task finished: {step}", slug)
                return tr
            why = WHY_STEP.get(step[0], "").format(roles=step[-1] if step[0] == "build" else "")
            _tell("step", f"next step: {step[0]}" + (f" - {why}" if why else ""), slug,
                  stage=STAGE_OF_STEP.get(step[0], ""))
            if step[0] == "judge":
                step = step + ["--out", str(out)]
            if dry_run:
                tr.steps.append({"step": " ".join(step), "exit": None})
                tr.state = "dry run: next step only"
                return tr
            fh.write(f"\n===== {time.strftime('%H:%M:%S')} {' '.join(step)}\n")
            fh.flush()
            start = time.time()
            res = subprocess.run(cli + [step[0], slug] + step[1:], cwd=PROJECT_ROOT, stdout=fh,
                                 stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", env=env)
            fh.write(f"===== exit {res.returncode}\n")
            fh.flush()
            tr.steps.append({"step": " ".join(step), "exit": res.returncode, "seconds": round(time.time() - start)})
            if res.returncode != 0:
                after = next_step(build_root / slug, out / slug)
                if step[0] == "mutate" and after != ["mutate"]:
                    continue        # it ran; "not passed" only means the tests must get stronger
                if res.returncode == WAITING_EXIT and not (isinstance(after, str) and after in END_STATES):
                    # Claude Code mode only (provider "manual"): the step left work for Claude Code sessions
                    tr.state = f"waiting for Claude Code at {step[0]}; see {log}"
                    _tell("skip", f"waiting for Claude Code: {step[0]} left work for separate sessions", slug,
                          stage=STAGE_OF_STEP.get(step[0], ""),
                          more="list it: python scripts/claude_code_pending.py (or run /evobench in Claude Code)")
                    return tr
                if not (isinstance(after, str) and after in END_STATES):
                    fh.flush()
                    tail = read_text(log)[-4000:]
                    why = ("money limit reached" if "money limit reached" in tail
                           else "token limit reached" if "token budget used up" in tail
                           else "no internet connection" if "no internet:" in tail
                           else "no saved answer (replay mode)" if "ReplayMissError" in tail
                           else f"{step[0]} failed (exit {res.returncode})")
                    tr.state = f"stopped: {why} at {step[0]}; see {log}"
                    _tell("problem", f"task stopped: {why} at {step[0]}", slug, more=tail[-1500:],
                          stage=STAGE_OF_STEP.get(step[0], ""))
                    return tr
        tr.state = f"stopped: more than {MAX_STEPS} steps"
    return tr


def usage_summary(run_id: str, db_path: Path = CACHE_DIR / "llm.sqlite") -> dict:
    """Tokens of this run per task (tag), agent and model, from the usage ledger."""
    if not db_path.exists():
        return {"run_id": run_id, "rows": [], "new_tokens": 0}
    db = sqlite3.connect(str(db_path), timeout=120)
    try:
        rows = db.execute(
            "SELECT tag, agent, provider, model, cached, COUNT(*), SUM(input_tokens), SUM(output_tokens) "
            "FROM usage WHERE run_id = ? GROUP BY tag, agent, provider, model, cached ORDER BY tag, agent",
            (run_id,)).fetchall()
    except sqlite3.OperationalError:   # no usage table yet
        rows = []
    finally:
        db.close()
    out = [{"task": t, "agent": a, "model": f"{p}/{m}", "cached": bool(c), "calls": n,
            "input_tokens": i or 0, "output_tokens": o or 0} for t, a, p, m, c, n, i, o in rows]
    return {"run_id": run_id, "rows": out,
            "new_tokens": sum(r["input_tokens"] + r["output_tokens"] for r in out if not r["cached"])}


def run(target: Target, slugs: list[str], *, models: str, target_file: str, out: Path, jobs: int = 3,
        budget: int = 0, dry_run: bool = False, run_id: str | None = None,
        build_root: Path | None = None, runs_dir: Path | None = None) -> dict:
    from evobench.m3_forward_engineering.workspace import build_root as _build_root

    run_id = run_id or time.strftime("run-%Y%m%d-%H%M%S")
    folder = (runs_dir or PROJECT_ROOT / "runs") / run_id
    (folder / "logs").mkdir(parents=True, exist_ok=True)
    root = build_root or _build_root(target)
    cli = [sys.executable, "-m", "evobench.cli"] + (["--models", models] if models else []) \
        + (["--target", target_file] if target_file else [])
    base_env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1", "EVOBENCH_RUN_ID": run_id}
    if budget:
        base_env.update(EVOBENCH_TOKEN_BUDGET=str(budget), EVOBENCH_BUDGET_ID=run_id)
    record = {"run_id": run_id, "started": time.strftime("%Y-%m-%d %H:%M:%S"), "models": models,
              "target": target_file, "out": str(out), "jobs": jobs, "budget": budget, "dry_run": dry_run,
              "tasks": {}}
    # The story: every step of every task (also inside the step processes) writes to one file; this process shows it
    # on the screen as it grows, and scripts/live.py shows it as a page.
    from threading import Event, Thread

    from evobench.shared import story

    keep = os.environ.get("EVOBENCH_KEEP_STORY") and os.environ.get("EVOBENCH_STORY")   # `evobench go`: one story
    story_file = Path(keep) if keep else folder / "story.jsonl"
    base_env["EVOBENCH_STORY"] = str(story_file)
    old_story = os.environ.get("EVOBENCH_STORY")
    os.environ["EVOBENCH_STORY"] = str(story_file)
    stop = Event()
    seen = story_file.stat().st_size if story_file.exists() else 0     # `evobench go`: earlier steps already shown
    shower = Thread(target=story.follow, args=(story_file, stop), kwargs={"start": seen}, daemon=True)
    shower.start()
    _tell("step", f"run {run_id}: {len(slugs)} task(s), {jobs} at the same time"
                  + (f", token limit {budget:,}" if budget else ""), "", more="\n".join(slugs))
    try:
        with ThreadPoolExecutor(max_workers=max(1, min(jobs, len(slugs) or 1))) as ex:
            futures = {ex.submit(_run_task, s, root, out, cli, {**base_env, "EVOBENCH_USAGE_TAG": s},
                                 folder / "logs" / f"{s}.log", dry_run): s for s in slugs}
            for f in futures:
                tr = f.result()
                record["tasks"][tr.slug] = asdict(tr)
                write_text(folder / "run.json", json.dumps(record, indent=1))
        _tell("done", "run finished", "", more="\n".join(f"{s}: {t['state']}" for s, t in record["tasks"].items()))
    finally:
        stop.set()
        shower.join(timeout=5)
        if old_story is None:
            os.environ.pop("EVOBENCH_STORY", None)
        else:
            os.environ["EVOBENCH_STORY"] = old_story
    record["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    write_text(folder / "run.json", json.dumps(record, indent=1))
    usage = usage_summary(run_id)
    write_text(folder / "usage.json", json.dumps(usage, indent=1))
    record["usage_new_tokens"] = usage["new_tokens"]
    record["folder"] = str(folder)
    return record
