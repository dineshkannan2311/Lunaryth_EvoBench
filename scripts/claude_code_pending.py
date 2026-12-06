"""What the factory is waiting for in Claude Code mode (config/models.manual.yaml). Plain code, no AI, no keys.

    python scripts/claude_code_pending.py            list the open work, one line each
    python scripts/claude_code_pending.py --json     the same as JSON (the /evobench skill reads this)
    python scripts/claude_code_pending.py --begin    start a session: leftovers from before now (old runs) do not count
    python scripts/claude_code_pending.py --tell     also put a "waiting for Claude Code" line in the newest run's
                                                     story, so the live page shows what is open

In Claude Code mode the factory never calls an AI. It leaves two kinds of open work and stops (exit code 3):
  question   .cache/handoff/<id>.prompt.md          answer = <id>.answer.json next to it (JSON in the given format)
  workspace  .cache/build/<project>/<task>/<role>/  a private folder with BRIEF.md: the role does its work there
                                                     (edits repo/, writes out/...) as the brief says
Each item must be done by its OWN fresh session that sees only that file or folder, so the roles stay blind.
Then the same `evobench go` command goes on from where it stopped. API mode never creates these files.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from evobench.shared.config import CACHE_DIR  # noqa: E402

ROLES = ("developer", "alt_developer", "tester", "mutator", "repair_wording", "repair_tests")
DONE_WHEN = {
    "developer": "out/approach.md written and scripts/check_build.py prints OK",
    "alt_developer": "out/approach.md written and scripts/check_build.py prints OK",
    "tester": "out/<feature test file>, out/probes.py and out/ambiguities.json written and check_build.py prints OK",
    "mutator": "out/mutants.json written",
    "repair_wording": "out/changes.json written",
    "repair_tests": "out/changes.json written",
}


def _role_done(role: str, folder: Path) -> bool:
    out = folder / "out"
    if (folder / "result.json").exists():
        return True
    if role in ("developer", "alt_developer"):
        return (out / "approach.md").exists()
    if role == "tester":
        return (out / "probes.py").exists() and (out / "ambiguities.json").exists() and any(out.glob("test_*.py"))
    if role == "mutator":
        return (out / "mutants.json").exists()
    return (out / "changes.json").exists()


def since(cache: Path = CACHE_DIR) -> float:
    """Start time of the current Claude Code session (written by --begin); older leftovers (for example folders of
    earlier API runs) are not open work. 0 = no session started: everything counts."""
    mark = cache / "claude-code-since.txt"
    try:
        return float(mark.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return 0.0


def begin(cache: Path = CACHE_DIR) -> None:
    cache.mkdir(parents=True, exist_ok=True)
    (cache / "claude-code-since.txt").write_text(f"{time.time() - 5:.0f}\n", encoding="utf-8")


def pending(cache: Path = CACHE_DIR) -> list[dict]:
    items: list[dict] = []
    start = since(cache)
    for q in sorted((cache / "handoff").glob("*.prompt.md")):
        answer = q.with_name(q.name.replace(".prompt.md", ".answer.json"))
        if not answer.exists() and q.stat().st_mtime >= start:
            items.append({"kind": "question", "id": q.name.split(".")[0], "task": "", "role": "question",
                          "open": str(q), "write": str(answer),
                          "done_when": f"{answer.name} holds valid JSON in the format the question gives"})
    build = cache / "build"
    if build.exists():
        for project in sorted(p for p in build.iterdir() if p.is_dir()):
            for task in sorted(p for p in project.iterdir() if p.is_dir()):
                for role in ROLES:
                    folder = task / role
                    if (folder / "BRIEF.md").exists() and (folder / "role.json").exists() \
                            and (folder / "BRIEF.md").stat().st_mtime >= start \
                            and not _role_done(role, folder) and not (task / "DISCARDED.json").exists():
                        items.append({"kind": "workspace", "id": f"{task.name}/{role}", "task": task.name,
                                      "role": role, "open": str(folder / "BRIEF.md"), "write": str(folder),
                                      "done_when": DONE_WHEN[role]})
    return items


def _newest_story() -> Path | None:
    runs = sorted((ROOT / "runs").glob("go-*/story.jsonl"), key=lambda p: p.stat().st_mtime)
    return runs[-1] if runs else None


def tell(items: list[dict]) -> None:
    story_file = _newest_story()
    if story_file is None:
        return
    os.environ["EVOBENCH_STORY"] = str(story_file)
    os.environ.setdefault("EVOBENCH_QUIET", "1")
    from evobench.shared import story

    if not items:
        story.tell("done", "Claude Code mode: nothing is waiting; run the same go command again to go on", stage="")
        return
    for it in items:
        who = "a question" if it["kind"] == "question" else it["role"]
        story.tell("skip", f"waiting for Claude Code: {who}" + (f" for {it['task']}" if it["task"] else ""),
                   task=it["task"], agent="" if it["kind"] == "question" else it["role"],
                   more=f"open: {it['open']}\ndone when: {it['done_when']}", stage="")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--json", action="store_true", help="print JSON")
    ap.add_argument("--tell", action="store_true", help="also show the open work on the live page")
    ap.add_argument("--begin", action="store_true",
                    help="start a Claude Code session: work left over from before now is not counted")
    args = ap.parse_args()
    if args.begin:
        begin()
    items = pending()
    if args.tell:
        tell(items)
    if args.json:
        print(json.dumps(items, indent=1))
    elif not items:
        print("Nothing is waiting for Claude Code.")
    else:
        print(f"{len(items)} item(s) waiting for Claude Code:")
        for it in items:
            print(f"  {it['kind']:9} {it['id']}\n            open: {it['open']}\n"
                  f"            done when: {it['done_when']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
