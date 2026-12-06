"""`evobench go`: one question (which folder?), then the whole factory runs and shows everything live.

    evobench go "C:\\path\\to\\project"        (no folder: it asks for one)

1. It opens the live page (scripts/live.py, http://127.0.0.1:8766) in the browser.
2. It runs every step in order: map the code (scan, no AI) -> understand it (M1) -> ideas and task texts (M2) ->
   build, check, repair and pack every task (`run --all`: M3-M6).
3. Every step, thought, question, answer and AI cost goes to ONE story file, runs/<go id>/story.jsonl: the page and
   this window show it as it grows.
4. Money: the whole run has a dollar limit (default $25, EVOBENCH_USD_BUDGET under the run's own budget id). When an
   AI call would go over it, the call is refused, the step stops cleanly, and the person is asked whether to add
   another $25. Yes: the step runs again and goes on from the saved files and saved AI answers (nothing is paid twice).
   No (or no person at the keyboard): it stops; the same command later goes on from where it stopped.
"""

from __future__ import annotations

import contextlib
import json
import os
import socket
import subprocess
import sys
import time
import traceback
import webbrowser
from collections.abc import Callable
from pathlib import Path

from evobench.shared import story
from evobench.shared.config import PROJECT_ROOT
from evobench.shared.llm.cache import money_used


def request_start(models: str) -> float:
    """An API run is one request: it starts now. In Claude Code mode one request is several rounds (one go run each),
    so it starts when the Claude Code session began (scripts/claude_code_pending.py --begin); 0 when unknown."""
    from evobench.shared.config import load_settings

    try:
        manual = load_settings(models, require_keys=False).default.provider == "manual"
    except Exception:  # noqa: BLE001 - settings problems are reported by the steps themselves
        manual = False
    if not manual:
        return time.time()
    with contextlib.suppress(OSError, ValueError):
        return float((PROJECT_ROOT / ".cache" / "claude-code-since.txt").read_text(encoding="utf-8").strip())
    return 0.0


NEW_TASKS = "@tasks-of-this-run"      # placeholder in the build step: replaced by run_tasks() when it starts


def run_tasks(target, tasks: int, with_earlier: bool) -> list[str] | None:
    """What the build step works on: the task texts the idea step chose for THIS run (requested.json), plus every
    task text of earlier runs when the person asked for them (`--all`). None when there is nothing to build.
    Lesson (5 Dec): with `--all` alone, a run asked for 1 task worked on 12."""
    from evobench.m3_forward_engineering.station import specs_dir

    folder = specs_dir(target)
    earlier = sorted(p.parent.name for p in folder.glob("*/spec.json")
                     if not (p.parent / "EVIDENCE-ONLY.txt").exists()) if with_earlier else []   # never built
    new = []
    if tasks > 0:
        with contextlib.suppress(OSError, ValueError):
            new = json.loads((folder.parent / "requested.json").read_text(encoding="utf-8"))["accepted"]
        new = [s for s in new if (folder / s / "spec.json").exists()]
    chosen = list(dict.fromkeys([*new, *earlier]))
    if not chosen:
        return None
    others = len([s for s in chosen if s not in new])
    _tell("decide", f"tasks in this run: {len(chosen)} ({len(new)} new"
                    + (f", {others} from earlier runs)" if with_earlier else ")"),
          more="\n".join(chosen))
    return chosen


def settings_path(text: str) -> Path | None:
    """A project's saved settings file (config/target.*.yaml) given instead of a folder, else None. A released project
    on GitHub (click 8.5.1) is run this way, so the tasks carry its real commit and are built exactly as judges build
    them; a folder would be treated as a private local project (its own snapshot commit)."""
    p = Path(text)
    p = p if p.is_absolute() else PROJECT_ROOT / p
    in_config = p.parent.resolve() == (PROJECT_ROOT / "config").resolve()
    if p.suffix in (".yaml", ".yml") and p.is_file() and in_config and p.name.startswith("target."):
        return p.resolve()
    return None

PAGE_PORT = 8766
DEFAULT_MODELS = "config/models.gpt5.yaml"
STEP_LIMIT = 25.0
EXIT_AI = 2          # what every stage command returns when the AI could not answer (also: money limit reached)
EXIT_WAITING = 3     # Claude Code mode: work was left for Claude Code sessions (questions or role folders)


