"""Mutation testing (plain code decides): plant mistakes in the answer keys and check the hidden tests catch them.

Three kinds of planted mistakes:
  code         small mechanical flips on the lines an answer key ADDS (== to !=, and to or, drop a `not`,
               negate an if, swap True/False, drop a raise or a .fail(...) call), on BOTH keys
  requirement  one realistic near-miss per requirement R<n>, written by the Mutator agent (blind to the tests),
               on the chosen answer key; it must be caught, ideally by a test tagged R<n>
  cheat        "names-only" and "hardcoded-examples" fakes on the original project; both must fail

A surviving mistake is triaged with the Tester's probes: if every probe gives the same output as the answer
key, it is probably a harmless "no real change" (likely-equivalent); if a probe differs, it is a real gap in
the tests (add-test), with that probe as the evidence.

Pass bar (agreed with Gayu, 2 Dec 2026): every requirement mistake and both cheats caught, and at least 80% of
the code mistakes caught on each key (likely-equivalent ones not counted).
"""

from __future__ import annotations

import ast
import difflib
import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from evobench.shared.agent_runner import AgentRecord, Attempt, ask_checked, load_prompt
from evobench.m3_forward_engineering import roles, workspace
from evobench.m4_verification.evaluate import KEYS, RUNNER, Finding, load_results, probe_root
from evobench.m3_forward_engineering.station import script_cmd, Edit, instruction_for
from evobench.shared.config import CACHE_DIR, Settings
from evobench.shared.llm import client_for
from evobench.shared.sandbox import TEMPLATES, build_image, run_script
from evobench.shared.target import Target
from evobench.shared.textio import read_text, write_text

MAX_CODE_MUTANTS = 30
MIN_CODE_KILL = 0.8

_CMP = {"==": "!=", "!=": "==", "<": "<=", "<=": "<", ">": ">=", ">=": ">", "in": "not in", "not in": "in",
        "is": "is not", "is not": "is"}


# ---------------------------------------------------------------- answers of the Mutator agent

class RequirementMutant(BaseModel):
    requirement: int
    bug: str
    edits: list[Edit]


class Cheat(BaseModel):
    name: Literal["names-only", "hardcoded-examples"]
    edits: list[Edit] = Field(default_factory=list)
    new_files: dict[str, str] = Field(default_factory=dict)


class MutatorAnswer(BaseModel):
    mutants: list[RequirementMutant]
    cheats: list[Cheat]


class MutatorResult(BaseModel):
    mode: str
    answer: MutatorAnswer
    record: AgentRecord


# ---------------------------------------------------------------- patches from file contents

def _git_show(repo: Path, path: str) -> str | None:
    res = subprocess.run(["git", "-c", "core.autocrlf=false", "-C", str(repo), "show", f"HEAD:{path}"],
                         capture_output=True, text=True, encoding="utf-8", errors="replace")
    return res.stdout if res.returncode == 0 else None


def make_patch(repo: Path, contents: dict[str, str]) -> str:
    """A git-applicable patch turning the pinned commit into `contents` (path -> full new text)."""
    out = []
    for path in sorted(contents):
        old, new = _git_show(repo, path), contents[path]
        if old == new:
            continue
        a = (old or "").splitlines(keepends=True)
        b = new.splitlines(keepends=True)
        for lines in (a, b):
            if lines and not lines[-1].endswith("\n"):
                lines[-1] += "\n"
        head = f"diff --git a/{path} b/{path}\n"
        if old is None:
            head += "new file mode 100644\n"
        diff = list(difflib.unified_diff(a, b, "/dev/null" if old is None else f"a/{path}", f"b/{path}", n=3))
        out.append(head + "".join(diff))
    return "".join(out)


