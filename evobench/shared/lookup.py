"""The look-up loop: an agent asks the project questions before it answers, the way Claude Code works.

Before its final answer, an agent gets a few rounds. In each round it writes what it knows and what it still needs
(a status `note`, in the story), and asks up to MAX_QUESTIONS questions. Plain code answers every question from the
REAL project (its own clean copy, never anything the agent may not see) and the answers go into the next round. When
the agent says it is done, or the rounds run out, the questions and answers are added to its task, and the normal
checked answer (ask_checked) follows. So the AI chooses what to look at; plain code still decides pass or fail.

    find TEXT          every line that contains TEXT (file:line: text)
    show FILE[:A-B]    those lines of a file, numbered
    outline FILE       every class and function of a file with its line
    who_uses NAME      what uses it, what it uses, the tests that run it (project atlas; else a text search)
    run_code CODE      runs a short Python program against the UNCHANGED project, shows output and errors
    run_test TEST      runs one of the project's own tests (file or file::name), shows pass or fail and why

EVOBENCH_LOOKUP_ROUNDS (default: by project size, small 2 / medium 3 / big 5; 0 = off: the agent's prompt is then
word for word the old one, so old saved answers still replay). The look-up never stops a build: if it fails, the
agent answers with what it has.
"""

from __future__ import annotations

import ast
import os
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

from pydantic import BaseModel, Field

from evobench.shared import story
from evobench.shared.agent_runner import AgentRejectedError, ask_checked
from evobench.shared.target import code_dir
from evobench.shared.textio import read_text, write_text
from evobench.shared.sandbox import clean_env, is_local, run_python

_ENV_ROUNDS = os.environ.get("EVOBENCH_LOOKUP_ROUNDS", "").strip()
ROUNDS: int | None = max(0, int(_ENV_ROUNDS)) if _ENV_ROUNDS else None   # None: by project size (shared/size.py)


def _rounds_for(target) -> int:
    """Small project: 2 rounds; medium: 3; big: 5 (shared/size.py). Unknown size: 3."""
    if target is None:
        return 3
    from evobench.shared import size

    found = size.for_target(target)
    return found.lookup_rounds if found else 3
MAX_QUESTIONS = 5          # per round
ANSWER_CHARS = 4000        # one answer
NOTES_CHARS = 40_000       # all answers together
FIND_LINES = 40
SHOW_LINES = 150
TEXT_FILES = {".py", ".md", ".rst", ".txt", ".toml", ".cfg", ".ini", ".yaml", ".yml", ".json"}
SKIP_DIRS = {".git", "__pycache__", ".venv", "venv", ".tox", ".mypy_cache", ".pytest_cache", "node_modules"}

TOOLS = {
    "find": "find TEXT: every line of the project that contains TEXT (plain text, not a pattern), as file:line: text",
    "show": "show FILE:START-END: those lines of a project file, numbered (at most 150); show FILE: the first 150",
    "outline": "outline FILE: every class and function of a Python file with its line number",
    "who_uses": "who_uses NAME: what uses this function or class, what it uses, and the tests that run it",
    "run_code": "run_code CODE: runs a short Python program against the UNCHANGED project and shows what it prints and "
                "any error (20 seconds at most; input() reads nothing unless the program sets sys.stdin, e.g. "
                "io.StringIO('2\\n+\\n3\\n'))",
    "run_test": "run_test TEST: runs one of the project's own existing tests (path or path::name) and shows the result",
}

SYSTEM = "You study a code project before you answer. You ask exact questions and use only the true answers."


class Question(BaseModel):
    tool: str = Field(description="one of: " + ", ".join(TOOLS))
    arg: str = Field(description="what to look for: the text, file, name, program or test")
    why: str = Field(default="", description="one short sentence: what this answer will tell you")


class Turn(BaseModel):
    note: str = Field(description="a status note for the person watching: 1-3 short sentences in very easy English "
                                  "(no technical words, no code): what has been found so far and what is still open")
    questions: list[Question] = Field(default_factory=list)
    done: bool = Field(default=False, description="true when you know enough to give your final answer")