def _tell(kind: str, text: str, **kw) -> None:
    """A line of the go run itself (not of a module), unless a stage is named."""
    story.tell(kind, text, **{"stage": "", **kw})


def _page_running(port: int = PAGE_PORT) -> bool:
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


PAGE_VERSION = "9"     # = VERSION in scripts/live.py


def page_version(port: int = PAGE_PORT) -> str:
    """The version of the page server on the port ("" = an old one without the version address)."""
    import urllib.request

    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/version", timeout=2) as r:
            return str(json.loads(r.read()).get("version", ""))
    except (OSError, ValueError):
        return ""


def open_page() -> str:
    """Starts the live page in the background (it keeps running after this run, to read the story) and opens it."""
    url = f"http://127.0.0.1:{PAGE_PORT}"
    if _page_running() and page_version() != PAGE_VERSION:
        print("NOTE: an OLD live page server is still running, so the page shows the old design.\n"
              "  Stop it in cmd with this line, then run this command again:\n"
              f"  for /f \"tokens=5\" %p in ('netstat -ano ^| findstr :{PAGE_PORT} ^| findstr LISTENING') "
              "do taskkill /PID %p /F")
    if not _page_running():
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        subprocess.Popen([sys.executable, str(PROJECT_ROOT / "scripts" / "live.py"), str(PAGE_PORT)],
                         cwd=PROJECT_ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, creationflags=flags)
        for _ in range(20):
            if _page_running():
                break
            time.sleep(0.25)
    webbrowser.open(url)
    return url


def _ask_yes(question: str) -> bool:
    if not sys.stdin or not sys.stdin.isatty():
        return False
    try:
        return input(question).strip().lower() in ("y", "yes")
    except EOFError:
        return False


def _long(path: Path) -> str:
    """The path in the form that lets Windows handle more than 260 letters (the saved git folders are deep)."""
    full = os.path.abspath(path)
    return "\\\\?\\" + full if os.name == "nt" and not full.startswith("\\\\") else full


def _move(src: str, dest: str) -> None:
    """Moves a file or folder by renaming only: never copy-and-delete, so a stop half-way can lose nothing. Windows
    refuses to rename a folder that another program has open (an editor watching it): then its content moves piece by
    piece, and the empty folder is removed when that is allowed."""
    try:
        os.rename(src, dest)
        return
    except OSError:
        if not os.path.isdir(src):
            raise
    os.makedirs(dest, exist_ok=True)
    for name in os.listdir(src):
        _move(os.path.join(src, name), os.path.join(dest, name))
    with contextlib.suppress(OSError):
        os.rmdir(src)                       # only ever removes an EMPTY folder


def move_old_results(project: str) -> list[str]:
    """Moves everything the factory made for one project to .cache/backup/<project>-<month+day-time>/ and gives
    the moved paths (a short name: deep paths stay readable for other Windows programs). Measurements of the unchanged
    project (its passing tests, coverage, the git copy) stay: they would come out the same."""
    cache = PROJECT_ROOT / ".cache"
    found = [*(cache / "understand").glob(f"{project}-*"), *(cache / "opportunity").glob(f"{project}-*"),
             *(cache / "build").glob(f"{project}-*"), PROJECT_ROOT / f"tasks-{project}"]
    found = [p for p in found if p.exists()]
    if not found:
        return []
    backup = cache / "backup" / f"{project}-{time.strftime('%m%d-%H%M%S')}"
    moved = []
    for p in found:
        dest = backup / p.parent.name / p.name if p.parent != PROJECT_ROOT else backup / p.name
        dest.parent.mkdir(parents=True, exist_ok=True)
        _move(_long(p), _long(dest))
        moved.append(f"{p.relative_to(PROJECT_ROOT)} -> {dest.relative_to(PROJECT_ROOT)}")
    return moved


def go(folder: str, **options) -> int:
    """The whole run (see _go). An unexpected error is told in the story, so the live page never just looks stuck."""
    try:
        return _go(folder, **options)
    except KeyboardInterrupt:
        _tell("problem", "the run stopped: the person stopped it. 'Go on' continues from here.")
        return 130
    except Exception as err:
        _tell("problem", f"the run stopped because of an error in the factory: {type(err).__name__}: {str(err)[:300]}",
              more=traceback.format_exc())
        return 1