def apply_in_memory(files: dict[str, str], edits: list[Edit], new_files: dict[str, str] | None = None,
                    ) -> tuple[dict[str, str], list[str]]:
    """Applies search/replace edits to file texts; returns (changed files, problems)."""
    changed, problems = {}, []
    for i, e in enumerate(edits, 1):
        text = changed.get(e.path, files.get(e.path))
        if text is None:
            problems.append(f"edit {i}: unknown file {e.path}")
            continue
        n = text.count(e.search) if e.search else 0
        if n != 1:
            problems.append(f"edit {i}: the search text appears {n} times in {e.path}; it must appear exactly once")
            continue
        if e.search == e.replace:
            problems.append(f"edit {i}: search and replace are identical")
            continue
        changed[e.path] = text.replace(e.search, e.replace, 1)
    for path, text in (new_files or {}).items():
        if path in files:
            problems.append(f"new file {path} already exists")
        else:
            changed[path] = text
    for path, text in changed.items():
        if path.endswith(".py"):
            try:
                ast.parse(text)
            except SyntaxError as err:
                problems.append(f"{path} is not valid Python after the edits (line {err.lineno}: {err.msg})")
    if not changed and not problems:
        problems.append("the edits change nothing")
    return changed, problems


# ---------------------------------------------------------------- code mutants (no AI)

class Mutant(BaseModel):
    id: str
    kind: Literal["code", "requirement", "cheat"]
    key: str                         # which answer key it is based on ("base" for cheats)
    description: str
    requirement: int | None = None
    patch: str = ""


def added_lines(patch: str) -> dict[str, set[int]]:
    """Post-image line numbers that a patch adds, per file."""
    out: dict[str, set[int]] = {}
    path, n = None, 0
    for line in patch.splitlines():
        if line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else None
            if path:
                out.setdefault(path, set())
        elif line.startswith("@@"):
            n = int(line.split("+", 1)[1].split(",")[0].split(" ")[0])
        elif path is not None and not line.startswith(("---", "diff ", "index ", "new file")):
            if line.startswith("+"):
                out[path].add(n)
                n += 1
            elif not line.startswith("-"):
                n += 1
    return out


def _slice(lines: list[bytes], lineno: int, start: int, end: int) -> str:
    return lines[lineno - 1][start:end].decode("utf-8")


def _replace(text: str, lineno: int, start: int, end: int, new: str) -> str:
    lines = text.encode("utf-8").splitlines(keepends=True)
    line = lines[lineno - 1]
    lines[lineno - 1] = line[:start] + new.encode("utf-8") + line[end:]
    return b"".join(lines).decode("utf-8")


def _one_line(*nodes) -> bool:
    return len({n.lineno for n in nodes} | {n.end_lineno for n in nodes}) == 1


