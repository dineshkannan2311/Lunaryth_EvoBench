"""Fairness Check: outside AI "students" solve a finished task from its text alone; plain code compares them with us.

Each student (config: fairness_students) gets what a solver gets: the packed task's instruction.md and the original
project code. No tests, no answer key. Its code only ever runs in an offline Docker container.

  1. score      the task's own tests and the official rule (an old test broken = 0, else the share of new tests)
  2. compare    the Tester's probes (the same inputs) through our answer key and every student's answer
  3. classify   >= 2 students agree with each other but not with us -> "unclear-text" (or our answer is wrong)
                a student passes every test but behaves differently  -> "missing-test"
                several differ from us, each in its own way          -> "left-open" (the text does not say; harmless)
                every student fails the same new test                -> "check-test"

Honest limits: a student answers in one go and cannot run code, so its solve rate is lower than that of a full coding
agent; with two students "unclear-text" needs both to agree. Nothing here changes a task: findings are reported.
"""

from __future__ import annotations

import contextlib
import json
import re
import shutil
from pathlib import Path

from pydantic import BaseModel, Field

from evobench.m1_reverse_engineering.source import checkout, git_snapshot
from evobench.m3_forward_engineering import roles, station, workspace
from evobench.m4_verification.evaluate import run_probes, vendor
from evobench.shared.agent_runner import AgentRejectedError, ask_checked, load_prompt
from evobench.shared.config import CACHE_DIR, PROJECT_ROOT, ModelChoice
from evobench.shared.llm import make_client, prices
from evobench.shared.parallel import together
from evobench.shared.sandbox import run_tests
from evobench.shared.target import Target, code_dir
from evobench.shared.textio import read_text, write_text

EVIDENCE = PROJECT_ROOT / "evidence" / "fairness"
OUTPUT_GUESS = 12_000            # tokens of one answer, thinking included (only for the estimate)


class Student(BaseModel):
    model: str
    company: str
    answered: bool = False                 # False: no answer passed the format checks (counts as not solved)
    tries: int = 0
    problems: list[str] = Field(default_factory=list)
    reward: float = 0.0
    new_passed: int = 0
    new_total: int = 0
    failed_new: list[str] = Field(default_factory=list)
    broken_old: list[str] = Field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    usd: float | None = None

    @property
    def solved(self) -> bool:
        return self.reward == 1.0


class Report(BaseModel):
    task: str
    students: list[Student]
    solve_rate: str
    difficulty: str
    probes_compared: int = 0
    fairness: float | None = None          # share of compared inputs where students do not agree against us
    findings: list[dict] = Field(default_factory=list)


# ---------------------------------------------------------------- rules (pure functions)

def grade(f2p: list[str], p2p: list[str], outcomes: dict[str, str]) -> tuple[float, list[str], list[str]]:
    """The official rule of tests/grade.py: (reward, failed new tests, broken old tests)."""
    broken = [t for t in p2p if outcomes.get(t) != "passed"]
    failed = [t for t in f2p if outcomes.get(t) != "passed"]
    reward = 0.0 if broken or not f2p else round(1 - len(failed) / len(f2p), 4)
    return reward, failed, broken


def difficulty(students: list[Student]) -> str:
    solved = sum(s.solved for s in students)
    return "easy" if solved == len(students) else "hard" if solved == 0 else "medium"


def stable(rounds: list[dict]) -> dict[str, str]:
    """Probe name -> result as text, only for probes that gave the same result in every round."""
    texts = [{k: json.dumps(v, sort_keys=True) for k, v in r.items()} for r in rounds]
    return {k: v for k, v in texts[0].items() if all(t.get(k) == v for t in texts[1:])}


def compare(students: list[Student], key: dict[str, str], answers: dict[str, dict[str, str]],
            tags: dict[str, list[int]]) -> tuple[int, float | None, list[dict]]:
    """(inputs compared, fairness score, findings). answers: student model -> its stable probe results."""
    present = [s for s in students if s.model in answers]
    findings, compared, unclear = [], 0, 0
    for probe, ours in sorted(key.items()):
        reqs = [r for r in tags.get(probe, []) if r]
        theirs = {s.model: answers[s.model][probe] for s in present if probe in answers[s.model]}
        if not theirs or not reqs:          # R0 probes: the text does not claim to settle them
            continue
        compared += 1
        different = {m: v for m, v in theirs.items() if v != ours}
        agree = next((v for v in different.values() if list(different.values()).count(v) >= 2), None)
        if agree is not None:
            unclear += 1
            findings.append({"kind": "unclear-text", "requirements": reqs, "probe": probe, "ours": ours[:300],
                             "students": agree[:300], "who": sorted(m for m, v in different.items() if v == agree)})
        else:
            who = sorted(s.model for s in present if s.solved and s.model in different)
            if who:
                kind = "left-open" if len(different) >= 2 else "missing-test"
                findings.append({"kind": kind, "requirements": reqs, "probe": probe, "ours": ours[:300],
                                 "students": different[who[0]][:300], "who": who})
    if len(present) >= 2:
        for test in sorted(set.intersection(*(set(s.failed_new) for s in present))):
            findings.append({"kind": "check-test", "test": test, "who": sorted(s.model for s in present)})
    score = round(1 - unclear / compared, 3) if compared and len(present) >= 2 else None
    return compared, score, findings


# ---------------------------------------------------------------- one student

def prompt_for(target: Target, instruction: str, repo: Path) -> str:
    graph, plan = station._graph_plan(target, instruction, [])
    return load_prompt("student").format(
        project=target.name, repository=target.repository, commit=target.base_commit, source_dir=code_dir(repo) or ".",
        how=station._how_api("developer", repo, [], target, graph, plan).strip(), instruction=instruction.strip())