INTRO = """

---
# Before you answer: look things up (round {n} of {rounds})

Do NOT give your final answer yet: it comes in a LATER message. Reply now ONLY with the JSON object of this step
({{"note": ..., "questions": [...], "done": ...}}), never with the answer format described above. First find
out what you need to know about the project, the way a careful engineer does: look, learn, then look again. Plain
code answers each question from the real project (unchanged), so the answers are facts, not guesses. Check what you
are not sure of: real names, real messages, how the program reads its input, what a function returns today. Before
you rely on a way to call the project, feed it input or catch its output (in tests or probes), try that way once
with run_code and look at what really happens. Ask at most {most} questions in this round. If a run failed or
surprised you, find out why before you say you are done. Ask nothing you were already shown above. When you know
enough, reply with "done": true and no questions. A person who is not a programmer watches: write "note" and
every "why" in 1 to 3 short, very easy sentences, with no technical words and no code.

Questions you can ask (tool + arg):
{tools}
{notes}"""


def _inside(root: Path, rel: str) -> Path | None:
    rel = rel.strip().strip("`'\"").replace("\\", "/")
    path = (root / rel).resolve()
    try:
        path.relative_to(root.resolve())
    except ValueError:
        return None
    return None if SKIP_DIRS & set(Path(rel).parts) else path


def _files(root: Path):
    for path in sorted(root.rglob("*")):
        if path.is_file() and path.suffix in TEXT_FILES and not SKIP_DIRS & set(path.relative_to(root).parts) \
                and path.stat().st_size < 1_000_000:
            yield path


def _clip(text: str, limit: int = ANSWER_CHARS) -> str:
    text = text.rstrip()
    return text if len(text) <= limit else text[:limit] + f"\n... ({len(text) - limit} more characters not shown)"


def find(root: Path, text: str) -> str:
    text = text.strip().strip("`'\"")
    if not text:
        return "Give the text to find."
    hits = []
    for low in (False, True):                    # exact first; no hit: the same text in any letter case
        for path in _files(root):
            for n, line in enumerate(read_text(path).splitlines(), start=1):
                if (text.lower() in line.lower()) if low else (text in line):
                    hits.append(f"{path.relative_to(root).as_posix()}:{n}: {line.strip()[:200]}")
        if hits:
            break
    if not hits:
        return f"No line contains {text!r}."
    more = f"\n... and {len(hits) - FIND_LINES} more lines" if len(hits) > FIND_LINES else ""
    return "\n".join(hits[:FIND_LINES]) + more


def show(root: Path, arg: str) -> str:
    rel, _, span = arg.strip().partition(":")
    path = _inside(root, rel)
    if path is None or not path.is_file():
        return f"No file {rel!r} in the project. Use `find` or a path like the ones `find` shows."
    lines = read_text(path).splitlines()
    try:
        start, _, end = span.partition("-")
        a = max(1, int(start)) if start.strip() else 1
        b = int(end) if end.strip() else a + SHOW_LINES - 1
    except ValueError:
        a, b = 1, SHOW_LINES
    b = min(b, a + SHOW_LINES - 1, len(lines))
    body = "\n".join(f"{n:5d}  {lines[n - 1]}" for n in range(a, b + 1))
    return f"{path.relative_to(root.resolve()).as_posix()} lines {a}-{b} of {len(lines)}\n{body}"


def outline(root: Path, rel: str) -> str:
    path = _inside(root, rel)
    if path is None or not path.is_file() or path.suffix != ".py":
        return f"No Python file {rel!r} in the project."
    try:
        tree = ast.parse(read_text(path))
    except SyntaxError as err:
        return f"The file does not parse: {err}"
    out = []

    def walk(nodes, depth: int) -> None:
        for node in nodes:
            if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                kind = "class" if isinstance(node, ast.ClassDef) else "def"
                out.append(f"{'    ' * depth}{node.lineno:5d}  {kind} {node.name}")
                if isinstance(node, ast.ClassDef):
                    walk(node.body, depth + 1)
            elif isinstance(node, (ast.Assign, ast.AnnAssign)) and depth == 0:
                names = [t.id for t in (node.targets if isinstance(node, ast.Assign) else [node.target])
                         if isinstance(t, ast.Name)]
                out.extend(f"{node.lineno:5d}  {n} = ..." for n in names if n.isupper())
    walk(tree.body, 0)
    return "\n".join(out) or "No classes or functions."