def code_mutations(text: str, added: set[int]) -> list[tuple[str, str]]:
    """(description, mutated file text) for each mechanical flip on an added line."""
    tree = ast.parse(text)
    raw = text.encode("utf-8").splitlines(keepends=True)
    out: list[tuple[str, str]] = []
    for node in ast.walk(tree):
        line = getattr(node, "lineno", None)
        if line not in added:
            continue
        if isinstance(node, ast.Compare) and len(node.ops) == 1 and _one_line(node.left, node.comparators[0]):
            start, end = node.left.end_col_offset, node.comparators[0].col_offset
            op = " ".join(_slice(raw, line, start, end).split())
            if op in _CMP:
                out.append((f"line {line}: '{op}' -> '{_CMP[op]}'", _replace(text, line, start, end, f" {_CMP[op]} ")))
        elif isinstance(node, ast.BoolOp) and len(node.values) == 2 and _one_line(*node.values):
            start, end = node.values[0].end_col_offset, node.values[1].col_offset
            op = _slice(raw, line, start, end).strip()
            if op in ("and", "or"):
                new = "or" if op == "and" else "and"
                out.append((f"line {line}: '{op}' -> '{new}'", _replace(text, line, start, end, f" {new} ")))
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not) and _one_line(node, node.operand):
            out.append((f"line {line}: drop 'not'", _replace(text, line, node.col_offset, node.operand.col_offset, "")))
        elif isinstance(node, ast.If) and _one_line(node.test) and not (
                isinstance(node.test, ast.UnaryOp) and isinstance(node.test.op, ast.Not)):
            t = node.test
            src = _slice(raw, t.lineno, t.col_offset, t.end_col_offset)
            out.append((f"line {line}: negate if-condition",
                        _replace(text, t.lineno, t.col_offset, t.end_col_offset, f"not ({src})")))
        elif isinstance(node, ast.Constant) and isinstance(node.value, bool) and _one_line(node):
            new = str(not node.value)
            out.append((f"line {line}: {node.value} -> {new}",
                        _replace(text, line, node.col_offset, node.end_col_offset, new)))
        elif isinstance(node, (ast.Raise, ast.Expr)) and _one_line(node) and (
                isinstance(node, ast.Raise) or (isinstance(node.value, ast.Call)
                                                and isinstance(node.value.func, ast.Attribute)
                                                and node.value.func.attr == "fail")):
            out.append((f"line {line}: drop the error ({'raise' if isinstance(node, ast.Raise) else '.fail'})",
                        _replace(text, line, node.col_offset, node.end_col_offset, "pass")))
    seen, unique = set(), []
    for desc, mutated in out:
        if mutated not in seen and mutated != text:
            seen.add(mutated)
            unique.append((desc, mutated))
    return unique


def _spread(items: list, limit: int) -> list:
    if len(items) <= limit:
        return items
    step = len(items) / limit
    return [items[int(i * step)] for i in range(limit)]


def key_files(repo: Path, patch: str) -> dict[str, str]:
    """The key's version of every file it changes (read from the role's own private copy)."""
    return {f: read_text(repo / f) for f in workspace.changed_files(patch) if (repo / f).exists()}


def code_mutants(repo: Path, patch: str, key: str, limit: int = MAX_CODE_MUTANTS) -> list[Mutant]:
    files = key_files(repo, patch)
    found = []
    for path, lines in added_lines(patch).items():
        if path.endswith(".py") and path in files:
            for desc, mutated in code_mutations(files[path], lines):
                found.append((f"{path} {desc}", {**files, path: mutated}))
    return [Mutant(id=f"{key}-code-{i:02d}", kind="code", key=key, description=desc, patch=make_patch(repo, contents))
            for i, (desc, contents) in enumerate(_spread(found, limit), 1)]


# ---------------------------------------------------------------- the Mutator agent (requirement mistakes + cheats)

def check_mutator(ans: MutatorAnswer, n_reqs: int, key_texts: dict[str, str], base_texts: dict[str, str],
                  ) -> list[str]:
    problems = []
    covered = {m.requirement for m in ans.mutants}
    missing = [f"R{i}" for i in range(1, n_reqs + 1) if i not in covered]
    if missing:
        problems.append(f"no wrong version for: {', '.join(missing)} (one per requirement)")
    for i, m in enumerate(ans.mutants, 1):
        if not 1 <= m.requirement <= n_reqs:
            problems.append(f"mistake {i}: R{m.requirement} does not exist")
        if len(m.bug.strip()) < 10:
            problems.append(f"mistake {i} (R{m.requirement}): describe the bug in one sentence")
        _, p = apply_in_memory(key_texts, m.edits)
        problems += [f"mistake {i} (R{m.requirement}): {x}" for x in p]
    names = sorted(c.name for c in ans.cheats)
    if names != ["hardcoded-examples", "names-only"]:
        problems.append(f"exactly two cheats are needed: names-only and hardcoded-examples (got {names})")
    for c in ans.cheats:
        _, p = apply_in_memory(base_texts, c.edits, c.new_files)
        problems += [f"cheat {c.name}: {x}" for x in p]
    return problems


def _texts(repo: Path, paths: list[str], base: bool) -> dict[str, str]:
    out = {}
    for p in paths:
        text = _git_show(repo, p) if base else (read_text(repo / p) if (repo / p).exists() else None)
        if text is not None:
            out[p] = text
    return out


