# ruff: noqa: E501  (a few long data lines on purpose)
"""EvoBench live: watch the factory think and work, module by module, the way Claude Code shows its work.

    python scripts/live.py            then open http://127.0.0.1:8766      (`evobench go` opens it by itself)

The page reads the newest story file (runs/<id>/story.jsonl, or .cache/story.jsonl) as it grows and shows:
  - the factory line on the left: Map, M1 Understand ... M6 Pack; each waiting, working, done, or with problems
  - NOW: what it is doing this second, and every AI call still running, with a timer
  - the project size and the plan it chose (small: read it all at once; big: map first, then part by part)
  - one card per task: build, check, repair, pack
  - the transcript: steps, thinking, look-ups with their true answers, decisions, problems, skipped work, AI cost
One page (5 Dec 2026, Gayu: "one single run, not two separate things"): / = the three-part view (tasks, the
factory's progress, the 3D arena that explains the architecture; files in scripts/static/) with the "New run" panel.
/classic, the older page, now forwards to /. Finished tasks (tasks/) and their proof sheets (evidence/) can be read,
never changed.

It reads only story.jsonl and go.json files under runs/ and .cache/, tasks/, evidence/, the model settings files' names and models, and
the known project folders (config/target.*.yaml); never .env. Standard library only.

Start panel (user, 3 Dec 2026: "a slider through which I can change the AI", "start from first or reuse"): the page
can start ONE `evobench go` run in a new console window (so the money question can be answered there). Only this
computer can reach the server (127.0.0.1), and a start needs the page's own secret token in a header, so another web
site cannot start a run. It refuses while a run is going.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import re
import secrets
import shutil
import sqlite3
import subprocess
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from evobench.shared import plain  # noqa: E402  (standard library only)

PORT = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 8766
MAX_BYTES = 2_000_000        # one answer sends at most this much of a story file
VERSION = "9"                # `evobench go` compares it, to tell when an old page server is still running
TOKEN = secrets.token_hex(16)
EFFORTS = ("", "minimal", "low", "medium", "high")
_started: dict = {}          # the run this server started: {"proc": Popen, "at": time}


def _default_model(text: str) -> tuple[str, str]:
    """(model, effort) of the `default:` block of a settings file, read as text (no yaml library needed)."""
    m = re.search(r"^default:\s*\n((?:[ \t]+.*\n?|\s*\n)+)", text, re.M)
    block = m.group(1) if m else ""
    model = re.search(r"^\s+model:\s*['\"]?([^'\"\s#]+)", block, re.M)
    effort = re.search(r"^\s+effort:\s*['\"]?([a-z]+)", block, re.M)
    return (model.group(1) if model else "?"), (effort.group(1) if effort else "")


NOTES = {"gpt5": "recommended: tested on every module", "gpt-6.2-sol": "newer; $2 in, $10 out per million tokens",
         "mixed": "DeepSeek-V4-Pro + gpt-5 (two AI companies)", "deepseek": "DeepSeek Pro + Flash",
         "deepseek-pro": "DeepSeek-V4-Pro for every agent",
         "openrouter": "OpenRouter: several AI companies, one key (needs credit)",
         "claude": "Anthropic only: Claude Sonnet 5.5 (needs Anthropic credit)"}


CLAUDE_CODE = "claude-code"    # the start panel's choice for Claude Code mode (no API keys; see .claude/skills/evobench)


def find_claude() -> str:
    """The `claude` command (Claude Code): on the PATH, or the copy inside the VS Code extension. "" = not found."""
    found = shutil.which("claude")
    if found:
        return found
    for editor in (".vscode", ".vscode-insiders", ".cursor", ".windsurf"):
        bins = (Path.home() / editor / "extensions").glob("anthropic.claude-code-*/resources/native-binary/claude*")
        for b in sorted(bins, key=lambda p: p.stat().st_mtime, reverse=True):
            if b.is_file():
                return str(b)
    return ""


def from_github() -> list[dict]:
    """Settings files of released projects that are fetched from GitHub at a fixed commit (no local folder), one per
    commit: e.g. click 8.5.1. Picking one runs the factory on exactly that commit, as the judges build it."""
    out, seen = [], set()
    for p in sorted((ROOT / "config").glob("target.*.yaml")) + [ROOT / "config" / "target.yaml"]:
        with contextlib.suppress(OSError):
            text = p.read_text(encoding="utf-8")
            if re.search(r"^local_path:", text, re.M) or not re.search(r"^repository_url:\s*https://github\.com/", text, re.M):
                continue
            name = (re.search(r"^name:\s*(\S+)", text, re.M) or [None, "project"])[1]
            tag = (re.search(r"^base_tag:\s*['\"]?([^'\"\s]+)", text, re.M) or [None, ""])[1]
            commit = (re.search(r"^base_commit:\s*([0-9a-f]{40})", text, re.M) or [None, ""])[1]
            if commit and commit not in seen and "dev" not in tag:      # released versions only (rules: a stable release)
                seen.add(commit)
                out.append({"name": f"{name} {tag} (from GitHub, commit {commit[:12]})", "folder": f"config/{p.name}"})
    return out


def earlier_tasks(folder: str) -> int:
    """How many task texts earlier runs wrote for this project (shown next to the checkbox). 0 when unknown."""
    from evobench.m3_forward_engineering.station import specs_dir
    from evobench.shared.target import load_target

    folder = (folder or "").strip().strip('"')
    files = [ROOT / folder] if folder.startswith("config/target.") else [
        p for p in (ROOT / "config").glob("target.*.yaml")
        if re.search(rf"^local_path:\s*['\"]?{re.escape(folder)}['\"]?\s*$", p.read_text(encoding="utf-8"), re.M)]
    for f in files:
        with contextlib.suppress(Exception):
            return len([p for p in specs_dir(load_target(f)).glob("*/spec.json")
                        if not (p.parent / "EVIDENCE-ONLY.txt").exists()])
    return 0


ROLE_ORDER = ("reader", "analyst", "reviewer", "stakeholder", "developer", "alt_developer", "tester",
              "mutator", "repair")


def students() -> str:
    """The outside students (a separate step after a run, config/models.students.yaml)."""
    from evobench.shared.config import load_settings

    try:
        return ", ".join(c.model for c in load_settings(ROOT / "config" / "models.students.yaml",
                                                        require_keys=False).fairness_students)
    except Exception:  # noqa: BLE001 - only a label
        return "not set"


def roles(file: str) -> dict:
    """Which model each role uses in one settings file (read-only; keys are never read or shown)."""
    if file == CLAUDE_CODE:
        return {"roles": [{"role": plain.WHO.get(r, r), "model": "Claude Code helper (one fresh helper per role)"}
                          for r in ROLE_ORDER], "search": "word search", "students": students()}
    if file not in {m["file"] for m in choices()["models"]}:
        return {"roles": []}
    from evobench.shared.config import load_settings

    try:
        s = load_settings(ROOT / file, require_keys=False)
    except Exception as err:  # noqa: BLE001 - shown to the person, never a crash
        return {"roles": [], "error": f"{type(err).__name__}: {str(err)[:200]}"}
    rows = []
    for r in ROLE_ORDER:
        c = s.for_agent(r)
        rows.append({"role": plain.WHO.get(r, r), "model": f"{c.model} ({c.provider})"})
    return {"roles": rows, "search": f"{s.embedding.model} ({s.embedding.provider})" if s.embedding else "word search",
            "students": students()}


def choices() -> dict:
    """What the start panel offers: the AI settings files, the known project folders, and whether a run is going."""
    models = []
    for p in sorted((ROOT / "config").glob("models.*.yaml")):
        key = p.name[len("models."):-len(".yaml")]
        if key in ("manual", "students"):   # Claude Code answers / the students' own step: not for building tasks
            continue
        with contextlib.suppress(OSError):
            model, effort = _default_model(p.read_text(encoding="utf-8"))
            models.append({"file": f"config/{p.name}", "key": key, "model": model, "effort": effort,
                           "note": NOTES.get(key, "")})
    models.sort(key=lambda m: (m["key"] != "gpt5", m["key"] != "gpt-6.2-sol", m["key"]))
    projects = []
    for p in sorted((ROOT / "config").glob("target.*.yaml")):
        with contextlib.suppress(OSError):
            m = re.search(r"^local_path:\s*['\"]?(.+?)['\"]?\s*$", p.read_text(encoding="utf-8"), re.M)
            if m and Path(m.group(1)).is_dir() and m.group(1) not in {x["folder"] for x in projects}:
                projects.append({"name": p.name[len("target."):-len(".yaml")], "folder": m.group(1)})
    projects = [{**x, "source": "local"} for x in projects] + [{**x, "source": "github"} for x in from_github()]
    return {"models": models, "projects": projects, "efforts": list(EFFORTS), "busy": busy(), "version": VERSION,
            "claude_code": bool(find_claude())}


def alive(run: Path) -> bool | None:
    """Is the program of this go run still running? None = an older run that did not write its process number."""
    try:
        pid = int((run / "pid").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if sys.platform != "win32":
        proc = Path(f"/proc/{pid}")
        return proc.exists() and proc.stat().st_ctime <= (run / "pid").stat().st_mtime + 5   # not a reused number
    import ctypes

    k = ctypes.WinDLL("kernel32", use_last_error=True)      # only asks; it can never stop the program
    k.OpenProcess.restype = ctypes.c_void_p
    handle = k.OpenProcess(0x1000, False, pid)              # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return False
    code = ctypes.c_ulong()
    k.GetExitCodeProcess(ctypes.c_void_p(handle), ctypes.byref(code))
    times = [ctypes.c_ulonglong() for _ in range(4)]       # created, exited, kernel, user (100 ns since 1601)
    got = k.GetProcessTimes(ctypes.c_void_p(handle), *(ctypes.byref(x) for x in times))
    k.CloseHandle(ctypes.c_void_p(handle))
    if code.value != 259:                                   # STILL_ACTIVE
        return False
    # Windows gives the numbers of ended programs to new ones (5 Dec: a finished run's number later belonged to the
    # browser, and the page refused every new run). The run's own program started BEFORE it wrote its number.
    started = times[0].value / 1e7 - 11644473600 if got else 0
    return not started or started <= (run / "pid").stat().st_mtime + 5


def ended(run: Path) -> bool:
    """The run wrote its last line (its window may still wait for Enter)."""
    try:
        lines = (run / "story.jsonl").read_text(encoding="utf-8", errors="replace").splitlines()[-6:]
    except OSError:
        return True
    return any(re.search(r'"text": "(finished: every task|the run ended|the run stopped|stopped at the money limit|'
                         r'step \d+ stopped|this folder cannot)', x) for x in lines)


def busy() -> str:
    """Why a new run may not start now ("" = free): the run this page started, or any go run still writing."""
    proc = _started.get("proc")
    if proc is not None and proc.poll() is None and time.time() - _started.get("at", 0) < 10:
        return "the run started from this page is just starting"
    for p in (ROOT / "runs").glob("go-*/pid"):
        if alive(p.parent) and not ended(p.parent):
            return f"a run is still going ({p.parent.name})"
    return ""


def start(ask: dict) -> dict:
    """Starts `evobench go` in a new console window. Every value is checked first; nothing comes from the page as
    a command line, only as checked values."""
    folder = str(ask.get("folder", "")).strip().strip('"').strip("'")
    known_files = {x["folder"] for x in from_github()}
    if not folder or not (Path(folder).is_dir() or folder in known_files):
        return {"error": "this folder does not exist on this computer"}
    if ask.get("models") == CLAUDE_CODE:
        return start_claude_code(folder, ask)
    known = {m["file"] for m in choices()["models"]}
    models = str(ask.get("models", ""))
    if models not in known:
        return {"error": "unknown AI settings file"}
    effort = str(ask.get("effort", ""))
    if effort not in EFFORTS:
        return {"error": "effort must be minimal, low, medium or high"}
    try:
        tasks = int(ask.get("tasks", 6))
        limit = float(ask.get("limit", 25))
    except (TypeError, ValueError):
        return {"error": "tasks and money limit must be numbers"}
    earlier = ask.get("earlier") is True
    if not 0 <= tasks <= 12 or (tasks == 0 and not earlier) or not 1 <= limit <= 200:
        return {"error": "tasks: 1 to 12; money limit: $1 to $200"}
    why = busy()
    if why:
        return {"error": f"not started: {why}"}
    cmd = [sys.executable, "-m", "evobench.cli", "--models", models, "go", folder, "--tasks", str(tasks),
           "--limit", f"{limit:g}", "--no-page", "--pause"]
    if ask.get("fresh") is True:
        cmd.append("--fresh")
    if earlier:
        cmd.append("--with-earlier")
    if ask.get("harder") is True:
        cmd.append("--harder")
    if effort:
        cmd += ["--effort", effort]
    flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
    _started.update(proc=subprocess.Popen(cmd, cwd=ROOT, creationflags=flags), at=time.time())
    return {"ok": True, "command": "evobench " + " ".join(cmd[3:-1])}



def start_claude_code(folder: str, ask: dict) -> dict:
    """Claude Code mode: opens Claude Code in a new window with `/evobench <folder> <tasks>` already sent. Claude Code
    then runs the factory and its helper agents; the person sees every step there and approves what it asks. No API
    key and no money limit: it uses the person's Claude Code usage. The folder is checked; it is one argument."""
    exe = find_claude()
    if not exe:
        return {"error": "Claude Code (the `claude` command) is not installed on this computer"}
    try:
        tasks = int(ask.get("tasks", 2))
    except (TypeError, ValueError):
        return {"error": "tasks must be a number"}
    if not 0 <= tasks <= 12 or (tasks == 0 and ask.get("earlier") is not True):
        return {"error": "tasks: 1 to 12"}
    why = busy()
    if why:
        return {"error": f"not started: {why}"}
    prompt = (f'/evobench "{folder}" {tasks} (started from the live page)'
              + (" (start from first)" if ask.get("fresh") is True else "")
              + (" (also the tasks of earlier runs)" if ask.get("earlier") is True else "")
              + (" (harder tasks)" if ask.get("harder") is True else ""))
    flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
    _started.update(proc=subprocess.Popen([exe, prompt], cwd=ROOT, creationflags=flags), at=time.time())
    return {"ok": True, "command": f"claude {prompt}"}