def estimate_usd(choice: ModelChoice, prompt: str) -> float | None:
    """One answer at the list price; a refused answer is asked again, so a run can cost up to 3 times this."""
    return prices.cost(choice.model, len(prompt) // 4, OUTPUT_GUESS)


def solve(target: Target, choice: ModelChoice, prompt: str, source: Path, folder: Path) -> tuple[str | None, Student]:
    """Asks one student; returns (its patch or None, its record). Only the answer's FORMAT is checked here."""
    repo = folder / "repo"
    if repo.exists():
        workspace._remove_tree(repo)
    shutil.copytree(source, repo, symlinks=True)
    station._reset(repo, target)
    holder: dict[str, str] = {}

    def check(ans: station.EditsAnswer) -> list[str]:
        station._reset(repo, target)
        problems = station.apply_edits(repo, ans)
        holder["patch"] = workspace.diff(repo)
        return problems + roles.check_patch(holder["patch"], repo, target)

    out = Student(model=choice.model, company=vendor(choice.provider, choice.model))
    patch = None
    client, used = make_client(choice, agent="student"), [0, 0]
    ask = client.complete

    def counted(*args, **kw):       # every paid answer counts, also one thrown away because it was not valid JSON
        res = ask(*args, **kw)
        used[0] += res.input_tokens or 0
        used[1] += res.output_tokens or 0
        return res

    client.complete = counted
    try:
        got = ask_checked(client, agent="student", prompt=prompt, check=check,
                          system="You write precise, minimal code changes.", schema=station.EditsAnswer)
        record, patch, out.answered = got.record, holder["patch"], True
    except AgentRejectedError as err:
        record = err.record
        out.problems = record.attempts[-1].problems[:5]
    finally:
        with contextlib.suppress(OSError):      # a clean-up problem must never lose an answer that was paid for
            workspace._remove_tree(repo)
    out.tries = len(record.attempts)
    out.input_tokens = used[0] or sum(a.input_tokens for a in record.attempts)       # 0 = a saved answer was reused
    out.output_tokens = used[1] or sum(a.output_tokens for a in record.attempts)
    out.usd = prices.cost(choice.model, out.input_tokens, out.output_tokens)
    return patch, out


# ---------------------------------------------------------------- one task

def _tester(target: Target, slug: str, cache_dir: Path) -> roles.TesterResult | None:
    path = workspace.role_dir(target, slug, "tester", cache_dir) / "result.json"
    return roles.TesterResult.model_validate_json(read_text(path)) if path.exists() else None


def check_task(target: Target, students: list[ModelChoice], task: Path, *, cache_dir: Path = CACHE_DIR,
               evidence: Path = EVIDENCE, log=print) -> Report:
    instruction, tests = read_text(task / "instruction.md"), task / "tests"
    f2p, p2p = (json.loads(read_text(tests / f"{n}.json")) for n in ("fail_to_pass", "pass_to_pass"))
    feature = read_text(tests / target.feature_test_file)
    source = git_snapshot(target, cache_dir=cache_dir)[0] if target.local_path else checkout(target)
    prompt = prompt_for(target, instruction, source)
    work = cache_dir / "students" / f"{target.name}-{target.base_commit[:12]}" / task.name

    def job(c: ModelChoice):
        return solve(target, c, prompt, source, work / re.sub(r"[^a-z0-9.]+", "-", c.model.lower()))

    log(f"  {len(students)} students are solving it ...")
    solved = [get() for get in together([lambda c=c: job(c) for c in students])]
    earlier, last = {}, evidence / task.name / "report.json"
    if last.exists():
        earlier = {s.model: s for s in Report.model_validate_json(read_text(last)).students}
    for _, s in solved:
        was = earlier.get(s.model)
        if was and (was.usd or 0) > (s.usd or 0):       # re-graded from a saved answer: keep what it really cost
            s.input_tokens, s.output_tokens, s.usd = was.input_tokens, was.output_tokens, was.usd
    tester = _tester(target, task.name, cache_dir)
    answers: dict[str, dict[str, str]] = {}
    out = evidence / task.name
    out.mkdir(parents=True, exist_ok=True)
    for patch, s in solved:
        s.new_total = len(f2p)
        if patch is None:
            log(f"  {s.model}: no usable answer after {s.tries} tries")
            continue
        run = run_tests(target, patch=patch, feature_test=feature)
        s.reward, s.failed_new, s.broken_old = grade(f2p, p2p, run.outcomes if run.patch_applied else {})
        s.new_passed = len(f2p) - len(s.failed_new)
        write_text(out / f"{re.sub(r'[^a-z0-9.]+', '-', s.model.lower())}.patch", patch)
        log(f"  {s.model}: score {s.reward}  (new tests {s.new_passed}/{s.new_total}, old tests broken "
            f"{len(s.broken_old)}, about ${s.usd or 0:.3f})")
        if tester:
            answers[s.model] = stable(run_probes(target, patch, tester.probes))
    people = [s for _, s in solved]
    rep = Report(task=task.name, students=people, solve_rate=f"{sum(s.solved for s in people)}/{len(people)}",
                 difficulty=difficulty(people))
    if tester and answers:
        key = stable(run_probes(target, read_text(task / "solution" / "solution.patch"), tester.probes))
        rep.probes_compared, rep.fairness, rep.findings = compare(people, key, answers, _tags(tester))
    write_text(out / "report.json", rep.model_dump_json(indent=1))
    return rep


def _tags(tester: roles.TesterResult) -> dict[str, list[int]]:
    """Probe name -> requirement numbers (saved as 3 or "R3", depending on the version)."""
    return {name: [int(str(r).lstrip("R")) for r in reqs] for name, reqs in tester.probe_tags.items()}