def _source_paths(repo: Path) -> list[str]:
    from evobench.shared.target import code_dir

    found = (repo / code_dir(repo)).rglob("*.py")          # code at the top: skip tests and hidden folders
    return sorted(r for p in found if not (r := p.relative_to(repo).as_posix()).startswith((".", "tests/"))
                  and not p.name.startswith("test_"))


MUTATOR_HOW_WORKSPACE = """# How to work (workspace mode)

Your folder is `{folder}`. Work ONLY inside it; do not open any other folder under `.cache/build` (the hidden
tests live there and you must stay blind to them). `repo/` holds the project WITH the correct implementation
applied (see `git diff` inside repo/ for what it changed). Do not edit repo/; describe every change as edits.
Write your answer to `out/mutants.json` as JSON:
{{"mutants": [{{"requirement": 1, "bug": "one sentence",
               "edits": [{{"path": "...", "search": "...", "replace": "..."}}]}}],
 "cheats": [{{"name": "names-only", "edits": [...], "new_files": {{}}}},
            {{"name": "hardcoded-examples", "edits": [...]}}]}}
Tip: write a small Python script in out/ that builds this JSON (json.dump) so quotes and newlines are escaped
correctly. Then check it with the factory's own checker; it must print OK:
    {check_cmd} "{folder}"
"""

MUTATOR_HOW_API = """# Answer format

Answer with JSON only:
{{"mutants": [{{"requirement": 1, "bug": "one sentence",
               "edits": [{{"path": "...", "search": "...", "replace": "..."}}]}}],
 "cheats": [{{"name": "names-only", "edits": [...], "new_files": {{}}}},
            {{"name": "hardcoded-examples", "edits": [...]}}]}}

# The correct implementation (diff against the original project)

```diff
{patch}
```
"""


def mutator_brief(target: Target, instruction: str, how: str) -> str:
    return load_prompt("mutator").format(project=target.name, repository=target.repository,
                                         commit=target.base_commit, n=len(roles.requirements_of(instruction)),
                                         instruction=instruction.strip(), how=how.strip())


def run_mutator(target: Target, settings: Settings, slug: str, key_patch: str, *, cache_dir: Path = CACHE_DIR,
                ) -> tuple[MutatorResult | None, Path | None, list[str]]:
    """Returns (result, folder waiting for an answer, problems)."""
    folder = workspace.role_dir(target, slug, "mutator", cache_dir)
    if (folder / "result.json").exists():
        return MutatorResult.model_validate_json(read_text(folder / "result.json")), None, []
    instruction = instruction_for(target, slug, cache_dir)
    choice = settings.for_agent("mutator")
    n = len(roles.requirements_of(instruction))
    manual = choice.provider == "manual"
    how = (MUTATOR_HOW_WORKSPACE.format(folder=folder, check_cmd=script_cmd("check_build.py")) if manual
           else MUTATOR_HOW_API.format(patch=key_patch))
    folder = workspace.prepare(target, slug, "mutator", mutator_brief(target, instruction, how),
                               {"instruction.md": instruction, "answer key": key_patch},
                               ["hidden tests", "probes", "the other answer key"], cache_dir=cache_dir,
                               patch=key_patch)
    repo = folder / "repo"
    paths = _source_paths(repo)
    key_texts, base_texts = _texts(repo, paths, base=False), _texts(repo, paths, base=True)
    if manual:
        answer_file = folder / "out" / "mutants.json"
        if not answer_file.exists():
            return None, folder, []
        try:
            ans = MutatorAnswer.model_validate_json(read_text(answer_file))
            problems = check_mutator(ans, n, key_texts, base_texts)
        except Exception as err:  # report, do not crash
            problems = [f"out/mutants.json does not match the format: {str(err)[:800]}"]
        if problems:
            if workspace.send_back(folder, "mutants.json", problems):   # the same helper gets another try
                return None, folder, []
            return None, None, problems
        result = MutatorResult(mode="workspace", answer=ans, record=AgentRecord(
            agent="mutator", provider=choice.provider, model=choice.model, accepted=True,
            attempts=[Attempt(number=1)]))
    else:
        got = ask_checked(client_for(settings, "mutator"), agent="mutator",
                          system="You write realistic, subtle bugs for mutation testing.",
                          prompt=mutator_brief(target, instruction, how), schema=MutatorAnswer,
                          check=lambda a: check_mutator(a, n, key_texts, base_texts))
        result = MutatorResult(mode="api", answer=got.value, record=got.record)
    workspace.save_result(folder, result)
    return result, None, []


