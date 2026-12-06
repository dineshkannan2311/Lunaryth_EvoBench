"""Stage 3 roles: what each builder is told, what it must hand in, and the plain-code checks of its work.

developer      answer key, route A (extend the existing code in place)
alt_developer  competing answer key, route B (new helper written from scratch), blind to the developer
tester         hidden tests (each names its requirements), probe inputs, and a list of unclear points;
               blind to both answer keys
"""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path

from pydantic import BaseModel, Field

from evobench.shared.agent_runner import AgentRecord, load_prompt
from evobench.m3_forward_engineering.workspace import changed_files
from evobench.shared.target import Target, code_dir

# Routes are strict on purpose: the pilot (2 Dec) showed that with gentle wording two builders from the same
# AI family write nearly the same code (diversity 0.2). Each route forbids the other route's structure.
ROUTES = {
    "developer": (
        "Route A (in place): add NO new functions, methods or classes beyond the public names the task itself "
        "requires. Make the change directly inside the existing functions and methods where the behaviour belongs "
        "(new parameters and attributes are fine). Reuse the project's existing helpers and patterns."),
    "alt_developer": (
        "Route B (standalone): put ALL new logic in ONE new private module-level function (outside any class, "
        "not a method), written from scratch from the task text, and call it from as few places in the existing "
        "code as the task allows (one where possible). Add no new methods beyond the public names the task "
        "requires. Do not copy the structure of the nearby code. Keep the rest of the existing code as it is."),
}
STRICT_NOTE = (
    "\n\nStrict: an earlier independent attempt on this task was rejected because it was too similar to another "
    "answer key. Avoid the most obvious names and structure; choose your own naming and your own order of steps, "
    "while still following the task text exactly.")

MIN_PROBES, MAX_PROBES = 8, 40
_TAGS = re.compile(r"^\s*(R\d+(?:\s*,\s*R\d+)*)\s*:")


# ---------------------------------------------------------------- answers (the same in every mode)

class Ambiguity(BaseModel):
    requirements: list[int] = Field(default_factory=list)
    question: str


class DeveloperResult(BaseModel):
    role: str
    mode: str                         # "workspace" (a coding agent edited files) or "api" (one structured call)
    approach: str                     # the builder's own short note on how it solved it
    patch: str                        # git diff against the pinned commit
    files: list[str]
    record: AgentRecord


class TesterResult(BaseModel):
    mode: str
    test_file: str                    # full text of the hidden feature test file
    probes: str                       # full text of probes.py
    ambiguities: list[Ambiguity] = Field(default_factory=list)
    coverage: dict[str, list[str]] = Field(default_factory=dict)   # "R3" -> test names
    probe_tags: dict[str, list[int]] = Field(default_factory=dict)  # probe name -> requirement numbers
    record: AgentRecord


# ---------------------------------------------------------------- the task text

def requirements_of(instruction: str) -> list[str]:
    """The numbered requirements under '## What to build' (1-based order)."""
    body = instruction.split("## What to build", 1)[-1].split("\n## ", 1)[0]
    reqs, current = [], None
    for line in body.splitlines():
        m = re.match(r"^(\d+)\.\s+(.*)", line)
        if m:
            current = [m.group(2)]
            reqs.append(current)
        elif current is not None and line.strip():
            current.append(line.strip())
    return [" ".join(r) for r in reqs]


# ---------------------------------------------------------------- briefs

PROBE_HINT = {   # "library": the text click's saved answers were made with, word for word
    "library": "- Probes may use `{package}.testing.CliRunner` and return `(result.exit_code, result.output)`.",
    "program": "- {package} is a PROGRAM: a person types answers to `input()` questions and reads what it prints. "
               "Tests and probes check exactly that. Feed the typed lines through `sys.stdin` (never replace `input`: "
               "a fake `input` does not show the questions, and the real program does), and set `sys.argv` to the "
               "program name plus the command-line words of the case (pytest's own words must not reach the "
               "program). Tests: `monkeypatch.setattr(sys, \"stdin\", io.StringIO(\"5\\n+\\n3\\n\"))`, "
               "`monkeypatch.setattr(sys, \"argv\", [\"{package}.py\"])`, call the entry function, then compare "
               "`capsys.readouterr().out` (it includes the questions). Probes: the same with "
               "`unittest.mock.patch.object(sys, \"stdin\", io.StringIO(...))`, `unittest.mock.patch.object(sys, "
               "\"argv\", [...])` and `contextlib.redirect_stdout(io.StringIO())`; return the printed text.",
}


def project_kind(target: Target) -> str:
    from evobench.m1_reverse_engineering.final_list import project_kind as kind

    return kind(target)


