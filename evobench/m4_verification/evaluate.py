"""The Evaluator (plain code, no AI): compares the two blind answer keys and decides what happens next.

For one task it measures, in Docker:
  1. the hidden tests on the unchanged project, with the developer's key and with the alternative key;
  2. the project's existing tests with each key (any test that passed before must still pass);
  3. the Tester's probes through both keys, each run twice (unstable probes are ignored);
  4. how different the two keys really are (diversity score) and how big each is.

Then fixed rules (agreed with Gayu on 2 Dec 2026) give each finding a route and pick the answer key:
  both keys pass everything      -> the simpler key becomes the answer key, the other is kept as evidence
  one key fails, spec clear      -> builder mistake; the other key becomes the answer key
  a test fails on both keys      -> the test asks for something the spec does not say: repair the tests
  a test passes on the unchanged project -> it does not test the feature: repair the tests
  keys disagree on a probe       -> spec states it: add a test; spec silent or unclear: fix the wording
  the Tester's unclear points    -> fix the wording
"""

from __future__ import annotations

import difflib
import json
import re
import shutil
import tempfile
from pathlib import Path

from pydantic import BaseModel, Field

from evobench.m3_forward_engineering import roles, workspace
from evobench.shared.config import CACHE_DIR
from evobench.m1_reverse_engineering.preflight import baseline
from evobench.shared.sandbox import SandboxError, build_image, is_local, run_script, run_tests
from evobench.shared.target import Target
from evobench.shared.textio import read_text, write_text

KEYS = ("developer", "alt_developer")
# Below this, two keys are too alike to count as independent evidence: the alternative is rebuilt once with a
# stricter brief. It never blocks a task (the answer key is still valid); it only strengthens the evidence.
MIN_DIVERSITY = 0.3
MAX_ALT_ROUNDS = 2
RUNNER = Path(__file__).resolve().parent / "probe_runner.py"
PROBE_ROOT = "/tmp/evobench-probe"      # in a Docker container: every container has its own /tmp


def probe_root(target: Target) -> str:
    """The empty folder the probes run in. Without Docker all runs share one /tmp, so each run uses its own work
    folder. Lesson (3 Dec): tasks checked at the same time deleted each other's probe results ("missing"), and a good
    task (remainder-operation) was thrown away. probe_runner hides the folder's name, so results stay comparable."""
    return "/work/probe-run" if is_local(target) else PROBE_ROOT


class KeyReport(BaseModel):
    role: str
    provider: str
    model: str
    applied: bool
    feature: dict[str, str] = Field(default_factory=dict)       # test id -> outcome
    feature_failed: list[str] = Field(default_factory=list)
    existing_broken: list[str] = Field(default_factory=list)
    existing_kept: int = 0
    lines_added: int = 0
    lines_removed: int = 0
    branch_points: int = 0
    files: list[str] = Field(default_factory=list)
    approach: str = ""
    fail_reasons: dict[str, str] = Field(default_factory=dict)  # feature test id -> pytest's one-line reason

    @property
    def ok(self) -> bool:
        return self.applied and bool(self.feature) and not self.feature_failed and not self.existing_broken


class Finding(BaseModel):
    route: str           # add-test | fix-wording | repair-tests | builder-mistake | note
    source: str          # tests | probe | tester | existing-tests
    detail: str
    requirements: list[int] = Field(default_factory=list)


class Diversity(BaseModel):
    files_overlap: float
    functions_overlap: float
    text_similarity: float
    score: float          # 0 = identical, 1 = nothing in common
    cross_vendor: bool


class Evaluation(BaseModel):
    slug: str
    keys: dict[str, KeyReport]
    feature_tests: int
    passing_without_feature: list[str] = Field(default_factory=list)
    probes_compared: int = 0
    probes_agree: int = 0
    probes_unstable: list[str] = Field(default_factory=list)
    probe_differences: dict[str, dict] = Field(default_factory=dict)
    diversity: Diversity
    alt_round: int = 1
    instruction: str = ""          # the task text the evaluation was made against
    package: str = ""
    public_names: list[str] = Field(default_factory=list)    # top-level public names + public modules
    declared_names: list[str] = Field(default_factory=list)  # new names the task itself adds (short form)
    findings: list[Finding] = Field(default_factory=list)
    answer_key: str | None = None
    verdict: str = ""
    reasons: list[str] = Field(default_factory=list)
    mutation: str = "not run yet (Judge stage)"


