"""AI check of the open gaps, after the plain-code gap_check.

gap_check matches words only, so it misses a gap written in other words than the requirement that shows it
exists ("completion from a callback" vs "a custom shell_complete function"). Here one AI call (the reviewer
agent) reads, for every open gap, the CANDIDATES plain code picked: the requirements that share the most
specific words with the gap or belong to the gap's part, and the public names of that part. It answers
exists / partly / missing per gap and must cite candidates by id; plain code rejects any id it was not shown.

  exists  -> the gap moves to gaps_likely_existing (by="ai"), with the cited requirements as evidence
  partly  -> the gap stays open; the review is saved so M2 can make the task about the missing part
  missing -> the gap stays open

Every review is saved in missing-features.json -> gap_reviews, so a person can check it. The call goes through
the replay cache like every other AI call.
"""

from __future__ import annotations

import math
from collections import Counter
from typing import Literal

from pydantic import BaseModel

from evobench.m1_reverse_engineering.analyst import ArchitectureTwin, CheckedGap, GapReview
from evobench.m2_opportunity.gap_check import key_words, public_names
from evobench.m1_reverse_engineering.reader import Requirement, RequirementList
from evobench.m1_reverse_engineering.scanner import ProjectMap
from evobench.shared.agent_runner import AgentRecord, ask_checked, load_prompt
from evobench.shared.llm.base import LLMClient

CANDIDATES = 60          # requirements shown per gap
PART_BONUS = 1.5         # score bonus for a requirement of the gap's own part
VAGUE_PENALTY = 1.0      # "X works correctly" says little: show it later


class Review(BaseModel):
    gap: int                                   # 1-based number in the prompt
    verdict: Literal["exists", "partly", "missing"]
    evidence: list[str]                        # candidate ids: "REQ-0656" or "click.termui:launch"
    reason: str


class VerifyAnswer(BaseModel):
    reviews: list[Review]


def candidates(twin: ArchitectureTwin, reqs: RequirementList, pmap: ProjectMap
               ) -> list[tuple[list[Requirement], list[str]]]:
    """Per open gap: the requirements to show (best first) and the public names of the gap's part."""
    words = {r.id: key_words(r.statement) for r in reqs.requirements}
    df = Counter(w for ws in words.values() for w in ws)
    n = max(len(reqs.requirements), 1)
    modules = {c.id: set(c.modules) for c in twin.components}
    names = public_names(pmap)
    out = []
    for gap in twin.gaps:
        gw = key_words(gap.description)
        part = modules.get(gap.component, set())
        scored = []
        for r in reqs.requirements:
            score = sum(math.log(n / df[w]) for w in gw & words[r.id])
            score += PART_BONUS if r.area in part else 0.0
            score -= VAGUE_PENALTY if r.kind == "vague" else 0.0
            if score > 0:
                scored.append((-score, r.id, r))
        scored.sort(key=lambda s: (s[0], s[1]))
        out.append(([r for _, _, r in scored[:CANDIDATES]],
                    sorted(oid for oid in names if oid.split(":", 1)[0] in part)))
    return out


def render(twin: ArchitectureTwin, cands: list[tuple[list[Requirement], list[str]]]) -> str:
    out = []
    for number, (gap, (rs, ns)) in enumerate(zip(twin.gaps, cands, strict=True), start=1):
        out += [f"GAP {number} (part {gap.component}): {gap.description}", "  existing requirements:"]
        out += [f"  - {r.id}: {r.statement}" for r in rs] or ["  - (none)"]
        out += [f"  public names in this part: {', '.join(ns) if ns else '(none)'}", ""]
    return "\n".join(out)


def check_answer(twin: ArchitectureTwin, cands: list[tuple[list[Requirement], list[str]]],
                 answer: VerifyAnswer) -> list[str]:
    problems: list[str] = []
    numbers = [r.gap for r in answer.reviews]
    want = list(range(1, len(twin.gaps) + 1))
    if sorted(numbers) != want:
        problems.append(f"give exactly one review per gap, numbers {want}; got {sorted(numbers)}")
    for r in answer.reviews:
        if not 1 <= r.gap <= len(cands):
            continue
        rs, ns = cands[r.gap - 1]
        shown = {q.id for q in rs} | set(ns)
        problems += [f"gap {r.gap}: evidence {e!r} was not shown for this gap" for e in r.evidence if e not in shown]
        if r.verdict != "missing" and not r.evidence:
            problems.append(f"gap {r.gap}: verdict {r.verdict!r} needs at least one evidence id")
        if not 10 <= len(r.reason) <= 400:
            problems.append(f"gap {r.gap}: reason must be one sentence (10 to 400 characters)")
    return problems


def run(client: LLMClient, twin: ArchitectureTwin, reqs: RequirementList, pmap: ProjectMap
        ) -> tuple[ArchitectureTwin, AgentRecord | None]:
    """Reviews the open gaps. Returns the updated twin (and the record of the call; None if no open gaps)."""
    if not twin.gaps:
        return twin, None
    cands = candidates(twin, reqs, pmap)
    answer = ask_checked(client, agent="reviewer", system=load_prompt("gap_verify"),
                         prompt=f"PROJECT: {pmap.project}\n\n" + render(twin, cands),
                         schema=VerifyAnswer, check=lambda a: check_answer(twin, cands, a))
    statements = {r.id: r.statement for r in reqs.requirements}
    still_open, moved, reviews = [], list(twin.gaps_likely_existing), []
    for number, gap in enumerate(twin.gaps, start=1):
        rv = next(r for r in answer.value.reviews if r.gap == number)
        reviews.append(GapReview(description=gap.description, verdict=rv.verdict, evidence=rv.evidence,
                                 reason=rv.reason))
        if rv.verdict == "exists":
            ev = [f"{e}: {statements[e]}" if e in statements else f"name {e}" for e in rv.evidence]
            moved.append(CheckedGap(component=gap.component, description=gap.description, by="ai",
                                    evidence=[*ev, f"reviewer: {rv.reason}"]))
        else:
            still_open.append(gap)
    return twin.model_copy(update={"gaps": still_open, "gaps_likely_existing": moved,
                                   "gap_reviews": reviews}), answer.record