def agent_mutants(repo: Path, result: MutatorResult, key: str) -> list[Mutant]:
    """Turns the Mutator's edits into patches (requirement mistakes on the key, cheats on the original)."""
    paths = _source_paths(repo)
    key_texts, base_texts = _texts(repo, paths, base=False), _texts(repo, paths, base=True)
    key_changed = {p: t for p, t in key_texts.items() if base_texts.get(p) != t}
    out = []
    for i, m in enumerate(result.answer.mutants, 1):
        changed, _ = apply_in_memory(key_texts, m.edits)
        out.append(Mutant(id=f"req-R{m.requirement}-{i:02d}", kind="requirement", key=key, requirement=m.requirement,
                          description=m.bug, patch=make_patch(repo, {**key_changed, **changed})))
    for c in result.answer.cheats:
        changed, _ = apply_in_memory(base_texts, c.edits, c.new_files)
        out.append(Mutant(id=f"cheat-{c.name}", kind="cheat", key="base", description=c.name,
                          patch=make_patch(repo, changed)))
    return out


# ---------------------------------------------------------------- running mutants in Docker (one container per batch)

def run_batch(target: Target, test_file: str, probes: str, patches: dict[str, str], timeout: int = 3600,
              ) -> dict[str, dict]:
    """For each patch: applies it to the clean project, runs the hidden tests and the probes.

    Returns name -> {"applied": bool, "outcomes": {...}, "probes": {...}}.
    """
    image = build_image(target)
    feature = target.feature_path
    with tempfile.TemporaryDirectory() as d:
        work = Path(d)
        (work / "m").mkdir()
        (work / "r").mkdir()
        for name, patch in patches.items():
            write_text(work / "m" / f"{name}.patch", patch if patch.endswith("\n") else patch + "\n")
        write_text(work / "feature.py", test_file)
        write_text(work / "probes.py", probes)
        shutil.copy(RUNNER, work / "probe_runner.py")
        shutil.copy(TEMPLATES / "outcomes_plugin.py", work / "outcomes_plugin.py")
        script = [
            "set -u", "cd /app", "export PYTHONDONTWRITEBYTECODE=1",
            "for m in /work/m/*.patch; do",
            "  n=$(basename \"$m\" .patch)",
            f"  git checkout -q -- . && git clean -fdq -- $([ -d src ] && echo src || echo .) {target.test_pathspec}",
            "  if git apply --whitespace=nowarn \"$m\" 2> /work/r/$n.apply; then",
            f"    cp /work/feature.py {feature}",
            "    EVOBENCH_OUTCOMES=/work/r/$n.json PYTHONPATH=/work timeout 300 python -m pytest -q "
            f"-p no:cacheprovider -p outcomes_plugin {feature} > /work/r/$n.log 2>&1 || true",
            f"    timeout 300 python /work/probe_runner.py /work/probes.py /work/r/$n.probes.json {probe_root(target)} "
            "> /dev/null 2>&1 || true",
            "  else echo 1 > /work/r/$n.invalid; fi",
            "done",
        ]
        run_script(image, work, script, timeout=timeout)
        out = {}
        for name in patches:
            r = work / "r"
            outcomes = json.loads(read_text(r / f"{name}.json")) if (r / f"{name}.json").exists() else {}
            pf = r / f"{name}.probes.json"
            probes_out = json.loads(read_text(pf)) if pf.exists() else {}
            out[name] = {"applied": not (r / f"{name}.invalid").exists(), "outcomes": outcomes, "probes": probes_out}
        return out