# ---------------------------------------------------------------- size and diversity (plain text analysis)

_BRANCH = re.compile(r"^\+\s*(if|elif|for|while|try|except|with|match|case)\b|\s(and|or)\s")
_DEF = re.compile(r"\b(?:def|class)\s+(\w+)")


def size(patch: str) -> tuple[int, int, int]:
    added = removed = branches = 0
    for line in patch.splitlines():
        if line.startswith("+") and not line.startswith("+++"):
            if line[1:].strip() and not line[1:].strip().startswith("#"):
                added += 1
                branches += len(_BRANCH.findall(line))
        elif line.startswith("-") and not line.startswith("---") and line[1:].strip():
            removed += 1
    return added, removed, branches


def _functions(patch: str) -> set[str]:
    names = set()
    for line in patch.splitlines():
        if line.startswith("@@"):
            names.update(_DEF.findall(line.split("@@")[-1]))
        elif line.startswith("+") and not line.startswith("+++"):
            names.update(_DEF.findall(line))
    return names


def _jaccard(a: set, b: set) -> float:
    return 1.0 if not a and not b else len(a & b) / len(a | b)


def vendor(provider: str, model: str) -> str:
    """The AI company behind an answer.

    manual mode records who really answered in the model name; the "deepseek" provider is a company gateway
    that also serves OpenAI models (e.g. gpt-5), so there too the model name decides.
    """
    if provider == "openrouter":                 # "<company>/<model>"
        company = model.lower().split("/")[0]
        return {"anthropic": "claude", "google": "gemini"}.get(company, company)
    if provider not in ("manual", "deepseek"):
        return provider
    m = model.lower()
    if m.startswith(("gpt", "o1", "o3", "o4", "openai")):
        return "openai"
    return next((v for v in ("claude", "gemini", "deepseek") if m.startswith(v)), m.split("-")[0])


def diversity(a: roles.DeveloperResult, b: roles.DeveloperResult) -> Diversity:
    added = ["\n".join(ln[1:].strip() for ln in p.patch.splitlines() if ln.startswith("+") and not ln.startswith("+++"))
             for p in (a, b)]
    files = _jaccard(set(a.files), set(b.files))
    funcs = _jaccard(_functions(a.patch), _functions(b.patch))
    text = difflib.SequenceMatcher(None, added[0], added[1], autojunk=False).ratio()
    score = 1 - (files + funcs + text) / 3
    cross = vendor(a.record.provider, a.record.model) != vendor(b.record.provider, b.record.model)
    return Diversity(files_overlap=round(files, 2), functions_overlap=round(funcs, 2),
                     text_similarity=round(text, 2), score=round(score, 2), cross_vendor=cross)


# ---------------------------------------------------------------- probes in Docker

def run_probes(target: Target, patch: str, probes: str, *, rounds: int = 2) -> list[dict]:
    """Runs all probes against one answer key `rounds` times in one offline container."""
    image = build_image(target)
    with tempfile.TemporaryDirectory() as d:
        work = Path(d)
        write_text(work / "change.patch", patch if patch.endswith("\n") else patch + "\n")
        write_text(work / "probes.py", probes)
        shutil.copy(RUNNER, work / "probe_runner.py")
        script = ["set -u", "cd /app", "git apply --whitespace=nowarn /work/change.patch"]
        script += [f"PYTHONDONTWRITEBYTECODE=1 python /work/probe_runner.py /work/probes.py /work/out{i}.json "
                   f"{probe_root(target)} > /work/log{i}.txt 2>&1 || true" for i in range(rounds)]
        files = [work / f"out{i}.json" for i in range(rounds)]
        for _ in range(2):                          # results that got lost are never read as "the answers differ"
            run_script(image, work, script, timeout=900)
            if all(f.exists() for f in files):
                return [json.loads(read_text(f)) for f in files]
        log = "".join(read_text(p)[-600:] for p in sorted(work.glob("log*.txt")))
        raise SandboxError(f"the probes gave no results in 2 tries; the two answers could not be compared:\n{log}")


# ---------------------------------------------------------------- rules

