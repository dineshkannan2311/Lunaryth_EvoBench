"""Stage 2, "opportunity and requirement intelligence": from the understood project to task questions.

  1. gaps (AI + code)     what is missing (gap_finder.py) + public functions no test runs
  2. variety grid (code)  area x kind cells, so the tasks differ in behaviour by design
  3. personas (AI x4)     user, analyst, architect, QA propose ideas independently (checked by code)
  4. merge (code)         drop duplicates; novelty against the pinned version, upstream and the
                          existing requirements; flag features other teams already built
  5. impact (code)        modules touched, existing tests guarding them, difficulty estimate
  6. selection (code)     best N ideas spread over the grid, at least one security feature; spares kept
  7. specs (AI)           instruction.md for each selected idea (checked by code); a spare replaces
                          an idea whose spec is rejected
Outputs: .cache/opportunity/<project>-<commit12>/
"""

from __future__ import annotations

import json
import os
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import BaseModel, Field

from evobench.m2_opportunity import atlas_facts, gap_finder, stakeholder as sh
from evobench.m1_reverse_engineering.analyst import ArchitectureTwin
from evobench.m1_reverse_engineering.reader import RequirementList, SavedSummary
from evobench.shared.agent_runner import AgentRejectedError
from evobench.shared import story
from evobench.shared.config import CACHE_DIR, Settings
from evobench.shared.llm import client_for
from evobench.shared.llm.errors import HandoffPending
from evobench.m1_reverse_engineering import project_map
from evobench.m1_reverse_engineering.scanner import ProjectMap
from evobench.m2_opportunity.upstream import UpstreamDiff
from evobench.shared.target import Target
from evobench.shared.textio import read_text, write_text

TARGET_TASKS = 6
MIN_SECURITY = 1
MAX_PER_KIND = 2
MAX_PER_AREA = 2
IDEAS_MORE = 5          # ideas per persona in a further round (`opportunity --more`)

# Features other teams already built (from their public repos, 1-2 Dec 2026). Allowed, but ranked lower
# so our set stays distinctive. keyword -> who built it
COMPETITOR_FEATURES: dict[str, str] = {
    **dict.fromkeys(("duration", "byte size", "bytesize", "alias", "mutually exclusive", "constraint", "help group",
                     "async"), "another team"),
    "percent": "our own sample task",
}


class ScoredIdea(BaseModel):
    id: str                                  # "user-1"
    persona: str
    idea: sh.Idea
    novelty_warnings: list[str] = Field(default_factory=list)
    duplicate_of: str = ""                   # id of an earlier idea it repeats
    similar_requirements: list[str] = Field(default_factory=list)  # existing REQ ids it repeats (penalised)
    related_requirements: list[str] = Field(default_factory=list)  # existing REQ ids it builds on (info)
    competitor: str = ""                     # who already built something similar
    closest_features: list[str] = Field(default_factory=list)      # from the atlas, for a person (info, no score)
    tests_guarding: int = 0                  # existing tests that run code in the touched modules
    lines_touched: int = 0
    difficulty: str = "medium"
    gap_backed: bool = False
    score: float = 0.0
    reasons: list[str] = Field(default_factory=list)


class Selection(BaseModel):
    selected: list[str]                      # idea ids, in order
    spares: list[str]
    cells: dict[str, str]                    # idea id -> "area x kind"


@dataclass
class OpportunityResult:
    folder: Path
    pending: list[str] = field(default_factory=list)
    accepted: list[str] = field(default_factory=list)   # task slugs with an accepted spec
    rejected: list[str] = field(default_factory=list)

    @property
    def complete(self) -> bool:
        return not self.pending


# ---- inputs -------------------------------------------------------------------------------

def _load_understanding(pmap: ProjectMap, target: Target | None = None):
    folder = project_map.out_dir(pmap)
    if target is not None and target.local_path and not (folder / "upstream.json").exists():
        # A local folder is its own newest version: nothing upstream is newer (upstream.compare_local).
        from evobench.m2_opportunity import upstream

        write_text(folder / "upstream.json", upstream.compare_local(target, pmap).model_dump_json(indent=1))
    need = ["architecture.json", "reader-summary.json", "requirements.json", "upstream.json"]
    missing = [n for n in need if not (folder / n).exists()]
    if missing:
        raise FileNotFoundError(f"run `evobench understand` and `evobench upstream` first; missing: {missing}")
    twin = ArchitectureTwin.model_validate_json(read_text(folder / "architecture.json"))
    summary = SavedSummary.model_validate_json(read_text(folder / "reader-summary.json"))
    reqs = RequirementList.model_validate_json(read_text(folder / "requirements.json"))
    diff = UpstreamDiff.model_validate_json(read_text(folder / "upstream.json"))
    return twin, summary, reqs, diff


