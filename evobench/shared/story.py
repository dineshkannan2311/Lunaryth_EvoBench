"""The factory's story: what it is doing, what it found, what it thinks and what it decided, the way Claude Code shows
its work. Each event is one line on the screen and one JSON line in the story file, which the live page
(scripts/live.py) shows as it grows.

    step    >>  a new step starts (M4 check of a task)
    doing   ..  what it does now
    found   *   a fact it found
    think   ?   what the facts mean, and why
    decide  =>  what it decided, and what comes next
    problem !   something went wrong or was refused
    ai      AI  an AI call: who, how long, tokens and cost
    done    OK  a task or a run is finished

The story file is EVOBENCH_STORY (the orchestrator gives each run its own: runs/<id>/story.jsonl), else
.cache/story.jsonl. GPT-5 keeps its own thinking hidden; the story shows the factory's reasons and each agent's own
written explanation, never invented thoughts. EVOBENCH_QUIET=1: nothing on the screen (the file is still written).
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from threading import Event, Lock

LABEL = {"step": ">>", "doing": "..", "found": "* ", "think": "? ", "decide": "=>", "problem": "! ", "ai": "AI",
         "done": "OK", "tool": "->", "skip": "--"}
#   tool  ->  an agent looked something up in the project; `more` = the true answer plain code gave
#   skip  --  something is NOT done, and why (built earlier, nothing to fix, switched off)
MORE_LINES = 8          # lines of `more` shown on the screen (the page shows all)
_lock = Lock()


def path() -> Path:
    from evobench.shared.config import CACHE_DIR

    return Path(os.environ.get("EVOBENCH_STORY") or Path(CACHE_DIR) / "story.jsonl")


def tell(kind: str, text: str, *, more: str = "", task: str = "", screen: bool = True, stage: str | None = None,
         agent: str = "", note: str = "", ref: str = "") -> None:
    """screen=False: only into the file (a process that already shows the file on the screen, the orchestrator).
    stage: the module (map, M1..M6; default: env EVOBENCH_STAGE, set by each command). agent: who acts. note: a short
    second line (why an agent asked). ref: links lines of one thing (an AI call's start and end)."""
    event = {"time": time.strftime("%H:%M:%S"), "ts": round(time.time(), 2), "kind": kind if kind in LABEL else "doing",
             "stage": os.environ.get("EVOBENCH_STAGE", "") if stage is None else stage,
             "task": task or os.environ.get("EVOBENCH_USAGE_TAG", ""), "text": text.strip(), "more": more.strip()}
    event.update({k: v for k, v in (("agent", agent), ("note", note.strip()), ("ref", ref)) if v})
    line = json.dumps(event, ensure_ascii=False)
    with _lock:
        try:
            target = path()
            target.parent.mkdir(parents=True, exist_ok=True)
            with open(target, "ab") as fh:     # bytes: the same "\n" on every system; whole lines, also in parallel
                fh.write((line + "\n").encode("utf-8"))
        except OSError:
            pass                                              # the story helps a person; it never stops the factory
        if screen and not os.environ.get("EVOBENCH_QUIET"):
            print(render(event), file=sys.stderr, flush=True)


def _easy(event: dict) -> str:
    """One line in simple words for the screen; the details are on the live page (a problem keeps its first ones)."""
    from evobench.shared import plain

    kind, agent = event["kind"], event.get("agent", "")
    name = f"{plain.who(agent)}: " if agent else ""
    text = plain.ai(event["text"]) if kind == "ai" else name + plain.say(event)
    task = f"[{plain.task(event['task'])[:28]}] " if event.get("task") else ""
    out = f"  {event['time']}  {LABEL.get(kind, '..')} {task}{text}"
    if kind == "problem" and event.get("more"):
        out += "".join(f"\n{' ' * 15}| {m}" for m in event["more"].splitlines()[-4:])
    return out


def render(event: dict) -> str:
    if os.environ.get("EVOBENCH_WORDS") != "exact":       # simple words (user, 3 Dec); "exact" = the full sentences
        return _easy(event)
    task = f"[{event['task'][:28]}] " if event.get("task") else ""
    stage = f"{event.get('stage', '')[:3]:<3} " if event.get("stage") else ""
    note = f"  ({event['note']})" if event.get("note") else ""
    agent, text = event.get("agent", ""), event["text"]
    who = f"{agent}: " if agent and not text.startswith(agent) else ""
    out = f"  {event['time']}  {stage}{LABEL.get(event['kind'], '..')} {task}{who}{text}{note}"
    more = event.get("more", "").splitlines()
    if more:
        pad = " " * 15
        out += "".join(f"\n{pad}| {m}" for m in more[:MORE_LINES])
        if len(more) > MORE_LINES:
            out += f"\n{pad}| ... ({len(more) - MORE_LINES} more lines on the live page)"
    return out


def follow(file: Path, stop: Event, out=sys.stderr, every: float = 0.5, start: int = 0) -> None:
    """Prints the events other processes add to `file` until `stop` is set (the orchestrator's screen)."""
    seen = start
    while True:
        done = stop.is_set()
        if file.exists():
            with open(file, "rb") as fh:
                fh.seek(seen)
                chunk = fh.read()
            whole = chunk[:chunk.rfind(b"\n") + 1]            # a half-written last line waits for the next round
            seen += len(whole)
            for raw in whole.decode("utf-8", errors="replace").splitlines():
                try:
                    print(render(json.loads(raw)), file=out, flush=True)
                except ValueError:
                    continue
        if done:
            return
        stop.wait(every)


def say(text: str) -> None:
    """A module's plain progress line (its `log`) as a story line: the first line, the rest as details."""
    first, *rest = text.strip().splitlines() or [""]
    busy = first.endswith(("...", "\u2026")) or first.startswith(("asking", "checking", "writing", "building"))
    tell("doing" if busy else "found", first, more="\n".join(rest))
