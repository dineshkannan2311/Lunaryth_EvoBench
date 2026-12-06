"""Stage 3 station: run the Developer, the Alternative developer and the Tester for one task, blind.

Two ways a role can do its work, chosen by config/models.yaml (never by code changes):

  provider "manual"   workspace mode: a coding agent (today Claude Code helpers) edits its own private
                      folder; code collects the change with git and checks it. Exit code 3 = waiting.
  any API provider    api mode: one structured call per attempt (search/replace edits, or the test files);
                      code applies it to the private folder, checks it, and re-asks with the problems
                      (max 3 attempts). Answers go to the replay cache like every other agent.

Both modes end in the same DeveloperResult / TesterResult and pass the same plain-code checks.
"""

from __future__ import annotations

import contextlib
import json
import sys

from dataclasses import dataclass, field
from pathlib import Path

from pydantic import BaseModel, Field

from evobench.shared.agent_runner import AgentRecord, AgentRejectedError, Attempt, ask_checked
from evobench.m3_forward_engineering import roles, workspace
from evobench.shared import lookup, story
from evobench.shared.config import CACHE_DIR, PROJECT_ROOT, ModelChoice, Settings
from evobench.shared.llm import client_for
from evobench.shared.llm.errors import HandoffPending
from evobench.shared.parallel import together
from evobench.shared.target import Target, code_dir
from evobench.shared.textio import read_text, write_text

def script_cmd(name: str) -> str:
    """The exact command a helper runs for one of our scripts: the Python that runs this factory and the
    script's full path. No guess about a .venv folder, so it works wherever the factory is installed."""
    def q(p) -> str:
        return f'"{p}"' if " " in str(p) else str(p)
    return f"{q(Path(sys.executable))} {q(PROJECT_ROOT / 'scripts' / name)}"


def specs_dir(target: Target, cache_dir: Path = CACHE_DIR) -> Path:
    return cache_dir / "opportunity" / f"{target.name}-{target.base_commit[:12]}" / "specs"


def instruction_for(target: Target, slug: str, cache_dir: Path = CACHE_DIR) -> str:
    path = specs_dir(target, cache_dir) / slug / "instruction.md"
    if not path.exists():
        raise FileNotFoundError(f"no instruction.md for task '{slug}' (run `evobench opportunity` first): {path}")
    return read_text(path)


# ---------------------------------------------------------------- how each mode works (part of the brief)

def _how_workspace(role: str, target: Target, folder: Path) -> str:
    check = f"    {script_cmd('check_build.py')} \"{folder}\""
    top = code_dir(folder / "repo") or "."
    example_test = "test_x.py" if target.tests_beside_code else f"{target.test_dir}/test_x.py"
    if role == "tester":
        return f"""# How to work (workspace mode)

Your folder is `{folder}`. Work ONLY inside it and do not open any other folder under `.cache/build`.
`repo/` holds the UNCHANGED project at the pinned commit: read it for the public API and the style of the
existing tests, but do not edit it. Write your three files into `out/`:
`out/{target.feature_test_file}`, `out/probes.py`, `out/ambiguities.json`.

Run your tests against the unchanged project in Docker (from the factory folder `{Path.cwd()}`):
    {script_cmd('sandbox_run.py')} "{folder}" --feature
Every test must FAIL there (the feature does not exist yet) and none may ERROR for another reason
(a typo, a bad fixture). Then check your work with the factory's own checker; it must print OK:
{check}"""
    return f"""# How to work (workspace mode)

Your folder is `{folder}`. Work ONLY inside it and do not open any other folder under `.cache/build`.
`repo/` is your private copy of the project at the pinned commit: edit files under `repo/{top}/` directly.
Run the project's existing tests in Docker against your change (from the factory folder `{Path.cwd()}`):
    {script_cmd('sandbox_run.py')} "{folder}" --existing {example_test}   (one or more test files)
    {script_cmd('sandbox_run.py')} "{folder}" --existing   (the whole suite; can take a few minutes)
Try your feature by hand with a small script run the same way:
    {script_cmd('sandbox_run.py')} "{folder}" --script out/try.py   (your own script in out/; prints its output)
When finished, write a short note (3 to 8 lines) on your approach to `out/approach.md`, then check your
work with the factory's own checker; it must print OK:
{check}"""