def gaps(pmap: ProjectMap, twin: ArchitectureTwin) -> list[str]:
    """Evidence lines a persona may build on (copied into Idea.gap when used)."""
    out = [f"gap ({g.component}): {g.description}" for g in twin.gaps]
    if pmap.coverage is not None:
        for f in pmap.functions():
            cov = pmap.coverage.functions.get(f.id)
            if f.public and "@L" not in f.id and cov and cov.statements and cov.covered == 0:
                out.append(f"untested: {f.id}{f.signature[:80]}" + (f" - {f.doc}" if f.doc else ""))
    return out


def persona_context(summary: SavedSummary, twin: ArchitectureTwin, gap_lines: list[str],
                    reqs: RequirementList, diff: UpstreamDiff, project: str = "library", package: str = "") -> str:
    s = summary.summary
    if project == "program":   # no upstream, no other teams' click features; the package name for new_names
        known = [r for r in reqs.requirements if r.kind != "vague"]
        out = [f"PROGRAM SUMMARY (package name for new_names: {package}):", s.purpose, "", "PARTS (area ids):"]
        out += [f"- {c.id}: {c.name}: {c.responsibility} (modules: {', '.join(c.modules)})" for c in twin.components]
        out += ["", "WHAT IS MISSING (evidence):", *[f"- {g}" for g in gap_lines]]
        out += ["", f"BEHAVIOUR THE PROGRAM ALREADY HAS ({len(known)} items; never propose these):"]
        out += [f"- {r.statement}" for r in known]
        return "\n".join(out)
    out = ["LIBRARY SUMMARY:", s.purpose, "", "What users can do today:"]
    out += [f"- {c.text}" for c in s.capabilities]
    out += ["", "ARCHITECTURE PARTS (area ids):"]
    out += [f"- {c.id}: {c.name}: {c.responsibility} (modules: {', '.join(c.modules)})" for c in twin.components]
    out += ["", "GAPS AND UNTESTED PUBLIC FUNCTIONS (evidence):"]
    out += [f"- {g}" for g in gap_lines]
    out += ["", "NEWER UPSTREAM CHANGES (already done upstream, do not propose):"]
    out += [f"- {c.version}: {c.text}" for c in diff.newer_changes]
    out += [f"- new upstream method: {o}" for o in diff.new_objects]
    out += ["", "FEATURES OTHER TEAMS ALREADY BUILT (allowed, but less valuable): "
            + ", ".join(sorted(set(COMPETITOR_FEATURES) - {"percent"}))]
    # "vague" ones ("X works correctly", reader.label) say nothing a persona could repeat: left out.
    known = [r for r in reqs.requirements if r.kind != "vague"]
    out += ["", f"BEHAVIOUR THE LIBRARY ALREADY HAS ({len(known)} requirements; never propose these):"]
    out += [f"- [{r.area}] {r.statement}" for r in known]
    return "\n".join(out)


def grid_note(areas: list[str], project: str = "library") -> str:
    kinds = "\n".join(f"- {k}: {v}" for k, v in sh.kinds_for(project).items())
    if project == "program":
        return (f"VARIETY GRID. Kinds of feature:\n{kinds}\n\nAreas: {', '.join(areas)}.\n"
                f"The final set of tasks will use different (area, kind) cells, at most {MAX_PER_KIND} per kind.")
    return (f"VARIETY GRID. Kinds of feature:\n{kinds}\n\nAreas: {', '.join(areas)}.\n"
            f"The final set of tasks will use different (area, kind) cells, at most {MAX_PER_KIND} per kind, "
            f"and at least {MIN_SECURITY} security feature.")


# ---- merge, novelty, impact, score -----------------------------------------------------------

_STOP = {"the", "and", "for", "with", "that", "this", "when", "from", "into", "option", "options", "value",
         "values", "command", "commands", "click", "user", "users", "new", "can", "are", "not", "its"}


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z][a-z0-9_]+", text.lower()) if len(w) > 3 and w not in _STOP}


