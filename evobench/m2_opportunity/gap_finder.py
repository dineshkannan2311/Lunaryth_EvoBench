"""First step of M2: what is MISSING in the project? (M1 only says what exists.)

  1. AI:          reads the parts and the existing features, names 3 to 8 missing ones (checked by plain code)
  2. plain code:  gap_check drops those that the features or the public names show exist already
  3. Reviewer:    gap_verify tries to find each one that is left in the existing features

Saved in <M2 folder>/missing-features.json. An older architecture.json that already holds a list (made when the
Analyst did this) is used as it is, without a new call.
"""

from __future__ import annotations

import re

from pydantic import BaseModel

from evobench.m1_reverse_engineering.analyst import ArchitectureTwin, Gap
from evobench.m1_reverse_engineering.reader import ReaderSummary, RequirementList
from evobench.m1_reverse_engineering.scanner import ProjectMap
from evobench.m2_opportunity import gap_check, gap_verify
from evobench.shared.agent_runner import ask_checked, load_prompt
from evobench.shared.config import Settings
from evobench.shared.llm import client_for
from evobench.shared.textio import read_text, write_text

MIN_GAPS, MAX_GAPS = 3, 8
FILE = "missing-features.json"
# A "gap" that only says something lacks tests: not a feature, so plain code rejects it.
_ABOUT_TESTS = re.compile(r"\b(not tested|untested|test coverage|low coverage|is not covered)\b", re.I)


class GapAnswer(BaseModel):
    gaps: list[Gap]


class MissingFeatures(BaseModel):
    """The part of the twin that M2 fills in."""
    project: str
    commit: str
    gaps: list[Gap]
    gaps_likely_existing: list[gap_check.CheckedGap]
    gap_reviews: list[gap_verify.GapReview]


def check(twin: ArchitectureTwin, answer: GapAnswer) -> list[str]:
    ids = {c.id for c in twin.components}
    problems = []
    if not MIN_GAPS <= len(answer.gaps) <= MAX_GAPS:
        problems.append(f"give {MIN_GAPS} to {MAX_GAPS} gaps (missing user features), got {len(answer.gaps)}")
    for g in answer.gaps:
        if g.component not in ids:
            problems.append(f"gap names a part that does not exist: {g.component!r}; parts: {sorted(ids)}")
        if not 15 <= len(g.description) <= 300:
            problems.append(f"gap for {g.component!r} must be one sentence (15 to 300 characters)")
        if _ABOUT_TESTS.search(g.description):
            problems.append(f"gap {g.description!r} is about tests; a gap must be a missing user feature")
    return problems


def ask(client, twin: ArchitectureTwin, summary: ReaderSummary, reqs: RequirementList) -> list[Gap]:
    out = [f"PROJECT: {twin.project}", summary.purpose, "", "PARTS:"]
    out += [f"- {c.id}: {c.name}: {c.responsibility}" for c in twin.components]
    out += ["", "WHAT IT DOES ALREADY:"]
    out += [f"- [{r.area}] {r.statement}" for r in reqs.requirements if r.kind == "feature"]
    answer = ask_checked(client, agent="gap_finder", system=load_prompt("gap_finder"), prompt="\n".join(out) + "\n",
                         schema=GapAnswer, check=lambda a: check(twin, a))
    return answer.value.gaps


def fill(settings: Settings, pmap: ProjectMap, twin: ArchitectureTwin, summary: ReaderSummary, reqs: RequirementList,
         folder, *, refresh: bool = False, log=print) -> ArchitectureTwin:
    """The twin with its missing features. Asks the AI only when nothing is saved yet (or refresh=True)."""
    saved = folder / FILE
    if not refresh and (twin.gaps or twin.gaps_likely_existing):
        return twin
    if not refresh and saved.exists():
        old = MissingFeatures.model_validate_json(read_text(saved))
        return twin.model_copy(update={k: getattr(old, k) for k in ("gaps", "gaps_likely_existing", "gap_reviews")})
    log("finding missing features ...")
    found = ask(client_for(settings, "stakeholder"), twin, summary, reqs)
    twin = twin.model_copy(update={"gaps": found, "gaps_likely_existing": [], "gap_reviews": []})
    twin = gap_check.check(twin, reqs, pmap)
    twin, _ = gap_verify.run(client_for(settings, "reviewer"), twin, reqs, pmap)
    folder.mkdir(parents=True, exist_ok=True)
    write_text(saved, MissingFeatures(**{k: getattr(twin, k) for k in MissingFeatures.model_fields})
               .model_dump_json(indent=1))
    log(f"{len(twin.gaps)} missing feature(s); {len(twin.gaps_likely_existing)} dropped: they exist already")
    return twin