def who_uses(root: Path, name: str, target=None) -> str:
    name = name.strip().strip("`'\"()")
    if target is not None:
        from evobench.m1_reverse_engineering import atlas

        at = atlas.try_load(target)
        if at is not None:
            try:
                ids = at.named(name)
                if ids:
                    return at.cards(ids, ANSWER_CHARS)
            finally:
                at.close()
    short = name.rsplit(".", 1)[-1].rsplit(":", 1)[-1]
    return "(no atlas entry; text search instead)\n" + find(root, short)


def _env(root: Path) -> dict:
    root = root.resolve()            # the program runs in another folder: a short (relative) path would point nowhere
    top = root / code_dir(root)
    return {**clean_env(), "PYTHONPATH": str(top) + os.pathsep + str(root), "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONIOENCODING": "utf-8"}


def _ran(res: subprocess.CompletedProcess) -> str:
    out = [f"exit code {res.returncode}"]
    if res.stdout.strip():
        out.append("printed:\n" + _clip(res.stdout, 2500))
    if res.stderr.strip():
        out.append("errors:\n" + res.stderr.strip()[-1500:])
    if "EOFError" in res.stderr:
        out.append("note: the program asked for input and got none. To give it input, set "
                   "sys.stdin = io.StringIO('first line\\nsecond line\\n') before you call it; input() then also "
                   "prints its question.")
    return "\n".join(out)


def _in_container(target) -> bool:
    """AI-written code runs in the offline container; only a local-mode project (no Docker) runs on this computer."""
    return target is not None and not is_local(target)