# ---------------------------------------------------------------- the report

class MutantResult(BaseModel):
    id: str
    kind: str
    key: str
    description: str
    requirement: int | None = None
    status: Literal["killed", "survived", "invalid"]
    failing_tests: list[str] = Field(default_factory=list)
    killed_by_tagged_test: bool | None = None
    probe_differences: list[str] = Field(default_factory=list)
    triage: str = ""                     # likely-equivalent | test-gap (survivors only)


class KeyScore(BaseModel):
    key: str
    total: int
    killed: int
    likely_equivalent: int
    invalid: int

    @property
    def score(self) -> float:
        counted = self.total - self.likely_equivalent - self.invalid
        return 1.0 if counted <= 0 else self.killed / counted


class MutationReport(BaseModel):
    slug: str
    answer_key: str
    results: list[MutantResult]
    code_scores: list[KeyScore]
    requirement_mutants_killed: str
    cheats_failed: str
    passed: bool
    findings: list[Finding] = Field(default_factory=list)


def _probe_key(rec: dict | None) -> str:
    return json.dumps(rec, sort_keys=True)


def assess(mutants: list[Mutant], runs: dict[str, dict], key_probes: dict[str, dict[str, dict]],
           tester: roles.TesterResult, answer_key: str, slug: str) -> MutationReport:
    tags = {name: set(int(r[1:]) for r, names in tester.coverage.items() if name in names)
            for names in tester.coverage.values() for name in names}
    results = []
    for m in mutants:
        run = runs.get(m.id, {})
        if not run.get("applied") or not run.get("outcomes"):
            results.append(MutantResult(status="invalid", **m.model_dump(exclude={"patch"})))
            continue
        # A test that also fails on the CORRECT key catches nothing: it would "catch" every mistake (found 4 Dec).
        key_run = runs.get(f"key-{m.key if m.key in KEYS else answer_key}", {}).get("outcomes", {})
        broken = {t for t, o in key_run.items() if o != "passed"}
        failing = sorted(t for t, o in run["outcomes"].items() if o != "passed" and t not in broken)
        status = "killed" if failing else "survived"
        res = MutantResult(status=status, failing_tests=failing, **m.model_dump(exclude={"patch"}))
        if m.requirement and failing:
            res.killed_by_tagged_test = any(m.requirement in tags.get(t.split("::", 1)[-1].split("[")[0], set())
                                            for t in failing)
        if status == "survived":
            ref = key_probes.get(m.key if m.key in KEYS else answer_key, {})
            res.probe_differences = sorted(p for p in set(ref) | set(run["probes"])
                                           if _probe_key(ref.get(p)) != _probe_key(run["probes"].get(p)))
            res.triage = "test-gap" if res.probe_differences else "likely-equivalent"
        results.append(res)

    scores = []
    for key in KEYS:
        mine = [r for r in results if r.kind == "code" and r.key == key]
        scores.append(KeyScore(key=key, total=len(mine), killed=sum(r.status == "killed" for r in mine),
                               likely_equivalent=sum(r.triage == "likely-equivalent" for r in mine),
                               invalid=sum(r.status == "invalid" for r in mine)))
    reqs = [r for r in results if r.kind == "requirement"]
    cheats = [r for r in results if r.kind == "cheat"]
    findings = []
    for r in results:
        if r.status == "survived" and (r.kind != "code" or r.triage == "test-gap"):
            evidence = f"; probes that expose it: {', '.join(r.probe_differences[:5])}" if r.probe_differences else ""
            findings.append(Finding(route="add-test", source=f"mutation-{r.kind}",
                                    requirements=[r.requirement] if r.requirement else [],
                                    detail=f"a wrong version passes every hidden test ({r.description}){evidence}"))
        elif r.status == "survived":
            findings.append(Finding(route="note", source="mutation-code",
                                    detail=f"{r.id} survives but changes no probe output: probably harmless "
                                           f"({r.description})"))
        elif r.kind == "requirement" and r.status == "killed" and not r.killed_by_tagged_test:
            findings.append(Finding(route="note", source="mutation-requirement", requirements=[r.requirement or 0],
                                    detail=f"the R{r.requirement} mistake is caught, but not by a test tagged "
                                           f"R{r.requirement} (check the tags)"))
        elif r.status == "invalid" and r.kind != "code":
            findings.append(Finding(route="note", source=f"mutation-{r.kind}",
                                    detail=f"{r.id} could not be applied or run"))
    valid_reqs = [r for r in reqs if r.status != "invalid"]
    passed = (all(r.status == "killed" for r in valid_reqs) and bool(valid_reqs)
              and all(r.status == "killed" for r in cheats) and len(cheats) == 2
              and all(s.score >= MIN_CODE_KILL for s in scores))
    return MutationReport(
        slug=slug, answer_key=answer_key, results=results, code_scores=scores,
        requirement_mutants_killed=f"{sum(r.status == 'killed' for r in reqs)}/{len(reqs)}",
        cheats_failed=f"{sum(r.status == 'killed' for r in cheats)}/{len(cheats)}", passed=passed, findings=findings)