EDITS_FORMAT = """# Answer format

Answer with JSON only:
{"approach": "3 to 8 lines on how you solved it",
 "edits": [{"path": "src/...py", "search": "exact existing text, copied character for character, unique in the file",
            "replace": "the new text"}],
 "new_files": {"src/...py": "full content of a new file"}}
Each `search` must appear exactly once in its file. Include enough surrounding lines to make it unique.
To rewrite a WHOLE function, method or class, you may name it instead of copying its text:
  {"path": "src/...py", "symbol": "ClassName.method_name", "replace": "the complete new definition"}
("symbol" replaces the whole definition, decorators included; leave "search" out then).
Two edits must not change the same lines: put such changes into one edit."""

TESTS_FORMAT = """# Answer format

Answer with JSON only:
{"test_file": "full text of the test file", "probes": "full text of probes.py",
 "ambiguities": [{"requirements": [3], "question": "..."}]}"""


def _graph_plan(target: Target, instruction: str, modules: list[str], folder: Path | None = None):
    """Uses the code graph (m1 code_graph) to choose what a builder sees: the modules the task's names live in,
    plus the exact text of connected code in other files. None (old behaviour) if the graph cannot be built.
    Saves context-plan.json and context.mmd (the same neighbourhood as a picture) in the task folder."""
    try:
        from evobench.m1_reverse_engineering import code_graph as cg

        graph = cg.load_or_build(target)
        plan = cg.context_plan(graph, cg.seeds_from_text(graph, instruction), modules, graph.package)
    except Exception:  # noqa: BLE001 - the graph is a help, never a reason to stop a build
        return None, None
    if folder is not None:
        # Lesson (3 Dec): since the builders work at the same time, the plan is made BEFORE any role folder exists;
        # a brand-new task had no task folder yet and the build crashed here.
        folder.parent.mkdir(parents=True, exist_ok=True)
        write_text(folder.parent / "context-plan.json", plan.model_dump_json(indent=1))
        write_text(folder.parent / "context.mmd", cg.mermaid_focus(graph, plan))
    return graph, plan


def _context(repo: Path, modules: list[str], target: Target, role: str, limit: int = 240_000,
             graph=None, plan=None) -> str:
    from evobench.m1_reverse_engineering import code_graph as cg

    parts, used = [], 0
    if plan is not None:
        modules = list(dict.fromkeys([*plan.full_modules, *modules]))
    # Lesson (2 Dec): a new top-level name (click.IPAddress) must be exported in the package's __init__.py.
    # Without its text the AI guessed the import lines and every search/replace edit failed. Always show it.
    for mod in [*modules, *([target.import_name] if target.import_name not in modules else [])]:
        rel = Path(code_dir(repo), *mod.split(".")).with_suffix(".py")
        path = repo / rel
        if not path.exists():
            path, rel = repo / rel.with_suffix("") / "__init__.py", rel.with_suffix("") / "__init__.py"
        if path.exists():
            text = read_text(path)
            if graph is not None and plan is not None and text.count("\n") > cg.BIG_LINES:
                # Lesson (3 Dec): click/core.py (4,000 lines, ~40k tokens) went whole into every call and retry.
                # Like Aider's repo map / Agentless: outline + exact text of the definitions the task touches.
                view = cg.module_view(repo, graph, mod, cg.focus_in_module(graph, mod, plan.seeds))
                if view:
                    parts.append(f"## {rel.as_posix()} (big file: outline + the parts that matter)\n{view}")
                    used += len(view)
                    continue
            if used + len(text) <= limit:
                parts.append(f"## {rel.as_posix()}\n```python\n{text}\n```")
                used += len(text)
    if plan is not None and role != "tester":
        # Code in OTHER files that is connected to the names the task uses (from the code graph). Exact text, so
        # search/replace edits on it apply (lesson 2 Dec: "search text appears 0 times in decorators.py").
        from evobench.m1_reverse_engineering import code_graph as cg

        shown = set(modules)
        for nid in plan.excerpts:
            node = graph.node(nid)
            if node is None or node.module in shown or not (repo / node.path).exists():
                continue
            text = cg.excerpt_text(repo, graph, nid)
            if used + len(text) > limit:
                break
            parts.append(f"## {node.path}, lines {node.lineno}-{node.end_lineno} (`{nid}`, connected code)\n"
                         f"```python\n{text}\n```")
            used += len(text)
        if plan.code_map:
            parts.append("## Code map (from the project's code graph)\n" + plan.code_map)
    facts = atlas_facts(target, plan)
    if facts:
        parts.append("## Facts about the code this task names (from the project atlas)\nWhat uses it, which existing "
                     "tests run it (they must keep passing), and what it does today with the proof line.\n\n"
                     f"```text\n{facts}\n```")
    if role == "tester" and modules:
        sample = repo / target.test_dir / f"test_{modules[0].split('.')[-1]}.py"
        if sample.exists():
            head = "\n".join(read_text(sample).splitlines()[:120])
            parts.append(f"## existing test style ({target.test_dir}/{sample.name}, first lines)\n"
                         f"```python\n{head}\n```")
    return "# Source of the relevant modules\n\n" + "\n\n".join(parts)


