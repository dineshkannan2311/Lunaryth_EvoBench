"""Repair station: plain code decides WHO is at fault; a Repair agent fixes only that part.

Fault routing (the findings come from the Evaluator and from mutation testing):
  fix-wording      -> repair_wording: settle the point in instruction.md (requirement numbers kept)
  add-test         -> repair_tests: add a test for behaviour the text already requires
  repair-tests     -> repair_tests: fix or remove a test two independent correct keys both fail
  (after a wording fix the clarified requirements also get tests, in the same round)
  builder-mistake  -> no repair: the other, passing answer key is used
  note             -> no repair (reported only)

At most MAX_ROUNDS rounds per task. After that, if blocking findings remain, the task is discarded and the
reason is logged (DISCARDED.json). Making sound tests STRONGER (mutation testing found a gap) has its own
MAX_STRENGTHEN rounds and never discards a task: what stays open is listed in known-gaps.json. A repair that
invented a new rule is taken back by plain code (undo.py).

The Repair agent never sees an answer key; the test repairer never sees the
keys' outputs, only the work order (e.g. a probe input and its requirement).
"""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path

from pydantic import BaseModel, Field

from evobench.shared.agent_runner import AgentRecord, Attempt, ask_checked, load_prompt
from evobench.m3_forward_engineering import roles, workspace
from evobench.m4_verification.evaluate import Evaluation, Finding, text_hygiene
from evobench.m3_forward_engineering.station import script_cmd, instruction_for, specs_dir
from evobench.shared.config import CACHE_DIR, Settings
from evobench.m5_self_healing import undo
from evobench.shared import lookup, story
from evobench.shared.llm import client_for
from evobench.shared.target import Target
from evobench.shared.textio import read_text, write_text

MAX_ROUNDS = 2
MAX_STRENGTHEN = 2
BLOCKING = ("fix-wording", "add-test", "repair-tests")
_LEAK = re.compile(r"\btests?/|\btest_[a-z0-9_]+|\w+\.py:\d+|(?<![\w.])_[a-z]\w*")


class WorkOrder(BaseModel):
    number: int
    route: str
    requirements: list[int] = Field(default_factory=list)
    detail: str
    evidence: str = ""             # e.g. the probe's source code (inputs only, never a key's output)


class Change(BaseModel):
    order: int
    action: str


class Step(BaseModel):
    orders: list[WorkOrder] = Field(default_factory=list)
    status: str = "pending"        # pending | done | skipped
    changes: list[Change] = Field(default_factory=list)
    record: AgentRecord | None = None


class Round(BaseModel):
    number: int
    planned_from: str              # sha256 of the evaluation + mutation reports used
    wording: Step
    tests: Step
    kind: str = "fix"              # fix | strengthen (only mutation gaps: the task itself is sound)

    @property
    def complete(self) -> bool:
        return self.wording.status != "pending" and self.tests.status != "pending"


class History(BaseModel):
    slug: str
    rounds: list[Round] = Field(default_factory=list)
    undone: list[dict] = Field(default_factory=list)   # repairs taken back by undo.py


def _task_dir(target: Target, slug: str, cache_dir: Path) -> Path:
    return workspace.build_root(target, cache_dir) / slug


def load_history(target: Target, slug: str, cache_dir: Path = CACHE_DIR) -> History:
    path = _task_dir(target, slug, cache_dir) / "repair-history.json"
    return History.model_validate_json(read_text(path)) if path.exists() else History(slug=slug)


def _save_history(target: Target, h: History, cache_dir: Path) -> None:
    write_text(_task_dir(target, h.slug, cache_dir) / "repair-history.json", h.model_dump_json(indent=1))


# ---------------------------------------------------------------- planning (plain code)

def probe_source(probes: str, name: str) -> str:
    try:
        tree = ast.parse(probes)
    except SyntaxError:
        return ""
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == name:
            return ast.get_source_segment(probes, node) or ""
    return ""