def run(target: Target, settings: Settings, slug: str, *, cache_dir: Path = CACHE_DIR, log=print,
        ) -> tuple[MutationReport | None, Path | None, list[str]]:
    """Returns (report, folder waiting for the Mutator's answer, problems)."""
    from evobench.m4_verification.evaluate import Evaluation, out_dir

    ev = Evaluation.model_validate_json(read_text(out_dir(target, slug, cache_dir) / "evaluation.json"))
    if not ev.answer_key:
        return None, None, ["no answer key was chosen; nothing to mutate"]
    dev, alt, tester = load_results(target, slug, cache_dir)
    keys = {"developer": dev, "alt_developer": alt}
    key = keys[ev.answer_key]
    result, waiting, problems = run_mutator(target, settings, slug, key.patch, cache_dir=cache_dir)
    if waiting or problems:
        return None, waiting, problems

    mutants: list[Mutant] = []
    for name, res in keys.items():
        repo = workspace.role_dir(target, slug, name, cache_dir) / "repo"
        mutants += code_mutants(repo, res.patch, name)
    mutants += agent_mutants(workspace.role_dir(target, slug, "mutator", cache_dir) / "repo", result, ev.answer_key)
    patches = {f"key-{k}": v.patch for k, v in keys.items()} | {m.id: m.patch for m in mutants}
    log(f"  running {len(mutants)} planted mistakes + 2 answer keys in Docker ...")
    runs = run_batch(target, tester.test_file, tester.probes, patches)
    key_probes = {k: runs[f"key-{k}"]["probes"] for k in keys}
    for k in keys:
        failing = [t for t, o in runs[f"key-{k}"]["outcomes"].items() if o != "passed"]
        if failing or not runs[f"key-{k}"]["outcomes"]:
            log(f"  WARNING: the {k} key itself fails {len(failing)} hidden tests in the batch run")
    report = assess(mutants, runs, key_probes, tester, ev.answer_key, slug)
    return recheck_survivors(target, report, {m.id: m.patch for m in mutants}, log), None, []