ATLAS_CARDS = 6            # pieces of code the task names, one card each
ATLAS_CHARS = 10_000       # about 2,500 tokens


def atlas_facts(target: Target, plan) -> str:
    """The atlas cards of the code the task names (plan.seeds): who uses it, the tests that run it, what it does today.
    Empty when there is no plan or no atlas: the cards help a builder, they never stop a build."""
    from evobench.m1_reverse_engineering import atlas

    if plan is None or not plan.seeds:
        return ""
    at = atlas.try_load(target)
    if at is None:
        return ""
    try:
        return at.cards(plan.seeds[:ATLAS_CARDS], ATLAS_CHARS)
    finally:
        at.close()


def _how_api(role: str, repo: Path, modules: list[str], target: Target, graph=None, plan=None) -> str:
    top = code_dir(repo)
    edits = EDITS_FORMAT.replace('"src/', f'"{top}/' if top else '"')     # click: the text stays the same
    return (TESTS_FORMAT if role == "tester" else edits) + "\n\n" + _context(repo, modules, target, role,
                                                                                     graph=graph, plan=plan)


# ---------------------------------------------------------------- api mode answers

class Edit(BaseModel):
    path: str
    search: str = ""
    replace: str
    symbol: str = ""     # "Class.method" or "function": replace that whole definition (see edits.py)


class EditsAnswer(BaseModel):
    approach: str
    edits: list[Edit] = Field(default_factory=list)
    new_files: dict[str, str] = Field(default_factory=dict)


class TestsAnswer(BaseModel):
    test_file: str
    probes: str
    ambiguities: list[roles.Ambiguity] = Field(default_factory=list)


def _reset(repo: Path, target: Target) -> None:
    workspace._git(repo, "checkout", "--quiet", "--force", workspace.base_ref(target))
    workspace._git(repo, "clean", "-fdxq")