def text_hygiene(instruction: str, package: str = "", public: set[str] | None = None,
                 declared: set[str] | None = None) -> list[str]:
    """Plain-code checks of the task text itself (lessons of 2 Dec: a JSON "\\b" became a real backspace, a "\\n"
    became a line break inside a requirement, and private helpers were named as `click.X`)."""
    problems = []
    for i, line in enumerate(instruction.splitlines(), 1):
        bad = sorted({f"U+{ord(c):04X}" for c in line if ord(c) < 32 and c != "\t"})
        if bad:
            problems.append(f"line {i} of the task text contains invisible control characters ({', '.join(bad)}); "
                            "write escape sequences such as \\b or \\n as visible text")
    body = instruction.split("## What to build", 1)[-1].split("\n## ", 1)[0] if "## What to build" in instruction \
        else ""
    current = None
    for line in body.splitlines():
        m = re.match(r"^(\d+)\.\s", line)
        if m:
            current = m.group(1)
        elif line[:1] in (" ", "\t"):
            # Indented lines are sub-points or a wrapped part of the requirement above ("   - ..."): fine.
            # Lesson (3 Dec audit): gpt-5's repair wrote sub-points under requirement 7; this rule rejected
            # them 3 times as "broken lines" and the repair failed. A real "\n" break starts at column 0.
            continue
        elif current and line.strip():
            problems.append(f"requirement {current} is broken across lines ({line.strip()[:40]!r}...); a \\n meant "
                            "as text became a real line break")
            current = None
    if package and public is not None:
        for name in sorted(set(re.findall(rf"`{re.escape(package)}\.(\w+)`", instruction))):
            if name not in public and name not in (declared or set()):
                problems.append(f"`{package}.{name}` is named in the task text but is not a public name of {package}")
    return problems


def _unclear(tester: roles.TesterResult) -> set[int]:
    return {r for a in tester.ambiguities for r in a.requirements}


def _test_reqs(tester: roles.TesterResult, test_id: str) -> list[int]:
    name = test_id.split("::", 1)[-1].split("[", 1)[0]
    return sorted({int(r[1:]) for r, names in tester.coverage.items() if any(n.endswith(name) for n in names)})


_REASON = re.compile(r"^(?:FAILED|ERROR) (\S+?)(?: - (.*))?$", re.MULTILINE)
# Errors in the test's own code (wrong API, missing name), not a wrong result of the feature.
_CODE_ERRORS = ("TypeError", "NameError", "AttributeError", "ImportError", "ModuleNotFoundError", "SyntaxError")


def fail_reasons(log: str) -> dict[str, str]:
    """pytest's short summary ("FAILED tests/x.py::test_y - TypeError: ...") -> {test id: reason}."""
    return {m.group(1): (m.group(2) or "").strip()[:300] for m in _REASON.finditer(log)}


def _shared_code_error(keys: dict, test: str) -> str:
    """Lesson (2 Dec): tests used `CliRunner(mix_stderr=False)` (removed in click 8.2) and the test repairer,
    seeing no reason, could not fix them in 2 rounds. The reason is shown only when BOTH independent keys fail
    with the SAME code error: then it is about the test's code, and says nothing about either key's output."""
    reasons = {failure_core(k.fail_reasons.get(test, "")) for k in keys.values()}
    if len(reasons) == 1:
        reason = reasons.pop()
        if reason.startswith(_CODE_ERRORS):
            return f". The test's own code fails with: {reason}"
        if reason:
            # Lesson (3 Dec, calculator): 17 tests failed with both keys because the tests' fake `input` did not show
            # the questions. "It fails" alone gave the repairer nothing to go on. Two INDEPENDENT keys failing in the
            # same way show what two separate readings of the task do, so the difference is evidence about the test.
            return (". Both independent answer keys fail it in exactly the same way, so look at the test's own set-up "
                    f"first (how it feeds input, what it captures); the task text still decides:\n{reason}")
    return ""


def failure_core(text: str, lines: int = 15, chars: int = 1200) -> str:
    """The lines of pytest's failure text that say what went wrong ("E   assert ..." and its - / + diff lines). A short
    one-line reason stays as it is. Memory addresses are removed, so two runs of the same mistake look the same."""
    found = [line[1:].strip() for line in text.splitlines() if line.startswith("E ")]
    core = "\n".join(found[:lines]) if found else text.strip()
    return re.sub(r" at 0x[0-9a-fA-F]+", "", core)[:chars]