def run_code(root: Path, code: str, target=None) -> str:
    code = code.strip()
    if code.startswith("```"):
        code = code.strip("`").removeprefix("python").strip()
    if _in_container(target):
        res = run_python(target, "/work/lookup_run.py", {"lookup_run.py": code + "\n"})
        if res.returncode == 124:
            return "It did not finish in 20 seconds (stopped). Does it wait for input?"
        return _ran(res)
    with tempfile.TemporaryDirectory(prefix="evobench-lookup-") as tmp:
        script = Path(tmp) / "lookup_run.py"
        write_text(script, code + "\n")
        try:
            res = subprocess.run([sys.executable, str(script)], cwd=tmp, env=_env(root), capture_output=True,
                                 text=True, encoding="utf-8", errors="replace", timeout=20, stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            return "It did not finish in 20 seconds (stopped). Does it wait for input?"
    return _ran(res)


def run_test(root: Path, test: str, target=None) -> str:
    test = test.strip().strip("`'\"")
    path = _inside(root, test.split("::")[0])
    if test.startswith("-") or " " in test or path is None or not path.is_file():
        return f"No test {test!r}. Give a test file of the project, or file::test_name."
    if _in_container(target):
        rel = path.resolve().relative_to(root.resolve()).as_posix()
        res = run_python(target, f"-m pytest -q -p no:cacheprovider --no-header {shlex.quote(test)}",
                         {"the_test.py": read_text(path)}, timeout=180,
                         setup=(f"cp /work/the_test.py {shlex.quote(rel)}",))
        return f"exit code {res.returncode}\n" + _clip("\n".join(res.stdout.strip().splitlines()[-60:]), 3000)
    try:
        res = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--no-header", test],
                             cwd=root, env=_env(root), capture_output=True, text=True, encoding="utf-8",
                             errors="replace", timeout=180, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return "The test did not finish in 3 minutes (stopped)."
    lines = res.stdout.strip().splitlines()
    return f"exit code {res.returncode}\n" + _clip("\n".join(lines[-60:]), 3000)


def answer(root: Path, q: Question, target=None) -> str:
    """Plain code answers one question. It never raises: a wrong question gets a helpful answer instead."""
    try:
        if q.tool == "find":
            return find(root, q.arg)
        if q.tool == "show":
            return show(root, q.arg)
        if q.tool == "outline":
            return outline(root, q.arg)
        if q.tool == "who_uses":
            return who_uses(root, q.arg, target)
        if q.tool == "run_code":
            return run_code(root, q.arg, target)
        if q.tool == "run_test":
            return run_test(root, q.arg, target)
    except Exception as err:  # noqa: BLE001 - an answer, never a crash
        return f"This question could not be answered ({type(err).__name__}: {err})."
    return f"Unknown tool {q.tool!r}. Use one of: {', '.join(TOOLS)}."


def _check(turn: Turn) -> list[str]:
    problems = [f"unknown tool {q.tool!r}; use one of: {', '.join(TOOLS)}"
                for q in turn.questions if q.tool not in TOOLS]
    problems += [f"question {n} has no arg" for n, q in enumerate(turn.questions, 1) if not q.arg.strip()]
    if len(turn.questions) > MAX_QUESTIONS:
        problems.append(f"{len(turn.questions)} questions; at most {MAX_QUESTIONS} in one round")
    if not turn.done and not turn.questions:
        problems.append('ask at least one question, or reply with "done": true')
    return problems


def _label(q: Question) -> str:
    arg = " ".join(q.arg.split())
    return f"{q.tool} {arg[:90]}{'...' if len(arg) > 90 else ''}"


def notes_text(log: list[tuple[Question, str]]) -> str:
    if not log:
        return ""
    out, used = ["", "## What you looked up in the project (questions, and the true answers from plain code)", ""], 0
    for q, a in log:
        block = f"### {q.tool} `{q.arg.strip()}`\n```text\n{a}\n```\n"
        if used + len(block) > NOTES_CHARS:
            out.append("(more answers were cut here: the notes are too long)")
            break
        out.append(block)
        used += len(block)
    return "\n".join(out)


def research(client, *, agent: str, prompt: str, root: Path, target=None, task: str = "",
             rounds: int | None = None, save: Path | None = None) -> str:
    """Runs the look-up rounds. Gives the notes to ADD to the agent's prompt ("" when it asked nothing, or is off).
    `save`: a file to keep the questions, answers and status notes (evidence; the story shows them live)."""
    rounds = rounds if rounds is not None else ROUNDS if ROUNDS is not None else _rounds_for(target)
    if rounds <= 0:
        story.tell("skip", "no look-up questions (switched off)", task=task, agent=agent)
        return ""
    log: list[tuple[Question, str]] = []
    record = []
    story.tell("doing", f"looks at the project first: up to {rounds} rounds of questions, answered by plain code from "
                        "the real project", task=task, agent=agent)
    tools = "\n".join(f"- {t}" for t in TOOLS.values())
    for n in range(1, rounds + 1):
        notes = notes_text(log)
        ask = prompt + INTRO.format(n=n, rounds=rounds, most=MAX_QUESTIONS, tools=tools,
                                    notes=notes or "\n(Nothing looked up yet.)")
        try:
            turn = ask_checked(client, agent=agent, system=SYSTEM, prompt=ask, schema=Turn, check=_check,
                               shared=(len(prompt),)).value     # every round starts with the same brief
        except AgentRejectedError:
            story.tell("problem", "the look-up questions were not usable; it answers with what it has", task=task,
                       agent=agent)
            break
        record.append({"round": n, "note": turn.note, "questions": [q.model_dump() for q in turn.questions]})
        story.tell("think", turn.note, task=task, agent=agent, note=f"round {n} of {rounds}")
        if turn.done or not turn.questions:
            story.tell("decide", f"knows enough after {n - 1} round(s) of questions; now writes its answer",
                       task=task, agent=agent)
            break
        asked = {(q.tool, q.arg.strip()) for q, _ in log}
        for q in turn.questions:
            if (q.tool, q.arg.strip()) in asked:
                story.tell("skip", f"{_label(q)}: asked before, the answer is already known", task=task, agent=agent)
                continue
            got = answer(root, q, target)
            log.append((q, got))
            record[-1].setdefault("answers", []).append(got)
            story.tell("tool", _label(q), task=task, agent=agent, note=q.why, more=got)
    else:
        story.tell("decide", f"used all {rounds} rounds of questions; now writes its answer", task=task, agent=agent)
    if save is not None:
        import json

        save.parent.mkdir(parents=True, exist_ok=True)
        write_text(save, json.dumps(record, indent=1, ensure_ascii=False))
    return notes_text(log)