def apply_edits(repo: Path, answer: EditsAnswer) -> list[str]:
    """Applies the edits to the private copy (exact, then loose, or by symbol name; see edits.py).
    Returns problems (the copy may be half-edited). A missed edit's problem shows the nearest real lines."""
    from evobench.m3_forward_engineering import edits as ed

    problems: list[str] = []
    originals: dict[str, str] = {}
    for i, e in enumerate(answer.edits, 1):
        path = repo / e.path
        if ".." in Path(e.path).parts or Path(e.path).is_absolute():
            problems.append(f"edit {i}: path must be relative inside the project: {e.path}")
            continue
        if not path.exists():
            problems.append(f"edit {i}: {e.path} does not exist (use new_files for new files)")
            continue
        text = read_text(path)
        originals.setdefault(e.path, text)
        if e.symbol:
            new, problem = ed.replace_symbol(text, e.symbol, e.replace)
            if problem:
                problems.append(f"edit {i} ({e.path}, symbol `{e.symbol}`): {problem}")
            else:
                write_text(path, new)
            continue
        count = text.count(e.search) if e.search else 0
        if count == 1:
            write_text(path, text.replace(e.search, e.replace, 1))
            continue
        span = ed.loose_span(text, e.search) if count == 0 and e.search else None
        if span:
            a, b, shift = span
            lines = text.split("\n")
            write_text(path, "\n".join(lines[:a] + ed.shift_block(e.replace.strip("\n"), shift).split("\n")
                                       + lines[b:]))
            continue
        msg = f"edit {i}: the search text appears {count} times in {e.path}; it must appear exactly once"
        if count == 0 and e.search and originals[e.path] != text and (
                originals[e.path].count(e.search) == 1 or ed.loose_span(originals[e.path], e.search)):
            msg += ("; it matches the file BEFORE your earlier edits, so an earlier edit already changed these lines: "
                    "put both changes into one edit")
        elif count == 0 and e.search:
            near = ed.nearest_lines(text, e.search)
            if near:
                msg += (f". The nearest real lines in {e.path} are below (copy from them exactly, without the "
                        f"line numbers), or replace the whole function by \"symbol\":\n```\n{near}\n```")
        problems.append(msg)
    for rel, content in answer.new_files.items():
        if ".." in Path(rel).parts or Path(rel).is_absolute():
            problems.append(f"new file path must be relative inside the project: {rel}")
            continue
        if (repo / rel).exists():
            problems.append(f"new file {rel} already exists; edit it instead")
            continue
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        write_text(repo / rel, content)
    return problems


# ---------------------------------------------------------------- collect + check (both modes)

def _record(role: str, choice: ModelChoice, problems: list[str]) -> AgentRecord:
    return AgentRecord(agent=role, provider=choice.provider, model=choice.model, accepted=not problems,
                       attempts=[Attempt(number=1, problems=problems)])


def done_signal(role: str, folder: Path, target: Target) -> bool:
    out = folder / "out"
    if role == "tester":
        return all((out / n).exists() for n in (target.feature_test_file, "probes.py", "ambiguities.json"))
    return (out / "approach.md").exists()


def collect(role: str, folder: Path, target: Target, choice: ModelChoice, instruction: str):
    """Reads the role's work from its folder and checks it. Returns (result or None, problems)."""
    out = folder / "out"
    if role == "tester":
        test_src = read_text(out / target.feature_test_file)
        probes = read_text(out / "probes.py")
        try:
            ambiguities = roles.parse_ambiguities(read_text(out / "ambiguities.json"))
        except Exception as err:  # report, do not crash
            return None, [f"ambiguities.json is not valid: {err}"]
        problems, coverage, tags = roles.check_tests(test_src, probes, ambiguities,
                                                    len(roles.requirements_of(instruction)), target,
                                                    roles.unchanged_requirements(instruction))
        repo_change = workspace.diff(folder / "repo")
        if repo_change.strip():
            problems.append("the tester must not edit repo/ (it is the unchanged project); undo those changes")
        result = roles.TesterResult(mode="workspace", test_file=test_src, probes=probes, ambiguities=ambiguities,
                                    coverage=coverage, probe_tags=tags, record=_record(role, choice, problems))
        return result, problems
    patch = workspace.diff(folder / "repo")
    problems = roles.check_patch(patch, folder / "repo", target)
    approach = read_text(out / "approach.md").strip() if (out / "approach.md").exists() else ""
    if not approach:
        problems.append("out/approach.md is missing or empty")
    result = roles.DeveloperResult(role=role, mode="workspace", approach=approach, patch=patch,
                                   files=workspace.changed_files(patch), record=_record(role, choice, problems))
    return result, problems