def decide(ev: Evaluation, dev: roles.DeveloperResult, alt: roles.DeveloperResult,
           tester: roles.TesterResult, rounds_done: int = 0) -> Evaluation:
    """rounds_done: finished repair rounds. After >= 1, the Tester's untested unclear points are known limits
    (same rule as m5 repair.split_known_limits): they are listed, but do not block a "strong" verdict."""
    unclear = _unclear(tester)
    keys = ev.keys
    unchanged_only = roles.unchanged_requirements(ev.instruction)
    for t in ev.passing_without_feature:
        reqs = _test_reqs(tester, t)
        if reqs and set(reqs) <= unchanged_only:
            # Lesson (2 Dec): a test of "existing behaviour is unchanged" passes on the unchanged project BY
            # DESIGN. It is harmless (it becomes a pass_to_pass test), so it is a note, not a blocker.
            ev.findings.append(Finding(route="note", source="tests", requirements=reqs,
                                       detail=f"{t} checks only that existing behaviour is unchanged; it passes on "
                                              "the unchanged project by design (kept as a pass-to-pass check)"))
            continue
        ev.findings.append(Finding(route="repair-tests", source="tests", requirements=_test_reqs(tester, t),
                                   detail=f"{t} already passes on the unchanged project: it does not test the feature"))
    failed_on = {k: set(r.feature_failed) for k, r in keys.items()}
    for t in sorted(failed_on["developer"] & failed_on["alt_developer"]):
        reqs = _test_reqs(tester, t)
        ev.findings.append(Finding(route="repair-tests", source="tests", requirements=reqs,
                                   detail=f"{t} fails with BOTH independent keys: it likely asks for something "
                                          "the task text does not say" + _shared_code_error(keys, t)))
    for k, other in (("developer", "alt_developer"), ("alt_developer", "developer")):
        for t in sorted(failed_on[k] - failed_on[other]):
            reqs = _test_reqs(tester, t)
            route = "fix-wording" if set(reqs) & unclear else "builder-mistake"
            note = " (the Tester flagged this requirement as unclear)" if route == "fix-wording" else ""
            ev.findings.append(Finding(route=route, source="tests", requirements=reqs,
                                       detail=f"{t} fails only with the {k} key{note}"))
        for t in keys[k].existing_broken[:20]:
            ev.findings.append(Finding(route="builder-mistake", source="existing-tests",
                                       detail=f"the {k} key breaks existing test {t}"))
    for name, d in ev.probe_differences.items():
        reqs = tester.probe_tags.get(name, [])
        clear = bool(reqs) and 0 not in reqs and not (set(reqs) & unclear)
        ev.findings.append(Finding(route="add-test" if clear else "fix-wording", source="probe", requirements=reqs,
                                   detail=f"{name}: the two keys disagree "
                                          f"(developer: {d['developer']}; alternative: {d['alt_developer']})"))
    for problem in text_hygiene(ev.instruction, ev.package, set(ev.public_names), set(ev.declared_names)):
        ev.findings.append(Finding(route="fix-wording", source="instruction", detail=problem))
    for a in tester.ambiguities:
        ev.findings.append(Finding(route="fix-wording", source="tester", requirements=a.requirements,
                                   detail=a.question))
    for name in ev.probes_unstable:
        ev.findings.append(Finding(route="note", source="probe", detail=f"{name} gives different results on "
                                                                         "repeated runs; ignored"))

    # A test that fails with BOTH independent keys is suspected wrong (routed to repair-tests above), so it is not
    # held against either key when choosing the answer key.
    suspect = failed_on["developer"] & failed_on["alt_developer"]
    ok = [k for k in KEYS if keys[k].applied and keys[k].feature and not keys[k].existing_broken
          and not (failed_on[k] - suspect)]
    if len(ok) == 2 and ev.diversity.score < MIN_DIVERSITY:
        if ev.alt_round < MAX_ALT_ROUNDS:
            ev.findings.append(Finding(route="rebuild-alternative", source="diversity",
                                       detail=f"diversity {ev.diversity.score} is below {MIN_DIVERSITY}: the two keys "
                                              "are too alike to count as independent; rebuild the alternative once "
                                              "with a stricter brief"))
        else:
            ev.findings.append(Finding(route="note", source="diversity",
                                       detail=f"diversity stays {ev.diversity.score} after a rebuild (same AI family);"
                                              " a different AI company for the alternative would help"))
    if len(ok) == 2:
        a, b = keys["developer"], keys["alt_developer"]
        sa, sb = a.lines_added + a.lines_removed, b.lines_added + b.lines_removed
        ev.answer_key = "alt_developer" if sb < sa else "developer"
        ev.reasons.append(f"both independent keys pass every hidden test and keep all existing tests; the simpler "
                          f"one ({ev.answer_key}, {min(sa, sb)} vs {max(sa, sb)} changed lines) becomes the answer key")
        def limit(f: Finding) -> bool:
            return rounds_done >= 1 and f.route == "fix-wording" and f.source == "tester"

        ev.verdict = "strong" if not any(f.route in ("add-test", "fix-wording", "repair-tests") and not limit(f)
                                         for f in ev.findings) else "evolve"
        if ev.verdict == "strong" and any(limit(f) for f in ev.findings):
            ev.reasons.append(f"{sum(limit(f) for f in ev.findings)} unclear point(s) left untested after "
                              f"{rounds_done} repair round(s): known limits (known-limits.json), not blockers")
    elif len(ok) == 1:
        ev.answer_key = ok[0]
        ev.reasons.append(f"only the {ok[0]} key passes everything; it becomes the answer key")
        ev.verdict = "evolve"
    else:
        ev.verdict = "rejected"
        ev.reasons.append("neither key passes every hidden test while keeping the existing tests")
    if ev.answer_key and any(f.route == "repair-tests" for f in ev.findings):
        ev.reasons.append("some tests must be repaired before packing")
    return ev