def stories() -> list[dict]:
    """Every story file, newest first. Only these files can ever be read."""
    files = list((ROOT / "runs").glob("*/story.jsonl"))      # runs/archive/ (old test runs) is not listed
    found = []
    for p in files:
        if p.is_file():
            st = p.stat()
            found.append({"id": p.relative_to(ROOT).as_posix(), "size": st.st_size, "mtime": st.st_mtime,
                          "when": time.strftime("%d %b %H:%M:%S", time.localtime(st.st_mtime))})
    return sorted(found, key=lambda s: -s["mtime"])


def events(story_id: str, start: int) -> dict:
    if story_id not in {s["id"] for s in stories()}:
        return {"error": "unknown story", "events": [], "next": 0}
    path = ROOT / story_id
    size = path.stat().st_size
    if start > size:                    # the file was replaced: start again
        start = 0
    with open(path, "rb") as fh:
        fh.seek(start)
        chunk = fh.read(MAX_BYTES)
    whole = chunk[:chunk.rfind(b"\n") + 1]      # a half-written last line waits for the next poll
    out = []
    for raw in whole.decode("utf-8", errors="replace").splitlines():
        with contextlib.suppress(ValueError):
            e = json.loads(raw)
            e["say"] = plain.ai(e["text"]) if e["kind"] == "ai" else plain.say(e)
            for k in ("note", "more"):
                if e.get(k) and e["kind"] in ("decide", "think", "tool") and not (k == "more" and e["kind"] == "tool"):
                    e["say_" + k] = plain.words(e[k])
            out.append(e)
    return {"events": out, "next": start + len(whole), "size": size, "now": time.time()}