def import_problems(repo: Path, target: Target) -> list[str]:
    """Plain code: does the changed package still import? Lesson (2 Dec): both developers used
    `ipaddress` without importing it; the text-only patch check passed, but `import click` crashed."""
    import subprocess
    import sys

    from evobench.shared.sandbox import clean_env, is_local, run_python

    if is_local(target):
        env = {**clean_env(), "PYTHONPATH": str(repo / code_dir(repo)), "PYTHONDONTWRITEBYTECODE": "1"}
        res = subprocess.run([sys.executable, "-c", f"import {target.import_name}"], cwd=repo, env=env,
                             capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
                             stdin=subprocess.DEVNULL)
    else:
        res = run_python(target, f'-c "import {target.import_name}"', {"change.patch": workspace.diff(repo)},
                         setup=("git apply --whitespace=nowarn /work/change.patch",), timeout=120)
    if res.returncode == 0:
        return []
    out = [f"after your edits, `import {target.import_name}` fails:\n{res.stderr.strip()[-1500:]}"]
    if "NameError" in res.stderr:
        out.append("a name used at module level (a class base such as `X[mod.Y]`, a decorator, a default value) "
                   "must be imported at module level. If the project must not import that module when it loads, "
                   "do not use it at module level at all: use the plain base class and import the module inside "
                   "the functions that need it.")
    return out


def existing_test_problems(target: Target, patch: str, show: int = 3) -> list[str]:
    """Runs the project's OWN test suite with the patch (local mode only: about 1-2 minutes, no cost) and
    reports every test that passed before and fails now, with the source of the first few. Lesson (2 Dec):
    a one-time note did not stop the developers from breaking click's test_light_imports."""
    from evobench.m1_reverse_engineering.preflight import baseline
    from evobench.shared.sandbox import is_local, run_tests

    if not is_local(target):
        return []   # in Docker the Evaluator does this check; too slow to repeat inside every attempt
    run = run_tests(target, patch=patch)
    if not run.patch_applied:
        return ["the change does not apply to the clean project"]
    broken = sorted(set(baseline(target)) - run.passed())
    if not broken:
        return []
    out = [f"your change breaks {len(broken)} existing test(s) of the project; they must keep passing: "
           + ", ".join(broken[:20])]
    out += [f"source of {t}:\n{_test_source(target, t)}" for t in broken[:show]]
    return out


def _api_developer(role, folder, target, settings, prompt_brief, agent: str | None = None):
    client = client_for(settings, agent or role)
    repo = folder / "repo"
    holder: dict = {}
    # the look-up loop (3 Dec): the builder asks the clean project questions first; "" when switched off
    prompt_brief += lookup.research(client, agent=agent or role, prompt=prompt_brief, root=repo, target=target,
                                    task=folder.parent.name, save=folder / "out" / "lookups.json")

    def check(ans: EditsAnswer) -> list[str]:
        _reset(repo, target)
        problems = apply_edits(repo, ans)
        # Lesson (2 Dec): the AI guessed the text of a file it was not shown. Since 3 Dec each missed edit's problem
        # shows the nearest real lines instead of the whole file (the whole file cost up to ~15k tokens per retry).
        patch = workspace.diff(repo)
        problems += roles.check_patch(patch, repo, target)
        if not problems:
            problems += import_problems(repo, target)
        if not problems:
            problems += existing_test_problems(target, patch)
        holder["patch"] = patch
        return problems

    got = ask_checked(client, agent=role, system="You write precise, minimal code changes.",
                      prompt=prompt_brief, schema=EditsAnswer, check=check)
    patch = holder["patch"]
    write_text(folder / "out" / "approach.md", got.value.approach)
    return roles.DeveloperResult(role=role, mode="api", approach=got.value.approach, patch=patch,
                                 files=workspace.changed_files(patch), record=got.record)