# ---------------------------------------------------------------- the whole evaluation

def name_context(target: Target, slug: str, cache_dir: Path = CACHE_DIR) -> dict:
    """What the text-hygiene check needs: public names of the project and the task's declared new names."""
    from evobench.m3_forward_engineering.station import specs_dir
    from evobench.m1_reverse_engineering import project_map
    out: dict = {"package": target.import_name, "public_names": [], "declared_names": []}
    pm_path = cache_dir / "understand" / f"{target.name}-{target.base_commit[:12]}" / "project-map.json"
    if pm_path.exists():
        pmap = project_map.load(pm_path)
        out["public_names"] = sorted(set(pmap.public_api) | {m.id.split(".")[-1] for m in pmap.modules})
    spec = specs_dir(target, cache_dir) / slug / "spec.json"
    if spec.exists():
        saved = json.loads(read_text(spec))
        idea = saved.get("idea", {})
        # The idea's new names count too (3 Dec): the writer left `calculator.remainder` out of its own list, the text
        # named it, and "not a public name" blocked a good task for ever.
        names = [*saved.get("spec", {}).get("new_names", []), *idea.get("new_names", []),
                 *idea.get("idea", {}).get("new_names", [])]
        out["declared_names"] = sorted({n.split(".")[1] for n in names if n.count(".") >= 1})
    return out


def load_results(target: Target, slug: str, cache_dir: Path = CACHE_DIR):
    got = {}
    for role in workspace.ROLES:
        path = workspace.role_dir(target, slug, role, cache_dir) / "result.json"
        if not path.exists():
            raise FileNotFoundError(f"{role} has not finished task '{slug}' (no {path})")
        model = roles.TesterResult if role == "tester" else roles.DeveloperResult
        got[role] = model.model_validate_json(read_text(path))
    return got["developer"], got["alt_developer"], got["tester"]