def spent(run_id: str) -> float:
    """Dollars counted for a run by the money limit (an AI without a known price counts at gpt-5's price)."""
    db_file = ROOT / ".cache" / "llm.sqlite"
    if not db_file.is_file():
        return 0.0
    try:
        with contextlib.closing(sqlite3.connect(f"{db_file.as_uri()}?mode=ro", uri=True, timeout=5)) as db:
            row = db.execute("SELECT used FROM budget WHERE id = ?", (run_id + ":usd",)).fetchone()
    except sqlite3.Error:
        return 0.0
    return row[0] / 1_000_000 if row else 0.0


def info(story_id: str) -> dict:
    """go.json next to the story (project, money limit, plan), when the run was started by `evobench go`."""
    if story_id not in {s["id"] for s in stories()}:
        return {}
    path = (ROOT / story_id).with_name("go.json")
    got: dict = {}
    with contextlib.suppress(OSError, ValueError):
        got = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    lives = alive(path.parent)
    if lives is None and time.time() - (ROOT / story_id).stat().st_mtime > 900:     # an older run, long silent
        lives = False
    return {**got, "alive": lives, "spent": spent(path.parent.name)}


STATIC = ROOT / "scripts" / "static"
_SCRIPT_LINK = re.compile(r"""(["'])(/static/[\w./-]+\.js)\1""")