RARE_MAX_DF = 10        # a word in at most this many existing requirements counts as specific
MIN_SHARED_RARE = 3     # shared specific words: "related" (and "similar" for upstream changes)
MIN_REPEAT_RARE = 5     # shared specific words before an idea counts as repeating existing behaviour


def _gap_key(text: str) -> str:
    """Gap lines are shown as '- gap (...): ...'; personas may copy the bullet. Compare without it."""
    return re.sub(r"\s+", " ", text.strip().lstrip("-").strip()).lower()


def _overlap(a: set[str], b: set[str]) -> float:
    return len(a & b) / max(1, min(len(a), len(b)))


def _tests_by_module(target: Target, pmap: ProjectMap) -> dict[str, set[str]]:
    from evobench.m1_reverse_engineering.coverage_map import _paths

    _, full = _paths(target, CACHE_DIR)
    if not full.exists():
        return {}
    per_fn: dict[str, list[str]] = json.loads(read_text(full))
    out: dict[str, set[str]] = {}
    for fid, tests in per_fn.items():
        out.setdefault(pmap.module_of(fid), set()).update(tests)
    return out


def score_ideas(target: Target, pmap: ProjectMap, diff: UpstreamDiff, reqs: RequirementList,
                results: list[sh.PersonaResult], gap_lines: list[str]) -> list[ScoredIdea]:
    lines = {m.id: m.lines for m in pmap.modules}
    guards = _tests_by_module(target, pmap)
    req_words = [(r.id, _words(r.statement)) for r in reqs.requirements]
    change_words = [(f"{c.version} ({c.pointer})", c.text, _words(c.text)) for c in diff.newer_changes]
    # Words used by many existing requirements ("default", "help", "prompt") say nothing about whether
    # two features are the same; only shared RARE words count as similarity.
    df = Counter(w for _, rw in req_words for w in rw)
    rare = {w for w, n in df.items() if n <= RARE_MAX_DF}

    def shared_rare(a: set[str], b: set[str]) -> set[str]:
        return {w for w in a & b if w in rare or w not in df}

    gap_set = {_gap_key(g) for g in gap_lines}
    scored: list[ScoredIdea] = []
    for res in results:
        for n, idea in enumerate(res.ideas, start=1):
            s = ScoredIdea(id=f"{res.persona}-{n}", persona=res.persona, idea=idea)
            text = f"{idea.title}. {idea.problem} {idea.behaviour}"
            words = _words(text)
            s.novelty_warnings = [f"similar to upstream change {where}: {ctext[:160]}"
                                  for where, ctext, cw in change_words
                                  if len(shared_rare(words, cw)) >= MIN_SHARED_RARE]
            gap = _gap_key(idea.gap)
            for earlier in scored:  # duplicates across personas
                same_name = set(idea.new_names) & set(earlier.idea.new_names)
                same_gap = bool(gap) and gap == _gap_key(earlier.idea.gap)
                same_words = _overlap(words, _words(f"{earlier.idea.title}. {earlier.idea.behaviour}")) >= 0.6
                # same title in other words: long descriptions can differ while the feature is the same
                same_title = _overlap(_words(idea.title), _words(earlier.idea.title)) >= 0.75
                if same_name or same_gap or same_words or same_title:
                    s.duplicate_of = earlier.id
                    break
            shared = [(rid, len(shared_rare(words, rw))) for rid, rw in req_words]
            s.similar_requirements = [rid for rid, n in shared if n >= MIN_REPEAT_RARE]
            s.related_requirements = [rid for rid, n in shared if MIN_SHARED_RARE <= n < MIN_REPEAT_RARE]
            low = text.lower()
            s.competitor = next((who for key, who in COMPETITOR_FEATURES.items() if key in low), "")
            s.tests_guarding = len(set().union(*(guards.get(m, set()) for m in idea.modules))) if guards else 0
            s.lines_touched = sum(lines.get(m, 0) for m in idea.modules)
            points = len(idea.modules) + len(idea.new_names) + (1 if idea.kind in {"interaction", "validation-rules",
                                                                                     "security"} else 0)
            s.difficulty = "easy" if points <= 2 else "medium" if points <= 4 else "hard"
            s.gap_backed = bool(gap) and gap in gap_set
            s.score, s.reasons = _score(s)
            scored.append(s)
    return scored