def _escalate(role, folder, target, settings, api_brief, err):
    """One more try with the stronger 'escalation' model after the role's own model failed every attempt
    (lesson 3 Dec: the DeepSeek developer gave an empty change twice; gpt-5 built the same task). Only when the
    settings name an escalation model that differs from the role's. The switch is logged in escalation.json and
    the result's record names the model that really answered, so the evidence stays honest."""
    if "escalation" not in settings.agents:
        raise err
    own, up = settings.for_agent(role), settings.for_agent("escalation")
    if (own.provider, own.model) == (up.provider, up.model):
        raise err
    note = {"role": role, "from": f"{own.provider}/{own.model}", "to": f"{up.provider}/{up.model}",
            "reason": err.record.attempts[-1].problems[:5]}
    try:
        reasons = "; ".join(p[:200] for p in note["reason"][:3])
        result = _api_developer(role, folder, target, settings,
                                api_brief + f"\n(Escalated: an earlier builder failed with: {reasons})\n",
                                agent="escalation")
    except AgentRejectedError:
        write_text(folder / "escalation.json", json.dumps({**note, "result": "failed too"}, indent=1))
        raise
    write_text(folder / "escalation.json", json.dumps({**note, "result": "accepted"}, indent=1))
    return result


def _api_tester(folder, target, settings, prompt_brief, instruction):
    client = client_for(settings, "tester")
    n = len(roles.requirements_of(instruction))
    prompt_brief += lookup.research(client, agent="tester", prompt=prompt_brief, root=folder / "repo", target=target,
                                    task=folder.parent.name, save=folder / "out" / "lookups.json")
    holder: dict = {}

    def check(ans: TestsAnswer) -> list[str]:
        problems, coverage, tags = roles.check_tests(ans.test_file, ans.probes, ans.ambiguities, n, target,
                                                    roles.unchanged_requirements(instruction))
        holder.update(coverage=coverage, tags=tags)
        return problems

    got = ask_checked(client, agent="tester", system="You write precise, specification-based tests.",
                      prompt=prompt_brief, schema=TestsAnswer, check=check)
    out = folder / "out"
    write_text(out / target.feature_test_file, got.value.test_file)
    write_text(out / "probes.py", got.value.probes)
    write_text(out / "ambiguities.json", "[]" if not got.value.ambiguities else
               "[\n" + ",\n".join(a.model_dump_json() for a in got.value.ambiguities) + "\n]\n")
    return roles.TesterResult(mode="api", test_file=got.value.test_file, probes=got.value.probes,
                              ambiguities=got.value.ambiguities, coverage=holder["coverage"],
                              probe_tags=holder["tags"], record=got.record)


WITHHELD = {
    "developer": ["hidden tests", "probes", "the alternative developer's work"],
    "alt_developer": ["hidden tests", "probes", "the developer's work"],
    "tester": ["both answer keys (developer, alt_developer)"],
}


def _low_diversity(target: Target, slug: str, cache_dir: Path) -> bool:
    """True when the last evaluation asked for the alternative key to be rebuilt (too similar)."""
    path = workspace.build_root(target, cache_dir) / slug / "evaluation.json"
    if not path.exists():
        return False
    findings = workspace.load_json(path).get("findings", [])
    return any(f.get("route") == "rebuild-alternative" for f in findings)


def _test_source(target: Target, test_id: str, limit: int = 6000) -> str:
    """The source of one existing project test ("tests/test_x.py::test_y"), plus the file's module-level
    names it may use (constants), from the pinned project. Public code, so the builder may see it."""
    import ast

    from evobench.m1_reverse_engineering.source import checkout

    rel, _, name = test_id.partition("::")
    path = checkout(target) / rel
    if not path.exists():
        return f"# {test_id} (source not found)"
    text = read_text(path)
    lines = text.splitlines()
    tree = ast.parse(text)
    parts = [ast.get_source_segment(text, n) or "" for n in tree.body
             if isinstance(n, (ast.Assign, ast.AnnAssign))]
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name.split("[")[0]:
            start = min([d.lineno for d in n.decorator_list] + [n.lineno]) - 1
            parts.append("\n".join(lines[start:n.end_lineno]))
    return ("# " + rel + "\n" + "\n\n".join(p for p in parts if p))[:limit]