def _strip_outputs(detail: str) -> str:
    """Work orders for the test repairer must not reveal what an answer key returned."""
    return re.sub(r"\(developer: .*\)$", "(the two independent answer keys behave differently here)", detail)


def plan(findings: list[Finding], probes: str) -> tuple[list[WorkOrder], list[WorkOrder]]:
    wording, tests = [], []
    # Lesson (2 Dec): one wording order per failing test gave 19 orders for one task; the AI answered 4 and was
    # rejected 3 times. Test findings about the same requirements are ONE point to settle: group them.
    grouped: dict[tuple[int, ...], list[str]] = {}
    for f in findings:
        if f.route == "fix-wording" and f.source == "tests":
            name = f.detail.split(" ", 1)[0].rsplit("::", 1)[-1]
            grouped.setdefault(tuple(f.requirements), []).append(name)
    for reqs, names in grouped.items():
        wording.append(WorkOrder(number=len(wording) + 1, route="fix-wording", requirements=list(reqs),
                                 detail=f"the two independent answer keys understood these requirements differently "
                                        f"({len(names)} checks disagree); state the behaviour exactly"))
    for f in findings:
        if f.route == "fix-wording" and f.source == "tests":
            continue
        if f.route == "fix-wording":
            wording.append(WorkOrder(number=len(wording) + 1, route=f.route, requirements=f.requirements,
                                     detail=_strip_outputs(f.detail)))
        elif f.route in ("add-test", "repair-tests"):
            evidence = ""
            if f.source == "probe" or "probes that expose it" in f.detail:
                names = re.findall(r"\bprobe_\w+", f.detail)
                evidence = "\n\n".join(s for s in (probe_source(probes, n) for n in names[:3]) if s)
            tests.append(WorkOrder(number=len(tests) + 1, route=f.route, requirements=f.requirements,
                                   detail=_strip_outputs(f.detail), evidence=evidence))
    return wording, tests


def _with_clarifications(orders: list[WorkOrder], wording: Step) -> list[WorkOrder]:
    """The test repairer must know WHAT the wording fix decided, not only which requirements changed."""
    if wording.status != "done" or not wording.changes:
        return orders
    said = "; ".join(f"({c.order}) {c.action}" for c in wording.changes)
    return [o.model_copy(update={"detail": f"{o.detail}. What the text now states: {said}"})
            if o.detail.startswith("the task text was clarified") else o for o in orders]


def split_known_limits(findings: list[Finding], rounds_done: int) -> tuple[list[Finding], list[Finding]]:
    """Known-limits rule (Gayu, 2 Dec 2026): after at least one repair round, the Tester's remaining unclear
    points no longer block. The Tester leaves such points UNTESTED, so they cannot make grading unfair; they are
    reported openly on the proof sheet instead. Anything that affects scoring (a failing or useless test, a
    surviving mistake, keys disagreeing on a probe) still blocks."""
    if rounds_done < 1:
        return findings, []
    limits = [f for f in findings if f.route == "fix-wording" and f.source == "tester"]
    return [f for f in findings if f not in limits], limits


def _save_known_limits(target: Target, slug: str, limits: list[Finding], cache_dir: Path) -> None:
    path = _task_dir(target, slug, cache_dir) / "known-limits.json"
    if limits:
        write_text(path, json.dumps([f.model_dump() for f in limits], indent=1))
    elif path.exists():
        path.unlink()


def only_strengthening(findings: list[Finding]) -> bool:
    """True when nothing is wrong with the task; its tests only miss mistakes that mutation testing planted."""
    blocking = [f for f in findings if f.route in BLOCKING]
    return bool(blocking) and all(f.route == "add-test" and f.source.startswith("mutation-") for f in blocking)