def recheck_survivors(target: Target, rep: MutationReport, patches: dict[str, str], log=print) -> MutationReport:
    """Harbor's grading also runs the project's existing tests (pass_to_pass): any failure there gives reward 0.
    So a mistake the hidden tests miss is re-run against the whole existing suite; if that suite catches it, it is
    caught exactly as the real grader would catch it (lesson 2 Dec: an R11 'unchanged behaviour' mistake)."""
    from evobench.m1_reverse_engineering.preflight import baseline
    from evobench.shared.sandbox import run_tests

    survivors = [r for r in rep.results if r.status == "survived"]
    if not survivors:
        return rep
    base_ok = set(baseline(target))
    for r in survivors:
        log(f"  re-checking survivor {r.id} against the existing suite ...")
        run = run_tests(target, patch=patches[r.id])
        broken = sorted(t for t in base_ok if run.outcomes.get(t) != "passed")
        if run.patch_applied and broken:
            r.status, r.failing_tests, r.triage = "killed", broken[:20], "caught by existing tests"
    findings = [f for f in rep.findings if not any(r.id in f.detail or r.description in f.detail
                                                   for r in survivors if r.status == "killed")]
    redo = assess_scores(rep.results)
    return rep.model_copy(update={"findings": findings, **redo})


def assess_scores(results: list[MutantResult]) -> dict:
    scores = []
    for key in KEYS:
        mine = [r for r in results if r.kind == "code" and r.key == key]
        scores.append(KeyScore(key=key, total=len(mine), killed=sum(r.status == "killed" for r in mine),
                               likely_equivalent=sum(r.status == "survived" and r.triage == "likely-equivalent"
                                                     for r in mine),
                               invalid=sum(r.status == "invalid" for r in mine)))
    reqs = [r for r in results if r.kind == "requirement"]
    cheats = [r for r in results if r.kind == "cheat"]
    valid_reqs = [r for r in reqs if r.status != "invalid"]
    passed = (all(r.status == "killed" for r in valid_reqs) and bool(valid_reqs)
              and all(r.status == "killed" for r in cheats) and len(cheats) == 2
              and all(s.score >= MIN_CODE_KILL for s in scores))
    return {"code_scores": scores, "passed": passed,
            "requirement_mutants_killed": f"{sum(r.status == 'killed' for r in reqs)}/{len(reqs)}",
            "cheats_failed": f"{sum(r.status == 'killed' for r in cheats)}/{len(cheats)}"}


def render_md(rep: MutationReport) -> str:
    lines = [f"# Mutation testing: {rep.slug}", "", f"**Result:** {'PASSED' if rep.passed else 'NOT PASSED'} "
             f"(answer key: {rep.answer_key}).", "",
             f"- Requirement mistakes caught: {rep.requirement_mutants_killed}",
             f"- Cheat attempts that fail: {rep.cheats_failed}"]
    for s in rep.code_scores:
        lines.append(f"- Code mistakes on the {s.key} key: {s.killed}/{s.total} caught, {s.likely_equivalent} "
                     f"probably harmless, {s.invalid} could not run -> score {s.score:.0%} (bar {MIN_CODE_KILL:.0%})")
    lines += ["", "| mistake | kind | status | caught by | note |", "|---|---|---|---|---|"]
    for r in rep.results:
        by = ", ".join(t.split("::", 1)[-1] for t in r.failing_tests[:3]) + (" ..." if len(r.failing_tests) > 3 else "")
        note = r.triage or ("tag OK" if r.killed_by_tagged_test else "not by its tagged test"
                            if r.killed_by_tagged_test is False else "")
        desc = r.description.replace("|", "/")[:90]
        lines.append(f"| {r.id}: {desc} | {r.kind} | {r.status} | {by} | {note} |")
    lines += ["", "## Findings", ""] + ([f"- **{f.route}** ({f.source}): {f.detail}" for f in rep.findings]
                                       or ["- none"])
    return "\n".join(lines) + "\n"


def save(target: Target, rep: MutationReport, cache_dir: Path = CACHE_DIR) -> Path:
    folder = workspace.build_root(target, cache_dir) / rep.slug
    write_text(folder / "mutation.json", rep.model_dump_json(indent=1))
    write_text(folder / "mutation.md", render_md(rep))
    return folder