def _score(s: ScoredIdea) -> tuple[float, list[str]]:
    score, why = 0.0, []
    if s.duplicate_of:
        return -100.0, [f"duplicate of {s.duplicate_of}"]
    if s.gap_backed:
        score += 3
        why.append("+3 answers an evidenced gap")
    if s.difficulty in {"medium", "hard"}:          # (6 Dec) bigger tasks are preferred clearly, small ones less
        score += 2
        why.append(f"+2 {s.difficulty}")
    else:
        score -= 1
        why.append("-1 small (easy)")
    if s.idea.kind == "security":
        score += 1
        why.append("+1 security feature")
    if s.competitor:
        score -= 2
        why.append(f"-2 similar to another team's task ({s.competitor})")
    if s.novelty_warnings:
        score -= 2 * min(2, len(s.novelty_warnings))
        why.append(f"-{2 * min(2, len(s.novelty_warnings))} looks like a newer upstream change")
    if s.similar_requirements:
        score -= 3
        why.append(f"-3 overlaps existing behaviour ({', '.join(s.similar_requirements[:3])})")
    return score, why


def select(scored: list[ScoredIdea], n: int = TARGET_TASKS, close=None) -> Selection:
    """Greedy and transparent: best score first, one idea per (area, kind) cell, kind/area caps,
    at least MIN_SECURITY security ideas. The rest are spares, best first."""
    pool = sorted((s for s in scored if not s.duplicate_of), key=lambda s: (-s.score, s.id))
    chosen: list[ScoredIdea] = []

    most_easy = n // 3        # (6 Dec) at most 1 easy task in every 3 chosen; relaxed only if nothing else is left

    def fits(s: ScoredIdea, strict: bool) -> bool:
        cells = {(c.idea.area, c.idea.kind) for c in chosen}
        if (s.idea.area, s.idea.kind) in cells or s in chosen:
            return False
        if close is not None and any(close(s, c) for c in chosen):   # too much like a task already chosen
            return False
        if not strict:
            return True
        if s.difficulty == "easy" and sum(c.difficulty == "easy" for c in chosen) >= most_easy:
            return False
        kinds = sum(c.idea.kind == s.idea.kind for c in chosen)
        areas = sum(c.idea.area == s.idea.area for c in chosen)
        return kinds < MAX_PER_KIND and areas < MAX_PER_AREA

    for s in [s for s in pool if s.idea.kind == "security"][:MIN_SECURITY]:
        chosen.append(s)
    for strict in (True, False):  # relax the caps only if the strict pass cannot fill n
        for s in pool:
            if len(chosen) >= n:
                break
            if fits(s, strict):
                chosen.append(s)
    spares = [s.id for s in pool if s not in chosen]
    return Selection(selected=[s.id for s in chosen], spares=spares,
                     cells={s.id: f"{s.idea.area} x {s.idea.kind}" for s in chosen})


def spec_context(pmap: ProjectMap, summary: SavedSummary, reqs: RequirementList, idea: sh.Idea,
                 facts: str = "", code: dict[str, str] | None = None) -> str:
    """What the spec writer sees: the library, the public API of the touched modules, related behaviour, and the
    atlas cards of the code closest to the idea (`facts`; lesson 2 Dec: all 6 first specs had wrong example output)."""
    out = ["LIBRARY SUMMARY:", summary.summary.purpose, "", "PUBLIC API OF THE MODULES THIS FEATURE TOUCHES:"]
    for m in pmap.modules:
        if m.id not in idea.modules:
            continue
        for c in m.classes:
            if c.public and "@L" not in c.id and "." not in c.qualname:
                init = next((f for f in m.functions if f.id == f"{c.id}.__init__"), None)
                out.append(f"- class {pmap.package}.{c.qualname}{init.signature if init else ''}"
                           + (f": {c.doc}" if c.doc else ""))
        for f in m.functions:
            if f.public and f.kind == "function" and "@L" not in f.id:
                out.append(f"- def {pmap.package}.{f.qualname}{f.signature}" + (f": {f.doc}" if f.doc else ""))
    related = [r for r in reqs.requirements if r.area in idea.modules]
    out += ["", f"EXISTING BEHAVIOUR IN THOSE MODULES ({len(related)} requirements; keep it unchanged):"]
    out += [f"- {r.statement}" for r in related]
    if facts:
        out += ["", "FACTS FROM THE CODE CLOSEST TO THIS FEATURE (from the project atlas: what uses it, which existing "
                    "tests run it, what it does today with the proof line). Every example output must agree with "
                    "these facts; keep what they describe unchanged:", facts]
    if code:   # a small project is shown whole (final_list.WHOLE_CHARS): every message can be copied exactly
        out += ["", "ALL THE CODE:", *[f"### {i}\n{text}" for i, text in code.items()]]
    return "\n".join(out)