def _source_dir(target: Target) -> str:
    """"src" (click), or "." when the code is at the top of the project folder (calculator)."""
    if target.local_path:
        return code_dir(target.local_path) or "."
    try:
        from evobench.m1_reverse_engineering.source import checkout

        return code_dir(checkout(target)) or "."
    except Exception:  # noqa: BLE001 - no copy yet: the usual layout
        return "src"


def brief(role: str, target: Target, instruction: str, how: str, *, strict: bool = False) -> str:
    fields = dict(project=target.name, repository=target.repository, commit=target.base_commit,
                  instruction=instruction.strip(), how=how.strip(), package=target.import_name,
                  source_dir=_source_dir(target), test_file=target.feature_test_file,
                  n=len(requirements_of(instruction)),
                  probe_hint=PROBE_HINT[project_kind(target)].format(package=target.import_name))
    if role == "tester":
        return load_prompt("tester").format(**fields)
    return load_prompt("developer").format(route=ROUTES[role] + (STRICT_NOTE if strict else ""), **fields)


# ---------------------------------------------------------------- checks (plain code decides)

def check_patch(patch: str, repo: Path, target: Target) -> list[str]:
    """An answer key may only change source files, which must still be valid Python."""
    problems = []
    files = changed_files(patch)
    top = code_dir(repo)                                  # "src", or "" when the code is at the top (calculator)
    where = f"{top}/" if top else "the project folder"
    if not files:
        return [f"the change is empty: no file under {where} was modified"]
    for f in files:
        if not (f.startswith(f"{top}/") if top else f.endswith(".py") and not f.startswith(".")):
            problems.append(f"only source files under {where} may change; you changed {f}")
        elif f.startswith(f"{target.test_dir}/") or "/tests/" in f or Path(f).name.startswith("test_"):
            problems.append(f"an answer key must not touch tests: {f}")
    for line in patch.splitlines():
        if line.startswith("+") and line.endswith("\r"):
            problems.append("added lines end with Windows line endings (CRLF); use LF only")
            break
    for f in files:
        path = repo / f
        if f.startswith(f"{top}/" if top else "") and f.endswith(".py") and path.exists():
            try:
                ast.parse(path.read_bytes())
            except SyntaxError as err:
                problems.append(f"{f} is not valid Python (line {err.lineno}: {err.msg})")
    return problems


def _tags(doc: str | None) -> list[int] | None:
    m = _TAGS.match(doc or "")
    return [int(t.strip()[1:]) for t in m.group(1).split(",")] if m else None


def _test_functions(tree: ast.Module):
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test"):
            yield node.name, node
        elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
            for sub in node.body:
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)) and sub.name.startswith("test"):
                    yield f"{node.name}::{sub.name}", sub


def _private_imports(tree: ast.Module, package: str) -> list[str]:
    bad = []
    for node in ast.walk(tree):
        names = []
        if isinstance(node, ast.ImportFrom) and node.module:
            names = [node.module] + [f"{node.module}.{a.name}" for a in node.names]
        elif isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        for n in names:
            parts = n.split(".")
            if parts[0] == package and any(p.startswith("_") for p in parts[1:]):
                bad.append(n)
    return bad