def evaluate(target: Target, slug: str, cache_dir: Path = CACHE_DIR, log=print) -> Evaluation:
    dev, alt, tester = load_results(target, slug, cache_dir)
    feature_path = target.feature_path
    base_ok = set(baseline(target))

    log("  hidden tests on the unchanged project ...")
    before = run_tests(target, feature_test=tester.test_file, select=feature_path)
    reports, probe_runs = {}, {}
    for res in (dev, alt):
        log(f"  {res.role}: all tests with this key ...")
        after = run_tests(target, patch=res.patch, feature_test=tester.test_file)
        feature = {t: o for t, o in after.outcomes.items() if t.startswith(feature_path + "::")}
        added, removed, branches = size(res.patch)
        reports[res.role] = KeyReport(
            role=res.role, provider=res.record.provider, model=res.record.model, applied=after.patch_applied,
            feature=feature, feature_failed=sorted(t for t, o in feature.items() if o != "passed"),
            existing_broken=sorted(t for t in base_ok if after.outcomes.get(t) != "passed"),
            existing_kept=sum(1 for t in base_ok if after.outcomes.get(t) == "passed"),
            lines_added=added, lines_removed=removed, branch_points=branches, files=res.files, approach=res.approach,
            fail_reasons=fail_reasons(after.log) | after.reasons)
        log(f"  {res.role}: probes (twice) ...")
        probe_runs[res.role] = run_probes(target, res.patch, tester.probes)

    feature_ids = sorted(set().union(*(r.feature for r in reports.values())))
    alt_round = workspace.load_info(workspace.role_dir(target, slug, "alt_developer", cache_dir)).round
    from evobench.m3_forward_engineering.station import instruction_for

    ev = Evaluation(slug=slug, keys=reports, feature_tests=len(feature_ids), alt_round=alt_round,
                    instruction=instruction_for(target, slug, cache_dir), **name_context(target, slug, cache_dir),
                    passing_without_feature=sorted(t for t in feature_ids if before.outcomes.get(t) == "passed"),
                    diversity=diversity(dev, alt))
    names = sorted(set(probe_runs["developer"][0]) | set(probe_runs["alt_developer"][0]))
    for name in names:
        runs = {k: [r.get(name) for r in probe_runs[k]] for k in KEYS}
        if any(len({json.dumps(x, sort_keys=True) for x in v}) != 1 for v in runs.values()):
            ev.probes_unstable.append(name)
            continue
        ev.probes_compared += 1
        a, b = runs["developer"][0], runs["alt_developer"][0]
        if a == b:
            ev.probes_agree += 1
        else:
            ev.probe_differences[name] = {"developer": _short(a), "alt_developer": _short(b)}
    return tell_story(decide(ev, dev, alt, tester, _rounds_done(target, slug, cache_dir)))


def _rounds_done(target: Target, slug: str, cache_dir: Path = CACHE_DIR) -> int:
    path = out_dir(target, slug, cache_dir) / "repair-history.json"
    if not path.exists():
        return 0
    rounds = json.loads(read_text(path)).get("rounds", [])
    return sum(1 for r in rounds if r.get("tests", {}).get("status") == "done")


def redecide(target: Target, slug: str, cache_dir: Path = CACHE_DIR) -> Evaluation:
    """Re-applies the rules to the saved measurements (no Docker): for rule changes only."""
    saved = Evaluation.model_validate_json(read_text(out_dir(target, slug, cache_dir) / "evaluation.json"))
    dev, alt, tester = load_results(target, slug, cache_dir)
    alt_round = workspace.load_info(workspace.role_dir(target, slug, "alt_developer", cache_dir)).round
    from evobench.m3_forward_engineering.station import instruction_for

    fresh = saved.model_copy(update={"findings": [], "answer_key": None, "verdict": "", "reasons": [],
                                     "alt_round": alt_round, "instruction": instruction_for(target, slug, cache_dir),
                                     **name_context(target, slug, cache_dir)})
    return tell_story(decide(fresh, dev, alt, tester, _rounds_done(target, slug, cache_dir)))


WHY = {   # what a group of findings means, in plain words (the story; the rules themselves are in decide())
    "repair-tests": "{n} hidden test(s) fail with BOTH answers. Two answers written separately rarely make the same "
                    "mistake, so the tests are the suspect, not the answers",
    "builder-mistake": "{n} problem(s) only one answer has, where the task text is clear: that answer made a mistake",
    "fix-wording": "{n} point(s) the task text does not settle (the answers or the Tester read it differently): the "
                   "text needs clearer words",
    "add-test": "{n} input(s) where the two answers give different results and no test checks it: add tests",
    "rebuild-alternative": "the two answers are too alike to count as independent, so they are weaker proof (to "
                           "strengthen it: build --fresh alt_developer)",
}
NEXT = {"strong": "next: pack the task", "evolve": "next: repair the part at fault, then check again",
        "rejected": "the task stops here"}