# ---- the stage ------------------------------------------------------------------------------

def out_dir(pmap: ProjectMap, cache_dir: Path = CACHE_DIR) -> Path:
    return Path(cache_dir) / "opportunity" / f"{pmap.project}-{pmap.commit[:12]}"


def _drop_known(client, folder: Path, suffix: str, queue: list[str], by_id: dict, twin, reqs, pmap, log,
                near: dict[str, list[str]] | None = None) -> list[str]:
    """Lesson (3 Dec): in round 2, 10 of 20 new ideas were copies of what click or an earlier task already has;
    they were found only after the fact (scripts/idea_check.py). Now ONE reviewer call checks every candidate
    without a spec before any task text is written; "exists" and "copy" are dropped, "partly" is kept and logged.
    If the reviewer cannot answer, nothing is dropped (the check helps, it never blocks).
    Lesson (5 Dec): when the reviewer's answer is still awaited (Claude Code mode), HandoffPending goes up to the
    caller, which writes no NEW task text until the check has answered; before, a task text was written in the
    same round and the idea it belonged to was dropped as a copy one round later, too late."""
    from evobench.m2_opportunity import idea_verify

    fresh = [i for i in queue if not (folder / "specs" / sh.slugify(by_id[i].idea.title) / "spec.json").exists()]
    if not fresh:
        return queue
    tasks = sorted(read_text(p.parent / "instruction.md").splitlines()[0].lstrip("# ").strip()
                   for p in (folder / "specs").glob("*/spec.json"))
    try:
        reviews, _ = idea_verify.run(client, [(i, by_id[i].idea) for i in fresh], tasks, twin, reqs, pmap,
                                     out=folder / f"idea-review{suffix}.json",
                                     extra=[(near or {}).get(i, []) for i in fresh])
    except HandoffPending:
        raise
    except Exception as err:  # noqa: BLE001 - never a reason to stop M2
        log(f"idea check skipped ({err.__class__.__name__}: {str(err)[:200]})")
        return queue
    drop = {r.id for r in reviews if r.verdict in ("exists", "copy")}
    for r in reviews:
        if r.verdict != "missing":
            story.tell("think", f"idea check: {r.title} -> {r.verdict}" + (" (dropped)" if r.id in drop else ""),
                       more=r.reason)
    for r in reviews:
        if r.verdict != "missing":
            log(f"idea check: {r.verdict.upper()} {r.id} {r.title} -- {r.reason[:160]}")
    return [i for i in queue if i not in drop]