def last_round_note(target: Target, slug: str, role: str, cache_dir: Path = CACHE_DIR) -> str:
    """Feedback for a rebuilt developer key, from the last evaluation, that keeps it blind to the hidden tests:
    the project's OWN tests its key broke (public), and only the NUMBERS of the requirements its key missed.
    Lesson (2 Dec): without it a rebuild sent the same prompt, and the replay cache gave the same answer back."""
    path = workspace.build_root(target, cache_dir) / slug / "evaluation.json"
    if role == "tester" or not path.exists():
        return ""
    key = "developer" if role == "developer" else "alt_developer"
    broken, missed = [], set()
    for f in workspace.load_json(path).get("findings", []):
        if f.get("route") != "builder-mistake":
            continue
        detail = f.get("detail", "")
        if f.get("source") == "existing-tests" and f"the {key} key breaks existing test " in detail:
            broken.append(detail.rsplit(" ", 1)[-1])
        elif f.get("source") == "tests" and detail.endswith(f"fails only with the {key} key"):
            missed.update(f.get("requirements", []))
    if not broken and not missed:
        return ""
    out = ["", "## Your previous answer (last round) was checked; fix these points", ""]
    for t in sorted(set(broken)):
        out.append(f"- It breaks the project's existing test `{t}`; it must keep passing. The test:")
        out.append(f"```python\n{_test_source(target, t)}\n```")
    if missed:
        out.append("- It does not meet requirement(s) " + ", ".join(str(n) for n in sorted(missed))
                   + " of the task text. Read them again word by word (names, keys and messages must be exact).")
    return "\n".join(out) + "\n"


@dataclass
class BuildResult:
    done: list[str] = field(default_factory=list)
    pending: dict[str, Path] = field(default_factory=dict)       # role -> folder with BRIEF.md
    failed: dict[str, list[str]] = field(default_factory=dict)   # role -> problems


ROLE_WHAT = {
    "developer": "writing answer code 1 from the task text (it never sees the hidden tests)",
    "alt_developer": "writing answer code 2 on its own (it never sees answer 1 or the tests)",
    "tester": "writing the hidden tests and probe inputs from the task text (it never sees any answer code)",
}


def _tell_result(role: str, slug: str, result) -> None:
    if role == "tester":
        tests, probes = result.test_file.count("def test_"), result.probes.count("def probe_")
        story.tell("found", f"tester: {tests} hidden tests, {probes} probe inputs, {len(result.ambiguities)} point(s) "
                            "the task text leaves open", task=slug, agent="tester",
                   more="\n".join(a.question for a in result.ambiguities[:6]))
    else:
        story.tell("found", f"{role}: answer ready, changes {', '.join(result.files) or 'no file'}; its own "
                            "explanation:", task=slug, agent=role, more=result.approach)


def prepare_shared(target: Target, cache_dir: Path = CACHE_DIR) -> None:
    """Makes the things every builder shares ONCE, before builders work at the same time: the clean project copy,
    the list of the project's passing tests and the code graph. Each is saved on disk, so later calls only read it.
    A failure here is ignored: the builder that needs the thing meets the same error and reports it as before."""
    from evobench.m1_reverse_engineering import code_graph as cg
    from evobench.m1_reverse_engineering.preflight import baseline
    from evobench.m1_reverse_engineering.source import checkout, git_snapshot

    steps = [lambda: git_snapshot(target, cache_dir=cache_dir) if target.local_path else checkout(target),
             lambda: baseline(target), lambda: cg.load_or_build(target)]
    for step in steps:
        with contextlib.suppress(Exception):
            step()