def stamp() -> str:
    """A short fingerprint of the page files: it changes whenever any of them changes."""
    parts = [f"{f.name}:{f.stat().st_mtime_ns}:{f.stat().st_size}" for f in sorted(STATIC.glob("*.*")) if f.is_file()]
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()[:10]


def versioned(text: str) -> str:
    """Add ?v=<fingerprint> to every script link, so no browser can keep using an old copy of a changed file."""
    v = stamp()
    return _SCRIPT_LINK.sub(lambda m: f"{m.group(1)}{m.group(2)}?v={v}{m.group(1)}", text)


TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".png": "image/png", ".jpg": "image/jpeg", ".webp": "image/webp", ".svg": "image/svg+xml", ".md": "text/plain; charset=utf-8"}
PARTS = {"proof": None, "instruction": "instruction.md", "tests": "tests/test_task_feature.py",
         "patch": "solution/solution.patch", "toml": "task.toml"}


def _read_json(path: Path):
    with contextlib.suppress(OSError, ValueError):
        return json.loads(path.read_text(encoding="utf-8"))
    return None


def package_dir(folder: str = "tasks") -> Path | None:
    """A folder of finished packages: tasks/ (the submitted ones) or tasks-<project>/ (what runs made). Nothing else."""
    if folder != "tasks" and not re.fullmatch(r"tasks-[A-Za-z0-9_.-]+", folder or ""):
        return None
    path = ROOT / folder
    return path if path.is_dir() else None