def run(target: Target, settings: Settings, *, n_tasks: int = TARGET_TASKS, more: bool = False,
        verify: bool = True, log=print) -> OpportunityResult:
    """more=True: a further idea round. The personas see every earlier idea as "taken" and propose IDEAS_MORE new
    ones each; earlier and new ideas are scored together (near-copies of earlier ideas become duplicates); n_tasks
    is the TOTAL wanted, existing tasks included. Earlier files are kept (round 2 ends in -r2, round 3 in -r3).
    The atlas (M1) adds, per idea, the closest existing features (idea check + ideas.json) and code facts (specs)."""
    from evobench.m1_reverse_engineering.scanner import scan_target

    if log is print:                     # the story shows each progress line (screen and live page)
        log = story.say
    pmap = scan_target(target)
    saved_map = project_map.out_dir(pmap) / "project-map.json"
    if saved_map.exists():  # has the coverage numbers
        pmap = project_map.load(saved_map)
    from evobench.m1_reverse_engineering import code_graph, final_list
    from evobench.m1_reverse_engineering.source import checkout
    from evobench.shared.parallel import for_each

    twin, summary, reqs, diff = _load_understanding(pmap, target)
    project = final_list.project_kind(target)       # "program" (calculator) or "library" (click)
    try:  # a small project: the spec writer reads all of its code
        code = final_list.whole_code(code_graph.load_or_build(target), checkout(target))
    except Exception:  # noqa: BLE001
        code = {}
    log(f"project kind: {project}" + (f"; all its code ({sum(map(len, code.values())):,} characters) goes to the "
                                      "spec writer" if code else ""))
    folder = out_dir(pmap)
    folder.mkdir(parents=True, exist_ok=True)
    result = OpportunityResult(folder=folder)
    try:
        twin = gap_finder.fill(settings, pmap, twin, summary.summary, reqs, folder, log=log)
    except HandoffPending as wait:
        result.pending.append(str(wait.question))
        return result
    areas = [c.id for c in twin.components]
    gap_lines = gaps(pmap, twin)
    write_text(folder / "gaps.json", json.dumps(gap_lines, indent=1))
    story.tell("step", f"M2 ideas for {pmap.project} ({project}): what could it do that it cannot do today?")
    story.tell("found", f"{len(gap_lines)} missing thing(s) and untested function(s) to build on",
               more="\n".join(gap_lines[:10]))

    context = persona_context(summary, twin, gap_lines, reqs, diff, project, pmap.package)
    note = grid_note(areas, project)
    client = client_for(settings, "stakeholder")
    earlier: list[sh.PersonaResult] = []
    taken: tuple[str, ...] = ()
    suffix = ""
    if more:
        # Every earlier round counts as taken, and a new round never writes over an old one (round 3 -> "-r3").
        suffix = next(f"-r{n}" for n in range(2, 100) if not (folder / f"personas-r{n}.json").exists())
        rounds = [folder / "personas.json"] + [folder / f"personas-r{n}.json" for n in range(2, int(suffix[2:]))]
        earlier = [sh.PersonaResult.model_validate(p) for f in rounds for p in json.loads(read_text(f))]
        taken = tuple(i.title for p in earlier for i in p.ideas)
    personas: list[sh.PersonaResult] = []
    names = list(sh.PERSONAS)
    log(f"stakeholders ({', '.join(names)}): proposing ideas at the same time ...")
    story.tell("doing", f"{len(names)} personas ({', '.join(names)}) invent ideas at the same time, each on its own")
    answers = for_each(client, names, lambda c, persona: sh.run_persona(
        c, persona, pmap, diff, set(areas), context, note, n=IDEAS_MORE if more else sh.IDEAS_PER_PERSONA,
        taken=taken, project=project))
    for persona, answer_of in zip(names, answers, strict=True):
        try:
            personas.append(answer_of().model_copy(update={"persona": persona + suffix}))
        except HandoffPending as wait:
            result.pending.append(str(wait.question))
    if result.pending:
        log(f"stakeholder: waiting for {len(result.pending)} persona answer(s)")
        return result
    write_text(folder / f"personas{suffix}.json", json.dumps([p.model_dump() for p in personas], indent=1))

    scored = score_ideas(target, pmap, diff, reqs, earlier + personas, gap_lines)
    at, vectors, near = _ask_atlas(target, settings, scored, log)
    close = _variety(settings, folder, scored, vectors, log)
    choice = select(scored, n_tasks, close)
    write_text(folder / f"ideas{suffix}.json", json.dumps([s.model_dump() for s in scored], indent=1))
    write_text(folder / f"selection{suffix}.json", choice.model_dump_json(indent=1))
    by_id = {s.id: s for s in scored}
    fresh = [s for s in scored if not s.duplicate_of]
    story.tell("found", f"{len(scored)} ideas; {len(scored) - len(fresh)} repeat an earlier idea, so {len(fresh)} "
                        "different ones are left",
               more="\n".join(f"{s.id}: {s.idea.title} (score {s.score:g}: {'; '.join(s.reasons) or 'no bonus'})"
                               for s in sorted(fresh, key=lambda s: -s.score)[:10]))
    story.tell("decide", f"chosen: {len(choice.selected)} idea(s), each in its own (area, kind) cell so the tasks "
                         f"differ; {len(choice.spares)} spare(s)",
               more="\n".join(f"{i}: {by_id[i].idea.title} [{choice.cells[i]}]" for i in choice.selected))
    log(f"ideas: {len(scored)} proposed, {sum(bool(s.duplicate_of) for s in scored)} duplicates; "
        f"selected {len(choice.selected)}: " + "; ".join(f"{i} [{choice.cells[i]}]" for i in choice.selected))

    queue = list(choice.selected) + list(choice.spares)
    if verify:
        try:
            queue = _drop_known(client_for(settings, "reviewer"), folder, suffix, queue, by_id, twin, reqs, pmap,
                                log, near)
        except HandoffPending as wait:          # the copy check comes first: only tasks that already exist go on
            result.pending.append(str(wait.question))
            queue = [i for i in queue if (folder / "specs" / sh.slugify(by_id[i].idea.title) / "spec.json").exists()]
            log("idea check waiting for an answer: no new task text is written until it has answered")
    used_slugs: set[str] = set()
    for idea_id in queue:
        if len(result.accepted) >= n_tasks:
            break
        if idea_id in choice.spares and len(result.accepted) + len(result.pending) >= n_tasks:
            break  # spares only replace rejected ideas
        idea = by_id[idea_id].idea
        slug = sh.slugify(idea.title)
        while slug in used_slugs:
            slug += "-2"
        used_slugs.add(slug)
        if (folder / "specs" / slug / "spec.json").exists():  # an existing task: kept as it is, never rewritten
            if not made_now(folder / "specs" / slug / "spec.json"):   # from an earlier run: not a NEW task
                log(f"spec skipped: {slug} is a task from an earlier run; the next idea is taken")
                story.tell("think", f"'{idea.title}' is already a task from an earlier run, so it does not count as "
                                    "new; the next idea is taken")
                continue
            result.accepted.append(slug)
            log(f"spec kept: {slug} (written earlier in this request)")
            continue
        try:
            facts = atlas_facts.code_facts(at, idea, vectors.get(idea_id), pmap.package) if at else ""
            spec = sh.run_spec(client, slug, idea, pmap, diff, spec_context(pmap, summary, reqs, idea, facts, code),
                               project)
        except HandoffPending as wait:
            result.pending.append(str(wait.question))
            continue
        except AgentRejectedError as err:
            result.rejected.append(f"{idea_id} ({slug}): {err}")
            story.tell("problem", f"the task text for '{idea.title}' never passed the checks; a spare idea takes its "
                                  "place")
            log(f"spec rejected for {idea_id}; trying a spare")
            continue
        clash = _text_clash(settings, folder, slug, sh.render_instruction(spec.spec, project), set(spec.spec.new_names))
        if clash:
            result.rejected.append(f"{idea_id} ({slug}): {clash}")
            story.tell("problem", f"the task text for '{idea.title}' is {clash}; a spare idea takes its place")
            log(f"spec refused for {idea_id}: {clash}")
            continue
        task_dir = folder / "specs" / slug
        task_dir.mkdir(parents=True, exist_ok=True)
        write_text(task_dir / "spec.json", json.dumps({"idea_id": idea_id, "idea": idea.model_dump(),
                                                       "score": by_id[idea_id].model_dump(),
                                                       **spec.model_dump()}, indent=1))
        write_text(task_dir / "instruction.md", sh.render_instruction(spec.spec, project))
        result.accepted.append(slug)
        log(f"spec accepted: {slug} ({len(spec.record.attempts)} attempt(s))")
        story.tell("decide", f"task text written: {spec.spec.title}", task=slug,
                   more="\n".join(f"R{n}: {r}" for n, r in enumerate(spec.spec.requirements, start=1)))
    if at is not None:
        at.close()
    return result