def run(target: Target, settings: Settings, slug: str, *, only: tuple[str, ...] = workspace.ROLES,
        modules: list[str] | None = None, fresh: tuple[str, ...] = (),
        cache_dir: Path = CACHE_DIR) -> BuildResult:
    """fresh: roles whose earlier work is thrown away and rebuilt (next round).
    The roles work AT THE SAME TIME (3 Dec): each has its own folder and its own AI client, and none sees the
    others' work, so nothing changes but the waiting time. EVOBENCH_PARALLEL=1 makes them work one after another."""
    from evobench.m3_forward_engineering import clarify

    out = BuildResult()
    try:
        clarify.run(target, settings, slug, modules=modules, cache_dir=cache_dir)     # first the text, then the answers
    except HandoffPending as err:
        out.pending["tester"] = err.question
        return out
    instruction = instruction_for(target, slug, cache_dir)
    strict = _low_diversity(target, slug, cache_dir)
    todo = []
    for role in only:
        folder = workspace.role_dir(target, slug, role, cache_dir)
        rebuild = role in fresh and (folder / "result.json").exists()
        if (folder / "result.json").exists() and not rebuild:
            out.done.append(role)
            story.tell("skip", f"{role}: its answer was built and checked earlier (saved), so it is not built again",
                       task=slug, agent=role)
        else:
            todo.append((role, rebuild))
    if not todo:
        return out
    shared: dict = {}
    if any(settings.for_agent(role).provider != "manual" for role, _ in todo):
        prepare_shared(target, cache_dir)
        # one plan for the whole task (same text, same modules); it is saved once in the task folder
        shared["graph"], shared["plan"] = _graph_plan(target, instruction, modules or [],
                                                      workspace.role_dir(target, slug, todo[0][0], cache_dir))
        if len(todo) > 1:
            story.tell("doing", f"{len(todo)} builders work at the same time: {', '.join(r for r, _ in todo)}",
                       task=slug)

    def one(role: str, rebuild: bool):
        """('done', result) | ('pending', folder) | ('failed', problems) for one role."""
        folder = workspace.role_dir(target, slug, role, cache_dir)
        choice = settings.for_agent(role)
        mode = "workspace" if choice.provider == "manual" else "api"
        how = _how_workspace(role, target, folder) if mode == "workspace" else ""
        text = roles.brief(role, target, instruction, how, strict=strict and role == "alt_developer")
        folder = workspace.prepare(target, slug, role, text, {"instruction.md": instruction}, WITHHELD[role],
                                   cache_dir=cache_dir, fresh=rebuild)
        if mode == "workspace":
            if not done_signal(role, folder, target):
                return "pending", folder
            result, problems = collect(role, folder, target, choice, instruction)
            if problems or result is None:
                marker = target.feature_test_file if role == "tester" else "approach.md"
                if workspace.send_back(folder, marker, problems or ["the answer could not be read"]):
                    story.tell("problem", f"{role}: the answer did not pass the checks; sent back to the same "
                                          "helper with the problems listed", task=slug, agent=role,
                               more="\n".join(problems[:8]))
                    return "pending", folder
                return "failed", problems
        else:
            graph, plan = shared["graph"], shared["plan"]
            api_brief = roles.brief(role, target, instruction,
                                    _how_api(role, folder / "repo", modules or [], target, graph, plan),
                                    strict=strict and role == "alt_developer")
            if rebuild:
                api_brief += last_round_note(target, slug, role, cache_dir)
            rnd = workspace.load_info(folder).round
            if rnd > 1:  # a new round is a new request: otherwise the replay cache repeats the failed answers
                api_brief += f"\n(Build round {rnd}.)\n"
            story.tell("doing", f"{role}: {ROLE_WHAT.get(role, 'working')}", task=slug, agent=role)
            try:
                if role == "tester":
                    result = _api_tester(folder, target, settings, api_brief, instruction)
                else:
                    try:
                        result = _api_developer(role, folder, target, settings, api_brief)
                    except AgentRejectedError as err:
                        result = _escalate(role, folder, target, settings, api_brief, err)
            except AgentRejectedError as err:
                problems = err.record.attempts[-1].problems
                story.tell("problem", f"{role}: no answer passed the checks", task=slug, agent=role,
                           more="\n".join(problems[:8]))
                return "failed", problems
            except HandoffPending as err:  # pragma: no cover - manual provider is handled above
                return "pending", err.question
        workspace.save_result(folder, result)
        _tell_result(role, slug, result)
        return "done", result

    answers = together([lambda role=role, rebuild=rebuild: one(role, rebuild) for role, rebuild in todo])
    for (role, _), get in zip(todo, answers, strict=True):
        kind, value = get()          # an unexpected error of a role is raised here, after the others finished
        if kind == "done":
            out.done.append(role)
        elif kind == "pending":
            out.pending[role] = value
        else:
            out.failed[role] = value
    out.done.sort(key=list(only).index)
    return out