def _take_back(target: Target, slug: str, history: History, findings: list[Finding], tester: roles.TesterResult,
               cache_dir: Path) -> str:
    """Undoes what the last round invented (see undo.py). Returns what was done, or ""."""
    failing = undo.failing_with_both(findings)
    n = history.rounds[-1].number if history.rounds else 0
    tester_dir = workspace.role_dir(target, slug, "tester", cache_dir)
    before = tester_dir / f"result.r{n}-before.json"
    if not failing or not n or not before.exists():
        return ""
    old = roles.TesterResult.model_validate_json(read_text(before))
    spec = specs_dir(target, cache_dir) / slug
    text, old_file = instruction_for(target, slug, cache_dir), spec / f"instruction.r{n}-before.md"
    old_text = read_text(old_file) if old_file.exists() else text
    got = undo.take_back(failing, tester.test_file, old.test_file, text, old_text, tester.coverage)
    if got is None:
        return ""
    tests, new_text, names, reqs = got
    known = [a for a in old.ambiguities if set(a.requirements) & reqs and a not in tester.ambiguities]
    open_points = [*tester.ambiguities, *known]
    problems, coverage, tags = roles.check_tests(tests, tester.probes, open_points,
                                                 len(roles.requirements_of(new_text)), target,
                                                 roles.unchanged_requirements(new_text))
    if problems:
        return ""                       # not a clean undo: the normal repair rules decide
    write_text(tester_dir / f"result.undo{n}-before.json", tester.model_dump_json(indent=1))
    if new_text != text:
        write_text(spec / f"instruction.undo{n}-before.md", text)
        write_text(spec / "instruction.md", new_text)
    workspace.save_result(tester_dir, tester.model_copy(update={
        "test_file": tests, "ambiguities": open_points, "coverage": coverage, "probe_tags": tags}))
    history.undone.append({"round": n, "tests": sorted(names), "requirements": sorted(reqs),
                           "why": "tests of this round failed with both independent answer keys"})
    _save_history(target, history, cache_dir)
    return f"round {n} had added rules that neither answer follows: took back {len(names)} test(s)" + (
        f" and the old text of requirement(s) {', '.join(map(str, sorted(reqs)))}" if reqs else "")


def _orders_text(orders: list[WorkOrder]) -> str:
    out = []
    for o in orders:
        reqs = f" (R{', R'.join(map(str, o.requirements))})" if o.requirements else ""
        text = f"{o.number}. [{o.route}]{reqs} {o.detail}"
        if o.evidence:
            text += ("\n   Input that shows it (a probe; it returns what the feature does):\n"
                     f"```python\n{o.evidence}\n```")
        out.append(text)
    return "\n".join(out) or "(none)"


# ---------------------------------------------------------------- checks (plain code)

def check_wording(old: str, new: str, orders: list[WorkOrder], changes: list[Change]) -> list[str]:
    problems = []
    if old.strip() == new.strip():
        problems.append("the text is unchanged")
    if old.splitlines()[0].strip() != new.splitlines()[0].strip():
        problems.append("keep the same title line")
    old_reqs, new_reqs = roles.requirements_of(old), roles.requirements_of(new)
    if len(new_reqs) < len(old_reqs):
        problems.append(f"requirements were removed ({len(old_reqs)} -> {len(new_reqs)}); keep every number")
    if len(new_reqs) > 20:
        problems.append("more than 20 requirements; settle points inside existing requirements where possible")
    body = new.split("## What to build", 1)[-1].split("\n## ", 1)[0]
    numbers = [int(m) for m in re.findall(r"^(\d+)\.\s", body, re.MULTILINE)]
    if numbers != list(range(1, len(numbers) + 1)):
        problems.append("the numbered requirements must run 1, 2, 3, ... without gaps")
    for section in ("## What to build", "## Examples"):
        if section in old and section not in new:
            problems.append(f"the section '{section}' is missing")
    leaks = sorted({m.group(0) for m in _LEAK.finditer(new.split("## Examples", 1)[0])} -
                   {m.group(0) for m in _LEAK.finditer(old.split("## Examples", 1)[0])})
    if leaks:
        problems.append(f"do not mention tests, file:line or private names: {', '.join(leaks[:5])}")
    done = {c.order for c in changes}
    missing = [o.number for o in orders if o.number not in done]
    if missing:
        problems.append(f"changes.json has no entry for point(s) {missing}")
    problems += text_hygiene(new)
    return problems