def _text_clash(settings: Settings, folder: Path, slug: str, text: str, new_names: set[str]) -> str:
    """A written task text that is a copy of an earlier task is refused ("" = fine)."""
    from evobench.shared import variety
    from evobench.shared.llm.embeddings import Embedder

    earlier = _earlier_tasks(folder, {slug})
    if not earlier:
        return ""
    embedder = Embedder(settings.embedding) if settings.embedding else None
    vecs = atlas_facts.meanings([text, *earlier.values()], embedder)
    for (other, t), v in zip(earlier.items(), vecs[1:], strict=True):
        c = variety.compare(text, t, vecs[0], v, new_names)
        if c["verdict"] == "copy":
            return (f"a copy of the earlier task {other} (words {c['words']}, meaning {c['meaning']}, "
                    f"names {c['names']})")
    return ""


def request_since() -> float:
    """When the current request started (go sets it: the run's start, or the Claude Code session's start for the
    rounds of one session). A task text written before it belongs to an EARLIER run. 0 = unknown: all count."""
    try:
        return float(os.environ.get("EVOBENCH_REQUEST_SINCE", "0") or 0)
    except ValueError:
        return 0.0


def made_now(spec_json: Path) -> bool:
    """This task text was written in the current request (not in an earlier run)."""
    since = request_since()
    return not since or spec_json.stat().st_mtime >= since - 1


def _earlier_tasks(folder: Path, skip: set[str]) -> dict[str, str]:
    """slug -> task text of every task this project already has (its own spec folder is skipped)."""
    return {p.parent.name: read_text(p.parent / "instruction.md")
            for p in sorted((folder / "specs").glob("*/spec.json"))
            if p.parent.name not in skip and (p.parent / "instruction.md").exists()}