def _dotted(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return f"{_dotted(node.value)}.{node.attr}"
    return ""


def _patched_project_names(tree: ast.Module, package: str) -> list[str]:
    """Project functions a test swaps out (monkeypatch.setattr / mock.patch). Lesson (3 Dec): tests that replaced
    click.prompt only worked if the answer key called click.prompt; two correct keys read input another way and
    failed. Such a test checks HOW the code is written, not WHAT it does."""
    bad = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = _dotted(node.func)
        args = node.args
        if func.endswith("setattr") and args:
            first = args[0]
            if isinstance(first, ast.Constant) and isinstance(first.value, str):
                name = first.value                                   # monkeypatch.setattr("click.prompt", f)
            else:
                name = _dotted(first) + (f".{args[1].value}" if len(args) > 1 and isinstance(args[1], ast.Constant)
                                         else "")
            if name.split(".")[0] == package:
                bad.append(name)
        elif func.split(".")[-1] in ("patch", "object") and "mock" in func and args:
            first = args[0]
            name = first.value if isinstance(first, ast.Constant) and isinstance(first.value, str) else _dotted(first)
            if str(name).split(".")[0] == package:
                bad.append(str(name))
    return sorted(set(bad))


# A requirement that only says "existing behaviour stays the same": the project's own tests (pass_to_pass)
# check it, a feature test cannot (such a test passes on the unchanged project, and M4 rejects it).
_UNCHANGED = re.compile(r"(exactly as before|(behaviou?r|behave)s? (is |are )?unchanged|existing (behaviou?r|"
                        r"tests?|types?|functions?|commands?)[^.]*(unchanged|as before|keep passing))", re.I)


def unchanged_requirements(instruction: str) -> set[int]:
    """Numbers of requirements that ONLY say existing behaviour is unchanged (short, nothing else to test)."""
    return {i for i, r in enumerate(requirements_of(instruction), start=1)
            if _UNCHANGED.search(r) and len(r) < 160}


def check_tests(test_src: str, probes_src: str, ambiguities: list[Ambiguity], n_reqs: int,
                target: Target, exempt: set[int] | frozenset[int] = frozenset()
                ) -> tuple[list[str], dict[str, list[str]], dict[str, list[int]]]:
    """Traceability, blindness and determinism rules for the Tester's work.

    Returns (problems, coverage "R<n>" -> tests, probe name -> requirement numbers).
    """
    problems: list[str] = []
    coverage: dict[str, list[str]] = {f"R{i}": [] for i in range(1, n_reqs + 1)}
    probe_tags: dict[str, list[int]] = {}
    package = target.import_name

    try:
        tree = ast.parse(test_src)
    except SyntaxError as err:
        return [f"{target.feature_test_file} is not valid Python (line {err.lineno}: {err.msg})"], coverage, {}
    tests = list(_test_functions(tree))
    if not tests:
        problems.append(f"{target.feature_test_file} defines no test functions")
    for name, node in tests:
        doc = ast.get_docstring(node) or ""
        tags = _tags(doc)
        if tags is None and doc.lower().startswith("example"):
            continue  # a test of one of the task's examples: allowed without requirement numbers
        if tags is None:
            problems.append(f"test {name}: the docstring must start with its requirement numbers, e.g. 'R2, R5: ...'")
            continue
        for t in tags:
            if not 1 <= t <= n_reqs:
                problems.append(f"test {name}: R{t} does not exist (the task has R1 to R{n_reqs})")
            else:
                coverage[f"R{t}"].append(name)
    if tests:
        missing = [r for r, names in coverage.items() if not names and int(r[1:]) not in exempt]
        if missing:
            problems.append(f"requirements with no test: {', '.join(missing)} (every requirement needs one)")
    for bad in _private_imports(tree, package):
        problems.append(f"tests must use only the public API; private import {bad}")
    for bad in _patched_project_names(tree, package):
        problems.append(f"tests must not replace the project's own functions ({bad}): the answer key may not call "
                        f"them. Test behaviour from outside instead (e.g. {package}.testing.CliRunner with input=)")
    lowered = test_src.lower()
    if "solution.patch" in lowered or "solve.sh" in lowered:
        problems.append("tests must not refer to the answer key files")

    try:
        ptree = ast.parse(probes_src)
    except SyntaxError as err:
        return problems + [f"probes.py is not valid Python (line {err.lineno}: {err.msg})"], coverage, {}
    probes = [n for n in ptree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("probe_")]
    if not MIN_PROBES <= len(probes) <= MAX_PROBES:
        problems.append(f"probes.py must define {MIN_PROBES} to {MAX_PROBES} probe_ functions; found {len(probes)}")
    for p in probes:
        a = p.args
        if a.args or a.posonlyargs or a.kwonlyargs or a.vararg or a.kwarg:
            problems.append(f"probe {p.name} must take no parameters")
        tags = _tags(ast.get_docstring(p))
        if tags is None:
            problems.append(f"probe {p.name}: the docstring must start with requirement numbers (R0 if none)")
            continue
        bad = [t for t in tags if not 0 <= t <= n_reqs]
        if bad:
            problems.append(f"probe {p.name}: R{bad[0]} does not exist")
        probe_tags[p.name] = tags
    if re.search(r"\b(tempfile|random|time\.time|datetime\.now|urllib|requests|socket)\b", probes_src):
        problems.append("probes must be deterministic and offline: no tempfile, random, clock or network "
                        "(use relative paths in the current folder)")
    for bad in _private_imports(ptree, package):
        problems.append(f"probes must use only the public API; private import {bad}")

    for i, amb in enumerate(ambiguities, 1):
        if not amb.question.strip():
            problems.append(f"unclear point {i} has no question")
        for t in amb.requirements:
            if not 1 <= t <= n_reqs:
                problems.append(f"unclear point {i}: R{t} does not exist")
    return problems, coverage, probe_tags


def parse_ambiguities(text: str) -> list[Ambiguity]:
    data = json.loads(text) if text.strip() else []
    if not isinstance(data, list):
        raise ValueError("ambiguities.json must be a JSON list")
    return [Ambiguity.model_validate(x) for x in data]