def _test_names(src: str) -> set[str]:
    try:
        return {n for n, _ in roles._test_functions(ast.parse(src))}
    except SyntaxError:
        return set()


def check_test_repair(old_tests: str, new_tests: str, probes: str, ambiguities: list[roles.Ambiguity],
                      instruction: str, orders: list[WorkOrder], changes: list[Change], target: Target,
                      ) -> tuple[list[str], dict, dict]:
    n = len(roles.requirements_of(instruction))
    problems, coverage, tags = roles.check_tests(new_tests, probes, ambiguities, n, target,
                                                roles.unchanged_requirements(instruction))
    removed = _test_names(old_tests) - _test_names(new_tests)
    allowed = " ".join(o.detail for o in orders if o.route == "repair-tests")
    wrongly = sorted(t for t in removed if t.split("::")[-1] not in allowed)
    if wrongly:
        problems.append(f"tests removed without a work order: {', '.join(wrongly[:5])}")
    # Lesson (2 Dec): the repairer wrote "Removed test_x" in changes.json but left test_x unchanged, three rounds
    # in a row. A test named by a repair-tests order must really be removed or changed.
    old_src, new_src = _test_sources(old_tests), _test_sources(new_tests)
    for o in orders:
        if o.route != "repair-tests":
            continue
        for name, src in old_src.items():
            short = name.split("::")[-1]
            if re.search(rf"(?<![\w]){re.escape(short)}(?![\w])", o.detail) and new_src.get(name) == src:
                problems.append(f"work order {o.number}: {short} is still in the file, unchanged; remove it or fix "
                                "it (changes.json must describe what the file really does)")
    done = {c.order for c in changes}
    missing = [o.number for o in orders if o.number not in done]
    if missing:
        problems.append(f"changes.json has no entry for work order(s) {missing}")
    return problems, coverage, tags


def _test_sources(src: str) -> dict[str, str]:
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return {}
    return {n: ast.get_source_segment(src, node) or "" for n, node in roles._test_functions(tree)}


def _changes(path: Path) -> list[Change]:
    data = json.loads(read_text(path)) if path.exists() else []
    if not isinstance(data, list):
        raise ValueError("changes.json must be a JSON list of {\"order\": n, \"action\": \"...\"}")
    return [Change.model_validate(x) for x in data]


# ---------------------------------------------------------------- briefs

def _how(folder: Path, role: str, target: Target) -> str:
    check = f"    {script_cmd('check_build.py')} \"{folder}\""
    if role == "repair_wording":
        return f"""# How to work (workspace mode)

Your folder is `{folder}`; work only inside it and do not open any other folder under `.cache/build`.
`out/instruction.md` holds the CURRENT text: edit it in place. Then write `out/changes.json`, a JSON list with
one entry per point: `[{{"order": 1, "action": "what you stated and where"}}]`. `repo/` holds the unchanged
project, if you need to check its current behaviour. Check your work; it must print OK:
{check}"""
    return f"""# How to work (workspace mode)

Your folder is `{folder}`; work only inside it and do not open any other folder under `.cache/build`.
`out/{target.feature_test_file}` holds the CURRENT tests: edit it in place. `out/probes.py` is for reading only.
Write `out/ambiguities.json` (points still unclear) and `out/changes.json`, a JSON list with one entry per work
order: `[{{"order": 1, "action": "added test_x for R4" }}]`. `repo/` holds the UNCHANGED project.
Run your tests against the unchanged project (every test must fail there, no errors of another kind):
    {script_cmd('sandbox_run.py')} "{folder}" --feature
Check your work; it must print OK:
{check}"""