def _variety(settings: Settings, folder: Path, scored: list[ScoredIdea], vectors: dict, log):
    """Lesson (6 Dec, judges score 'meaningful variation'): tasks must differ from the start. An idea that is a COPY
    of an earlier task of this project is dropped; one that is NEAR is ranked down (-2). Gives the test select() uses
    between ideas. Meaning vectors when an embedding model is set; shared words and names always."""
    from evobench.shared import variety
    from evobench.shared.llm.embeddings import Embedder

    # Only task texts written in THIS request are skipped (their own folder, in a later Claude Code round). Lesson
    # (6 Dec): every idea's own folder was skipped, so yesterday's idea came back and counted as the 'new' task.
    mine = {slug for s in scored if (folder / "specs" / (slug := sh.slugify(s.idea.title)) / "spec.json").exists()
            and made_now(folder / "specs" / slug / "spec.json")}
    earlier = _earlier_tasks(folder, mine)
    embedder = Embedder(settings.embedding) if settings.embedding else None
    task_vec = dict(zip(earlier, atlas_facts.meanings(list(earlier.values()), embedder), strict=True))
    dropped = 0
    for s in scored:
        if s.duplicate_of:
            continue
        text = atlas_facts.idea_text(s.idea)
        if sh.slugify(s.idea.title) in earlier:                     # the very same task, made in an earlier run
            s.duplicate_of, s.score = f"earlier task {sh.slugify(s.idea.title)}", -100.0
            s.reasons = ["already a task from an earlier run"]
            dropped += 1
            continue
        found = [(slug, variety.compare(text, t, vectors.get(s.id), task_vec[slug], set(s.idea.new_names)))
                 for slug, t in earlier.items()]
        copy = next(((slug, c) for slug, c in found if c["verdict"] == "copy"), None)
        near = next(((slug, c) for slug, c in found if c["verdict"] == "near"), None)
        if copy:
            s.duplicate_of, s.score = f"earlier task {copy[0]}", -100.0
            s.reasons = [f"copy of the earlier task {copy[0]} (words {copy[1]['words']}, meaning {copy[1]['meaning']}, "
                         f"names {copy[1]['names']})"]
            dropped += 1
        elif near:
            s.score -= 2
            s.reasons.append(f"-2 close to the earlier task {near[0]} (words {near[1]['words']}, meaning "
                             f"{near[1]['meaning']})")
    if earlier:
        story.tell("think", f"variety: every idea was compared with the {len(earlier)} earlier task(s) of this "
                            f"project; {dropped} dropped as copies, the near ones ranked lower")
    log(f"variety: {len(earlier)} earlier task(s), {dropped} idea(s) dropped as copies")

    def close(a: ScoredIdea, b: ScoredIdea) -> bool:
        c = variety.compare(atlas_facts.idea_text(a.idea), atlas_facts.idea_text(b.idea), vectors.get(a.id),
                            vectors.get(b.id), set(a.idea.new_names), set(b.idea.new_names))
        return c["verdict"] != "different"
    return close


def _ask_atlas(target: Target, settings: Settings, scored: list[ScoredIdea], log):
    """The atlas's closest existing features for every idea (kept in ideas.json, and given to the idea check), and
    each idea's meaning (for the spec writer's code facts). (None, {}, {}) when the project has no atlas."""
    from evobench.m1_reverse_engineering import atlas
    from evobench.shared.llm.embeddings import Embedder

    at = atlas.try_load(target)
    if at is None:
        log("atlas: none for this project; ideas are checked by shared words only")
    if at is None or not scored:
        return at, {}, {}
    embedder = Embedder(settings.embedding) if settings.embedding else None
    vectors = atlas_facts.meanings([atlas_facts.idea_text(s.idea) for s in scored], embedder)
    hits = atlas_facts.closest_features(at, [s.idea for s in scored], vectors)
    for s, h in zip(scored, hits, strict=True):
        s.closest_features = atlas_facts.shown(at, h)
    log(f"atlas: closest existing features found for {len(scored)} ideas "
        f"({'by meaning' if any(v is not None for v in vectors) else 'by shared words'})")
    return at, {s.id: v for s, v in zip(scored, vectors, strict=True)}, \
        {s.id: [i for i, _ in h] for s, h in zip(scored, hits, strict=True)}
