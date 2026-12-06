"""AI check of new feature ideas BEFORE any task is built (one reviewer call for all ideas).

Plain code picks, per idea, the existing requirements most related to it (the same scoring as
gap_verify.candidates: rare shared words + the idea's own part) and the public names of that part, and lists
the tasks we already have. The reviewer answers per idea: exists / partly / copy / missing, and must cite ids it
was shown (plain code rejects any other). Only "missing" ideas (and "partly" ones, about the new part) are worth
building. Saved to <opportunity folder>/idea-review<suffix>.json for a person to check.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from evobench.m2_opportunity import gap_verify
from evobench.m1_reverse_engineering.analyst import ArchitectureTwin, Gap
from evobench.m1_reverse_engineering.reader import RequirementList
from evobench.m1_reverse_engineering.scanner import ProjectMap
from evobench.m2_opportunity.stakeholder import Idea
from evobench.shared.agent_runner import AgentRecord, ask_checked, load_prompt
from evobench.shared.llm.base import LLMClient

CANDIDATES = 40          # requirements shown per idea (many ideas in one call)


class IdeaReview(BaseModel):
    idea: int
    verdict: Literal["exists", "partly", "copy", "missing"]
    evidence: list[str]
    reason: str


class IdeaVerifyAnswer(BaseModel):
    reviews: list[IdeaReview]


class ReviewedIdea(BaseModel):
    id: str
    title: str
    verdict: str
    evidence: list[str]
    reason: str


def _cands(twin: ArchitectureTwin, ideas: list[Idea], reqs: RequirementList, pmap: ProjectMap,
           extra: list[list[str]] | None = None):
    """`extra`: per idea, the ids of the existing features closest in MEANING (from the atlas). They come first, so a
    feature in other words ("-abc" vs "short options can be combined") is shown even with no shared word."""
    fake = twin.model_copy(update={"gaps": [Gap(component=i.area, description=f"{i.title}. {i.behaviour}")
                                            for i in ideas]})
    by_id = {r.id: r for r in reqs.requirements}
    extra = extra or [[] for _ in ideas]
    out = []
    for near, (rs, ns) in zip(extra, gap_verify.candidates(fake, reqs, pmap), strict=True):
        first = [by_id[i] for i in near if i in by_id]
        out.append((list({r.id: r for r in first + rs}.values())[:CANDIDATES], ns))
    return out


def render(ideas: list[Idea], cands, tasks: list[str]) -> str:
    out = ["TASKS WE ALREADY HAVE:"] + [f"- TASK-{n}: {t}" for n, t in enumerate(tasks, start=1)] + [""]
    for n, (idea, (rs, ns)) in enumerate(zip(ideas, cands, strict=True), start=1):
        out += [f"IDEA-{n} (part {idea.area}): {idea.title}", f"  behaviour: {idea.behaviour}",
                "  existing requirements:"]
        out += [f"  - {r.id}: {r.statement}" for r in rs] or ["  - (none)"]
        out += [f"  public names in this part: {', '.join(ns) if ns else '(none)'}", ""]
    return "\n".join(out)


def check_answer(ideas: list[Idea], cands, tasks: list[str], answer: IdeaVerifyAnswer) -> list[str]:
    problems: list[str] = []
    want = list(range(1, len(ideas) + 1))
    if sorted(r.idea for r in answer.reviews) != want:
        problems.append(f"give exactly one review per idea, numbers {want}")
    for r in answer.reviews:
        if not 1 <= r.idea <= len(ideas):
            continue
        rs, ns = cands[r.idea - 1]
        shown = {q.id for q in rs} | set(ns)
        if r.verdict == "copy":
            shown = {f"TASK-{n}" for n in range(1, len(tasks) + 1)} | {f"IDEA-{n}" for n in range(1, r.idea)}
        problems += [f"idea {r.idea}: evidence {e!r} was not shown for this idea (or not allowed for "
                     f"{r.verdict!r})" for e in r.evidence if e not in shown]
        if r.verdict != "missing" and not r.evidence:
            problems.append(f"idea {r.idea}: verdict {r.verdict!r} needs at least one evidence id")
        if not 10 <= len(r.reason) <= 400:
            problems.append(f"idea {r.idea}: reason must be one sentence (10 to 400 characters)")
    return problems


def run(client: LLMClient, ideas: list[tuple[str, Idea]], tasks: list[str], twin: ArchitectureTwin,
        reqs: RequirementList, pmap: ProjectMap, out: Path | None = None, extra: list[list[str]] | None = None
        ) -> tuple[list[ReviewedIdea], AgentRecord]:
    only = [i for _, i in ideas]
    cands = _cands(twin, only, reqs, pmap, extra)
    answer = ask_checked(client, agent="reviewer", system=load_prompt("idea_verify"),
                         prompt=f"PROJECT: {pmap.project}\n\n" + render(only, cands, tasks),
                         schema=IdeaVerifyAnswer, check=lambda a: check_answer(only, cands, tasks, a))
    stmts = {r.id: r.statement for r in reqs.requirements}
    names = {f"TASK-{n}": t for n, t in enumerate(tasks, start=1)} | \
            {f"IDEA-{n}": i.title for n, (_, i) in enumerate(ideas, start=1)}
    result = []
    for n, (iid, idea) in enumerate(ideas, start=1):
        rv = next(r for r in answer.value.reviews if r.idea == n)
        ev = [f"{e}: {stmts.get(e) or names.get(e) or 'name'}" for e in rv.evidence]
        result.append(ReviewedIdea(id=iid, title=idea.title, verdict=rv.verdict, evidence=ev, reason=rv.reason))
    if out:
        from evobench.shared.textio import write_text
        write_text(out, json.dumps({"reviews": [r.model_dump() for r in result],
                                    "record": answer.record.model_dump()}, indent=1, default=str))
    return result, answer.record