def _brief(role: str, target: Target, instruction: str, orders: list[WorkOrder], how: str) -> str:
    return load_prompt(role).format(project=target.name, repository=target.repository, commit=target.base_commit,
                                    n=len(roles.requirements_of(instruction)), orders=_orders_text(orders),
                                    how=how, instruction=instruction.strip())


# ---------------------------------------------------------------- api mode answers

class WordingAnswer(BaseModel):
    instruction: str
    changes: list[Change]


class TestsRepairAnswer(BaseModel):
    test_file: str
    ambiguities: list[roles.Ambiguity] = Field(default_factory=list)
    changes: list[Change]


WORDING_FORMAT = """# Answer format

Answer with JSON only: {"instruction": "the full new instruction.md", "changes": [{"order": 1, "action": "..."}]}"""

TESTS_FORMAT = """# Answer format

Answer with JSON only: {"test_file": "the full new test file",
 "ambiguities": [{"requirements": [3], "question": "..."}],
 "changes": [{"order": 1, "action": "..."}]}"""


# ---------------------------------------------------------------- the station

class RepairOutcome(BaseModel):
    slug: str
    round: int = 0
    status: str                    # nothing-to-do | waiting | rejected | round-done | discarded | stale
    waiting: str = ""
    problems: list[str] = Field(default_factory=list)
    message: str = ""


def _reports(target: Target, slug: str, cache_dir: Path) -> tuple[list[Finding], str]:
    folder = _task_dir(target, slug, cache_dir)
    texts, findings = [], []
    ev_path = folder / "evaluation.json"
    if ev_path.exists():
        text = read_text(ev_path)
        texts.append(text)
        findings += Evaluation.model_validate_json(text).findings
    mut_path = folder / "mutation.json"
    if mut_path.exists():
        text = read_text(mut_path)
        texts.append(text)
        findings += [Finding.model_validate(f) for f in json.loads(text).get("findings", [])]
    return findings, workspace.sha256("\n".join(texts))


def _prepare(target: Target, slug: str, role: str, instruction: str, orders: list[WorkOrder], rnd: int,
             cache_dir: Path, prefill: dict[str, str]) -> Path:
    folder = workspace.role_dir(target, slug, role, cache_dir)
    if folder.exists() and (not (folder / "role.json").exists() or workspace.load_info(folder).round != rnd):
        workspace._remove_tree(folder)          # a new round starts from a clean folder
    first = not folder.exists()
    text = _brief(role, target, instruction, orders, _how(folder, role, target))
    folder = workspace.prepare(target, slug, role, text, {"instruction.md": instruction}, ["both answer keys"],
                               cache_dir=cache_dir)
    info = workspace.load_info(folder)
    if info.round != rnd:
        write_text(folder / "role.json", info.model_copy(update={"round": rnd}).model_dump_json(indent=1))
    if first:
        for name, content in prefill.items():
            write_text(folder / "out" / name, content)
    return folder


def _saved_record(folder: Path, choice) -> AgentRecord:
    """The real record of the repair call (tries, cached, reused), saved next to its answer. Before 3 Dec a
    made-up one-try record was stored here; a hand-made answer (manual mode) still gets that simple record."""
    path = folder / "out" / "record.json"
    if path.exists():
        return AgentRecord.model_validate_json(read_text(path))
    return AgentRecord(agent="repair", provider=choice.provider, model=choice.model, accepted=True,
                       attempts=[Attempt(number=1)])


def max_rounds(target: Target, slug: str, cache_dir: Path = CACHE_DIR) -> int:
    """MAX_ROUNDS, plus the extra rounds a person approved for this one task in EXTRA-ROUNDS.json
    ({"extra": 1, "approved": "...", "reason": "..."}). The exception is a visible file, never a silent change."""
    path = _task_dir(target, slug, cache_dir) / "EXTRA-ROUNDS.json"
    return MAX_ROUNDS + (int(json.loads(read_text(path)).get("extra", 0)) if path.exists() else 0)