def _go(folder: str, *, models: str = DEFAULT_MODELS, tasks: int = 6, jobs: int = 3, limit: float = STEP_LIMIT,
       page: bool = True, run_id: str | None = None, ask: Callable[[str], bool] = _ask_yes,
       cli_main: Callable[[list[str]], int] | None = None, fresh: bool = False, effort: str = "",
       with_earlier: bool = False, harder: bool = False) -> int:
    """fresh=True: start from first. Everything made earlier for this project is MOVED (never deleted) to
    .cache/backup/<name>-<time>/, and earlier saved AI answers are not used: the AI is asked again.
    fresh=False: go on from what was made and saved (free where nothing changed). effort: how long a thinking model
    thinks first (minimal / low / medium / high; "" = as the settings file says)."""
    from evobench import cli
    from evobench.m1_reverse_engineering import detect

    main = cli_main or cli.main
    run_id = run_id or time.strftime("go-%Y%m%d-%H%M%S")
    folder_out = PROJECT_ROOT / "runs" / run_id
    folder_out.mkdir(parents=True, exist_ok=True)
    (folder_out / "pid").write_text(str(os.getpid()), encoding="utf-8")     # the live page: is this run still alive?
    os.environ.update(EVOBENCH_STORY=str(folder_out / "story.jsonl"), EVOBENCH_KEEP_STORY="1", EVOBENCH_RUN_ID=run_id,
                      EVOBENCH_BUDGET_ID=run_id, EVOBENCH_USD_BUDGET=str(limit))
    os.environ.pop("EVOBENCH_REUSE_SINCE", None)
    os.environ.pop("EVOBENCH_EFFORT", None)
    os.environ.pop("EVOBENCH_DIFFICULTY", None)
    os.environ["EVOBENCH_REQUEST_SINCE"] = str(request_start(models))   # what counts as a NEW task (opportunity)
    if harder:                       # M2 asks for bigger features that cross several parts (stakeholder.harder)
        os.environ["EVOBENCH_DIFFICULTY"] = "hard"
    if effort:
        os.environ["EVOBENCH_EFFORT"] = effort
    if page:
        print(f"live page: {open_page()}   (it shows this run as it goes)")

    folder = folder.strip().strip('"').strip("'")
    settings_file = settings_path(folder)
    if settings_file:          # a saved settings file, used as it is (e.g. click 8.5.1 from GitHub, real commit)
        from evobench.shared.target import load_target
        target = load_target(settings_file)
        target_file = settings_file.relative_to(PROJECT_ROOT).as_posix()
    else:                      # a folder: its settings are found by plain code (a private snapshot of the folder)
        try:
            target = detect.detect(folder)
        except detect.DetectError as err:
            _tell("problem", f"this folder cannot be used: {err}")
            return 1
        target_file = f"config/{detect.save(target).name}"
    _tell("step", f"evobench go: {target.name} ({folder})",
          more=f"settings: {target_file}\nAI models: {models}" + (f", thinking effort {effort}" if effort else "")
          + f"\nmoney limit: ${limit:.0f} (asks before more)\nmode: "
          + ("start from first (old results moved to a backup; the AI is asked again)" if fresh
             else "go on from what was made and saved earlier"))
    if fresh:
        moved = move_old_results(target.name)
        os.environ["EVOBENCH_REUSE_SINCE"] = time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime())
        _tell("decide", "start from first: earlier results were moved to a backup folder (nothing is deleted), and "
                        "earlier saved AI answers are not used", more="\n".join(moved) or "nothing was made before")
    else:
        _tell("decide", "go on: what was made and checked earlier is reused; only what is missing is done (saved AI "
                        "answers are free)")
    if tasks <= 0 and not with_earlier:
        _tell("problem", "nothing to do: ask for at least 1 new task, or also include the tasks of earlier runs")
        return 1
    base = ["--models", models, "--target", target_file]
    steps = [
        ("map", "map the code: files, functions, links, tests (plain code, no AI)", ["scan"]),
        ("M1", "M1 understand: what the code does, every feature with its proof line", ["understand"]),
        ("M2", "M2 ideas: what is missing, personas invent features, task texts are written and checked",
         ["opportunity", "--tasks", str(tasks)]),
        ("", "M3-M6 for every task: blind build, check, repair, pack",
         ["run", NEW_TASKS, "--out", f"tasks-{target.name}", "--jobs", str(jobs)]),
    ]
    if tasks <= 0:                       # only the tasks of earlier runs: no reading, no new ideas
        steps = [steps[0], steps[3]]
    info = {"project": target.name, "folder": folder, "models": models, "limit": limit, "tasks": tasks,
            "with_earlier": with_earlier, "harder": harder,
            "effort": effort, "fresh": fresh, "reuse_since": os.environ.get("EVOBENCH_REUSE_SINCE", ""),
            "started": time.strftime("%Y-%m-%d %H:%M:%S"), "steps": [what for _, what, _ in steps]}

    def save_info() -> None:              # the live page reads it (project, money limit, the plan)
        (folder_out / "go.json").write_text(json.dumps({**info, "limit": limit}, indent=1), encoding="utf-8")
    save_info()
    for n, (stage, what, args) in enumerate(steps, start=1):
        if NEW_TASKS in args:
            chosen = run_tasks(target, tasks, with_earlier)
            if chosen is None:
                _tell("skip", f"step {n} of {len(steps)}: no task text is ready for this run yet, so nothing is "
                              "built", stage=stage)
                return 1
            args = [a for x in args for a in (chosen if x == NEW_TASKS else [x])]
        while True:
            _tell("step", f"step {n} of {len(steps)}: {what}", stage=stage)
            code = main(base + args)
            spent = money_used(run_id)
            over = spent >= limit - 0.5 and (code == EXIT_AI or args[0] == "run")
            if not over:
                break
            _tell("problem", f"the money limit is reached: about ${spent:.2f} of ${limit:.2f} spent")
            if not ask(f"\nThe ${limit:.0f} limit is reached (about ${spent:.2f} spent). "
                       f"Add another ${STEP_LIMIT:.0f} and go on? (y/n): "):
                _tell("decide", "stopped at the money limit; the same command goes on from here later "
                                     "(saved answers are free)")
                return EXIT_AI
            limit += STEP_LIMIT
            os.environ["EVOBENCH_USD_BUDGET"] = str(limit)
            save_info()
            _tell("decide", f"the person allowed more: the new limit is ${limit:.0f}; step {n} goes on from "
                                 "its saved files")
        if code == EXIT_WAITING:          # Claude Code mode only (provider "manual"): never happens with an API
            _tell("skip", f"waiting for Claude Code: step {n} left work for separate Claude Code sessions; when it is "
                          "done, the same command goes on from here",
                  more="list the open work: python scripts/claude_code_pending.py\n"
                       "in Claude Code: /evobench does it all (one fresh session per role, so the roles stay blind)")
            return code
        if code not in (0, 1) or (code == 1 and args[0] == "scan"):
            _tell("problem", f"step {n} stopped (exit {code}); the lines above say why. The same command goes "
                                  "on from here when it is fixed.")
            return code
        if code == 1 and args[0] != "run":     # e.g. fewer task texts than asked for: the rest still goes on
            _tell("think", f"step {n} finished with gaps (the lines above say which); the next step uses "
                                "what was made")
    out = PROJECT_ROOT / f"tasks-{target.name}"
    packed = sorted(p.parent.name for p in out.glob("*/task.toml"))
    spent = money_used(run_id)
    where = f"story: {folder_out / 'story.jsonl'}\ntasks folder: {out}\n" + "\n".join(f"packed: {p}" for p in packed)
    if code == 0:
        _tell("done", f"finished: every task reached its end; {len(packed)} packed; about ${spent:.2f} spent",
                   more=where)
    else:                         # honest: the run ended, but not every task got to the end
        _tell("problem", f"the run ended, but not every task finished ({len(packed)} packed); the '!' lines "
                              f"above say why; about ${spent:.2f} spent. The same command goes on from here.",
                   more=where)
    print(f"\n{'DONE' if code == 0 else 'ENDED, NOT ALL TASKS FINISHED'}. Packed tasks: {len(packed)} in {out}\n"
          f"About ${spent:.2f} spent.")
    return code