def tasks(folder: str = "tasks") -> list[dict]:
    """The finished task packages of one folder. The submitted ones (tasks/) come with their measured results
    (evidence/); a run's own packages (tasks-<project>/) are listed as made, with no Harbor run yet."""
    base = package_dir(folder)
    if base is None:
        return []
    proofs = folder == "tasks"
    harbor = {t["task"]: t for t in (_read_json(ROOT / "evidence" / "harbor" / "results.json") or {}).get("tasks", [])}         if proofs else {}
    out = []
    for t in sorted(base.glob("*/task.toml")):
        folder, text = t.parent, t.read_text(encoding="utf-8")
        field = {k: (re.search(rf'^{k} = "(.*)"', text, re.M) or [None, ""])[1] for k in ("description", "family", "difficulty")}
        mut = (_read_json(ROOT / "evidence" / "work" / folder.name / "mutation.json") or {}) if proofs else {}
        fair = (_read_json(ROOT / "evidence" / "fairness" / folder.name / "report.json") or {}) if proofs else {}
        h = harbor.get(folder.name) or {}
        out.append({"name": folder.name, "title": field["description"], "kind": field["family"],
                    "difficulty": field["difficulty"], "nop": (h.get("nop") or {}).get("reward"),
                    "oracle": (h.get("oracle") or {}).get("reward"), "new_tests": (h.get("oracle") or {}).get("new_tests"),
                    "old_tests": (h.get("oracle") or {}).get("old_tests"), "lint": h.get("lint_clean"),
                    "mistakes": mut.get("requirement_mutants_killed"), "cheats": mut.get("cheats_failed"),
                    "students": fair.get("solve_rate")})
    return out


RUN_PROOF = """# {name}

Packed by a run of the factory into `{folder}/{name}/`, sealed (`MANIFEST.sha256`).

The plain-code checks of the run (both answers, secret tests, existing tests, planted mistakes) are in the run's
story. Harbor has not been run on this package yet:

```
python scripts/harbor_all.py        # Harbor lint, nop (must be 0.0) and oracle (must be 1.0)
```

The proof sheets of the 11 submitted tasks are under "Submitted tasks"."""


def task_part(name: str, part: str, folder: str = "tasks") -> str:
    """One file of a finished task, or its proof sheet. Only known folders, names and parts."""
    if name not in {t["name"] for t in tasks(folder)} or part not in PARTS:
        return ""
    if part == "proof" and folder != "tasks":
        return RUN_PROOF.format(name=name, folder=folder)
    path = ROOT / "evidence" / "tasks" / f"{name}.md" if part == "proof" else ROOT / folder / name / PARTS[part]
    with contextlib.suppress(OSError):
        return path.read_text(encoding="utf-8")
    return ""