def run(target: Target, settings: Settings, slug: str, *, cache_dir: Path = CACHE_DIR) -> RepairOutcome:
    if (_task_dir(target, slug, cache_dir) / "DISCARDED.json").exists():
        return RepairOutcome(slug=slug, status="discarded", message="the task was discarded earlier")
    history = load_history(target, slug, cache_dir)
    findings, planned_from = _reports(target, slug, cache_dir)
    tester_res = roles.TesterResult.model_validate_json(
        read_text(workspace.role_dir(target, slug, "tester", cache_dir) / "result.json"))
    current = history.rounds[-1] if history.rounds and not history.rounds[-1].complete else None

    if current is None:
        if history.rounds and history.rounds[-1].planned_from == planned_from:
            return RepairOutcome(slug=slug, round=len(history.rounds), status="stale",
                                 message="run `evobench evaluate` and `evobench mutate` again before the next round")
        taken = _take_back(target, slug, history, findings, tester_res, cache_dir)
        if taken:
            story.tell("decide", f"M5 repair: {taken}", task=slug)
            return RepairOutcome(slug=slug, round=len(history.rounds), status="round-done",
                                 message=taken + "; re-check now: `evobench evaluate` then `evobench mutate`")
        findings, limits = split_known_limits(findings, rounds_done=len(history.rounds))
        _save_known_limits(target, slug, limits, cache_dir)
        wording, tests = plan(findings, tester_res.probes)
        if not wording and not tests:
            note = f"; {len(limits)} known limit(s) listed in known-limits.json" if limits else ""
            story.tell("decide", "M5 repair: nothing blocks this task any more", task=slug,
                       more=f"{len(limits)} known limit(s) are listed for the proof sheet" if limits else "")
            return RepairOutcome(slug=slug, round=len(history.rounds), status="nothing-to-do",
                                 message="no blocking findings" + note, problems=[f.detail for f in limits])
        kind = "strengthen" if only_strengthening(findings) else "fix"
        used = sum(r.kind == kind for r in history.rounds)
        if kind == "strengthen" and used >= MAX_STRENGTHEN:
            gaps = [f.detail for f in findings if f.route in BLOCKING]
            write_text(_task_dir(target, slug, cache_dir) / "known-gaps.json", json.dumps(gaps, indent=1))
            story.tell("decide", "M5 repair: nothing blocks this task any more", task=slug,
                       more=f"{len(gaps)} planted mistake(s) its tests still miss are listed openly")
            return RepairOutcome(slug=slug, round=len(history.rounds), status="nothing-to-do", problems=gaps,
                                 message=f"the task is sound; {len(gaps)} known gap(s) listed in known-gaps.json")
        if kind == "fix" and used >= max_rounds(target, slug, cache_dir):
            reasons = [f"{f.route}: {f.detail}" for f in findings if f.route in BLOCKING]
            story.tell("problem", f"M5 repair: still blocked after {len(history.rounds)} repair rounds, so the task is "
                                  "thrown away (the reasons are kept)", task=slug, more="\n".join(reasons[:8]))
            write_text(_task_dir(target, slug, cache_dir) / "DISCARDED.json",
                       json.dumps({"slug": slug, "after_rounds": len(history.rounds), "reasons": reasons}, indent=1))
            return RepairOutcome(slug=slug, status="discarded", problems=reasons,
                                 message=f"still blocked after {MAX_ROUNDS} repair rounds: discarded")
        current = Round(number=len(history.rounds) + 1, planned_from=planned_from,
                        wording=Step(orders=wording, status="pending" if wording else "skipped"),
                        tests=Step(orders=tests, status="pending"), kind=kind)
        history.rounds.append(current)
        _save_history(target, history, cache_dir)

    rnd = current.number
    spec_folder = specs_dir(target, cache_dir) / slug
    story.tell("step", f"M5 repair, round {rnd}: fix the part at fault, never the answer code", task=slug)
    story.tell("found", f"{len(current.wording.orders)} point(s) for the task text, {len(current.tests.orders)} for "
                        "the tests", task=slug, more=_orders_text(current.wording.orders + current.tests.orders))
    instruction = instruction_for(target, slug, cache_dir)

    # step 1: wording
    if current.wording.status == "pending":
        choice = settings.for_agent("repair")
        folder = _prepare(target, slug, "repair_wording", instruction, current.wording.orders, rnd, cache_dir,
                          {"instruction.md": instruction})
        if choice.provider != "manual" and not (folder / "out" / "changes.json").exists():
            orders = current.wording.orders
            story.tell("doing", "repair (wording): making the task text precise where it was unclear; the meaning "
                                "stays the same", task=slug)
            client = client_for(settings, "repair")
            prompt = (_brief("repair_wording", target, instruction, orders, WORDING_FORMAT)
                      + (f"\n(Repair round {rnd}.)\n" if rnd > 1 else ""))
            prompt += lookup.research(client, agent="repair", prompt=prompt, root=folder / "repo", target=target,
                                      task=slug, save=folder / "out" / "lookups.json")
            got = ask_checked(client, agent="repair",
                              system="You make task texts precise without changing their meaning.",
                              prompt=prompt,
                              schema=WordingAnswer,
                              check=lambda a: check_wording(instruction, a.instruction, orders, a.changes))
            write_text(folder / "out" / "instruction.md", got.value.instruction)
            write_text(folder / "out" / "changes.json", json.dumps([c.model_dump() for c in got.value.changes]))
            write_text(folder / "out" / "record.json", got.record.model_dump_json(indent=1))
        if not (folder / "out" / "changes.json").exists():
            return RepairOutcome(slug=slug, round=rnd, status="waiting", waiting=str(folder / "BRIEF.md"))
        new = read_text(folder / "out" / "instruction.md")
        try:
            changes = _changes(folder / "out" / "changes.json")
            problems = check_wording(instruction, new, current.wording.orders, changes)
        except Exception as err:  # report, do not crash
            problems = [f"changes.json: {err}"]
        if problems:
            if choice.provider == "manual" and workspace.send_back(folder, "changes.json", problems):  # try again
                return RepairOutcome(slug=slug, round=rnd, status="waiting", waiting=str(folder / "BRIEF.md"),
                                     problems=problems)
            return RepairOutcome(slug=slug, round=rnd, status="rejected", problems=problems)
        write_text(spec_folder / f"instruction.r{rnd}-before.md", instruction)
        write_text(spec_folder / "instruction.md", new)
        rec = _saved_record(folder, choice)
        current.wording = current.wording.model_copy(update={"status": "done", "changes": changes, "record": rec})
        story.tell("decide", f"task text updated ({len(changes)} change(s)); the old text is kept as "
                             f"instruction.r{rnd}-before.md", task=slug,
                   more="\n".join(f"point {c.order}: {c.action}" for c in changes))
        old_reqs, new_reqs = roles.requirements_of(instruction), roles.requirements_of(new)
        touched = [i + 1 for i, r in enumerate(new_reqs) if i >= len(old_reqs) or old_reqs[i] != r]
        if touched:
            n = len(current.tests.orders)
            current.tests.orders.append(WorkOrder(
                number=n + 1, route="add-test", requirements=touched,
                detail="the task text was clarified in these requirements; add tests for the newly stated "
                       "behaviour (and adjust any existing test the new wording contradicts)"))
        _save_history(target, history, cache_dir)
        instruction = new

    # step 2: tests
    if current.tests.status == "pending":
        choice = settings.for_agent("repair")
        test_orders = _with_clarifications(current.tests.orders, current.wording)
        folder = _prepare(target, slug, "repair_tests", instruction, test_orders, rnd, cache_dir,
                          {target.feature_test_file: tester_res.test_file, "probes.py": tester_res.probes})
        if choice.provider != "manual" and not (folder / "out" / "changes.json").exists():
            orders, text = test_orders, instruction
            how = TESTS_FORMAT + f"\n\n# Current tests\n\n```python\n{tester_res.test_file}\n```"

            def _check(a: TestsRepairAnswer) -> list[str]:
                return check_test_repair(tester_res.test_file, a.test_file, tester_res.probes, a.ambiguities,
                                         text, orders, a.changes, target)[0]

            story.tell("doing", "repair (tests): fixing the tests from the evidence; the repairer never sees the "
                                "answer code", task=slug)
            client = client_for(settings, "repair")
            prompt = (_brief("repair_tests", target, instruction, orders, how)
                      + (f"\n(Repair round {rnd}.)\n" if rnd > 1 else ""))
            # Lesson (3 Dec, first real run): the repairer asked to run the hidden tests, but its project copy did
            # not have them. It may see them (it repairs them), so they are put in its copy; run against the
            # unchanged project they show HOW each test fails (input feeding, output capture), never an answer key.
            write_text(folder / "repo" / target.feature_path, tester_res.test_file)
            prompt += lookup.research(client, agent="repair", prompt=prompt, root=folder / "repo", target=target,
                                      task=slug, save=folder / "out" / "lookups.json")
            got = ask_checked(client, agent="repair",
                              system="You write precise, specification-based tests.",
                              prompt=prompt,
                              schema=TestsRepairAnswer, check=_check)
            write_text(folder / "out" / target.feature_test_file, got.value.test_file)
            write_text(folder / "out" / "ambiguities.json",
                       json.dumps([a.model_dump() for a in got.value.ambiguities]))
            write_text(folder / "out" / "changes.json", json.dumps([c.model_dump() for c in got.value.changes]))
            write_text(folder / "out" / "record.json", got.record.model_dump_json(indent=1))
        if not (folder / "out" / "changes.json").exists():
            return RepairOutcome(slug=slug, round=rnd, status="waiting", waiting=str(folder / "BRIEF.md"))
        out = folder / "out"
        try:
            changes = _changes(out / "changes.json")
            ambiguities = roles.parse_ambiguities(read_text(out / "ambiguities.json")) \
                if (out / "ambiguities.json").exists() else []
            new_tests = read_text(out / target.feature_test_file)
            problems, coverage, tags = check_test_repair(tester_res.test_file, new_tests, tester_res.probes,
                                                         ambiguities, instruction, test_orders, changes, target)
        except Exception as err:  # report, do not crash
            problems = [str(err)]
        if problems and choice.provider == "manual" and workspace.send_back(folder, "changes.json", problems):
            story.tell("problem", "the repaired tests did not pass the plain-code checks; sent back to the same "
                                  "helper with the problems listed", task=slug, more="\n".join(problems[:8]))
            return RepairOutcome(slug=slug, round=rnd, status="waiting", waiting=str(folder / "BRIEF.md"),
                                 problems=problems)
        if problems:
            story.tell("problem", "the repaired tests did not pass the plain-code checks", task=slug,
                       more="\n".join(problems[:8]))
            return RepairOutcome(slug=slug, round=rnd, status="rejected", problems=problems)
        tester_dir = workspace.role_dir(target, slug, "tester", cache_dir)
        write_text(tester_dir / f"result.r{rnd}-before.json", tester_res.model_dump_json(indent=1))
        updated = tester_res.model_copy(update={"test_file": new_tests, "ambiguities": ambiguities,
                                                "coverage": coverage, "probe_tags": tags})
        workspace.save_result(tester_dir, updated)
        current.tests = current.tests.model_copy(update={"status": "done", "changes": changes,
                                                         "record": _saved_record(folder, choice)})
        story.tell("decide", f"tests updated ({len(changes)} change(s)); next: check again", task=slug,
                   more="\n".join(f"point {c.order}: {c.action}" for c in changes))
        _save_history(target, history, cache_dir)
    return RepairOutcome(slug=slug, round=rnd, status="round-done",
                         message="re-check now: `evobench evaluate` then `evobench mutate`, then `evobench repair` "
                                 "again if findings remain")