def tell_story(ev: Evaluation) -> Evaluation:
    """The check in the factory's story (shared/story.py): facts, what they mean, the decision."""
    from evobench.shared import story

    story.tell("step", "M4 check: do the answers pass the hidden tests, and do the old tests still pass?",
               task=ev.slug)
    story.tell("found", f"{ev.feature_tests} hidden tests; {len(ev.passing_without_feature)} of them already pass "
                        "without the feature (0 is right: they really test the feature)", task=ev.slug)
    for name, k in ev.keys.items():
        story.tell("found", f"{name}: {len(k.feature) - len(k.feature_failed)}/{len(k.feature)} hidden tests pass; "
                            f"{k.existing_kept} old tests kept, {len(k.existing_broken)} broken", task=ev.slug)
    story.tell("found", f"probes: {ev.probes_agree} of {ev.probes_compared} inputs give the same result with both "
                        f"answers; diversity {ev.diversity.score:.2f}", task=ev.slug)
    groups: dict[str, list[Finding]] = {}
    for f in ev.findings:
        groups.setdefault(f.route, []).append(f)
    for route, found in groups.items():
        if route in WHY:
            evidence = next((f.detail.split(":\n", 1)[1] for f in found if ":\n" in f.detail), "")
            more = evidence or "\n".join(f.detail[:200] for f in found[:4])
            story.tell("think", WHY[route].format(n=len(found)), more=more, task=ev.slug)
    story.tell("decide", f"verdict: {ev.verdict}; answer key: {ev.answer_key or 'none'}. {NEXT.get(ev.verdict, '')}",
               more="\n".join(ev.reasons), task=ev.slug)
    return ev


def _short(rec: dict | None) -> str:
    if rec is None:
        return "missing"
    if rec.get("kind") == "value":
        text = rec["value"]
    elif rec.get("kind") == "error":
        text = f"raises {rec['type'].split('.')[-1]}: {rec['message']}"
    else:
        text = rec.get("kind", "?")
    if rec.get("stdout"):
        text += f" | printed {rec['stdout']!r}"
    return text[:400]


def out_dir(target: Target, slug: str, cache_dir: Path = CACHE_DIR) -> Path:
    return workspace.build_root(target, cache_dir) / slug


def render_md(ev: Evaluation) -> str:
    lines = [f"# Evaluation: {ev.slug}", "",
             f"**Verdict:** {ev.verdict}. **Answer key:** {ev.answer_key or 'none'}.", ""]
    lines += [f"- {r}" for r in ev.reasons]
    lines += ["", "| | developer | alternative |", "|---|---|---|"]
    a, b = ev.keys["developer"], ev.keys["alt_developer"]
    rows = [("model", f"{a.provider}/{a.model}", f"{b.provider}/{b.model}"),
            ("hidden tests passed", f"{len(a.feature) - len(a.feature_failed)}/{len(a.feature)}",
             f"{len(b.feature) - len(b.feature_failed)}/{len(b.feature)}"),
            ("existing tests kept", f"{a.existing_kept} (broken {len(a.existing_broken)})",
             f"{b.existing_kept} (broken {len(b.existing_broken)})"),
            ("lines added / removed", f"{a.lines_added} / {a.lines_removed}", f"{b.lines_added} / {b.lines_removed}"),
            ("branch points added", str(a.branch_points), str(b.branch_points)),
            ("files", ", ".join(a.files), ", ".join(b.files))]
    lines += [f"| {r[0]} | {r[1]} | {r[2]} |" for r in rows]
    d = ev.diversity
    lines += ["", f"**Diversity score:** {d.score} (files overlap {d.files_overlap}, functions overlap "
                  f"{d.functions_overlap}, text similarity {d.text_similarity}; cross-vendor: "
                  f"{'yes' if d.cross_vendor else 'no'}).",
              f"**Probes:** {ev.probes_agree} of {ev.probes_compared} agree; {len(ev.probes_unstable)} unstable.",
              f"**Hidden tests:** {ev.feature_tests}; passing without the feature: {len(ev.passing_without_feature)}.",
              f"**Mutation testing:** {ev.mutation}.", "", "## Findings", ""]
    lines += [f"- **{f.route}** ({f.source}{', R' + ', R'.join(map(str, f.requirements)) if f.requirements else ''}): "
              f"{f.detail}" for f in ev.findings] or ["- none"]
    lines += ["", "## Approaches", "", f"**developer:** {a.approach}", "", f"**alternative:** {b.approach}", ""]
    return "\n".join(lines)


def save(target: Target, ev: Evaluation, cache_dir: Path = CACHE_DIR) -> Path:
    folder = out_dir(target, ev.slug, cache_dir)
    write_text(folder / "evaluation.json", ev.model_dump_json(indent=1))
    write_text(folder / "evaluation.md", render_md(ev))
    return folder