class Handler(BaseHTTPRequestHandler):
    def _send(self, body: bytes, kind: str) -> None:
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802 (name set by http.server)
        url = urlparse(self.path)
        q = parse_qs(url.query)
        if url.path in ("/", "/index.html"):
            page = versioned((STATIC / "arena.html").read_text(encoding="utf-8")).replace("__TOKEN__", TOKEN)
            self._send(page.encode("utf-8"), TYPES[".html"])
        elif url.path.startswith("/static/"):
            path = (STATIC / url.path[len("/static/"):]).resolve()
            if path.is_relative_to(STATIC.resolve()) and path.is_file() and path.suffix in TYPES:
                body = path.read_bytes()
                if path.suffix == ".js" and path.parent == STATIC.resolve():      # our own scripts: version their imports
                    body = versioned(body.decode("utf-8")).encode("utf-8")
                self._send(body, TYPES[path.suffix])
            else:
                self.send_error(404)
        elif url.path == "/api/tasks":
            self._send(json.dumps(tasks(q.get("folder", ["tasks"])[0])).encode("utf-8"), "application/json")
        elif url.path == "/api/task":
            text = task_part(q.get("name", [""])[0], q.get("part", [""])[0], q.get("folder", ["tasks"])[0])
            self._send(json.dumps({"text": text}, ensure_ascii=False).encode("utf-8"), "application/json")
        elif url.path == "/api/roles":
            self._send(json.dumps(roles(q.get("file", [""])[0])).encode("utf-8"), "application/json")
        elif url.path == "/api/earlier":
            self._send(json.dumps({"count": earlier_tasks(q.get("folder", [""])[0])}).encode("utf-8"),
                       "application/json")
        elif url.path == "/api/names":
            self._send(json.dumps({"who": plain.WHO, "stage": plain.STAGE}).encode("utf-8"), "application/json")
        elif url.path == "/classic":                # the older page is gone: one page now; old links still work
            self.send_response(302)
            self.send_header("Location", "/")
            self.send_header("Content-Length", "0")
            self.end_headers()
        elif url.path == "/api/choices":
            self._send(json.dumps(choices()).encode("utf-8"), "application/json")
        elif url.path == "/api/version":
            self._send(json.dumps({"version": VERSION}).encode("utf-8"), "application/json")
        elif url.path == "/api/stories":
            self._send(json.dumps(stories()).encode("utf-8"), "application/json")
        elif url.path == "/api/info":
            self._send(json.dumps(info(q.get("story", [""])[0])).encode("utf-8"), "application/json")
        elif url.path == "/api/events":
            try:
                start = max(0, int(q.get("from", ["0"])[0]))
            except ValueError:
                start = 0
            answer = events(q.get("story", [""])[0], start)
            self._send(json.dumps(answer, ensure_ascii=False).encode("utf-8"), "application/json")
        else:
            self.send_error(404)

    def do_POST(self) -> None:  # noqa: N802 (name set by http.server)
        """Only /api/start, only from this page: right host name, right secret token, JSON body."""
        host_ok = self.headers.get("Host", "") in (f"127.0.0.1:{PORT}", f"localhost:{PORT}")
        token_ok = secrets.compare_digest(self.headers.get("X-EvoBench-Token", ""), TOKEN)
        if urlparse(self.path).path != "/api/start" or not host_ok or not token_ok:
            self.send_error(403)
            return
        try:
            size = min(int(self.headers.get("Content-Length", "0")), 20_000)
            ask = json.loads(self.rfile.read(size) or b"{}")
        except ValueError:
            ask = None
        answer = start(ask) if isinstance(ask, dict) else {"error": "bad request"}
        self._send(json.dumps(answer).encode("utf-8"), "application/json")

    def log_message(self, *args) -> None:       # keep the screen quiet
        pass


def main() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"EvoBench live: open http://127.0.0.1:{PORT}  (Ctrl+C stops it)")
    with contextlib.suppress(KeyboardInterrupt):
        server.serve_forever()


if __name__ == "__main__":
    main()
