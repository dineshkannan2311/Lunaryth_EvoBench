"""The Analyst agent: groups the project's modules into a few named parts (the "digital twin").

Facts in (plain code) -> AI groups and names the parts -> plain code checks the grouping.
The arrows between parts are computed from the facts (architecture.component_links), never
taken from the AI.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from evobench.shared.agent_runner import AgentRecord, ask_checked, load_prompt
from evobench.shared.llm.base import LLMClient
from evobench.m1_reverse_engineering.architecture import Component, ComponentLink, check_components, component_links
from evobench.m1_reverse_engineering.scanner import ProjectMap

MIN_PARTS, MAX_PARTS = 4, 8
MAX_UNTESTED = 12   # per module, in the fact sheet


class Gap(BaseModel):
    component: str                 # component id
    description: str               # one sentence: what users could want that is missing


class CheckedGap(Gap):
    """A gap the plain-code check found likely to exist already (see gap_check.py)."""
    evidence: list[str]            # matching existing requirements: "REQ-0404: ... (shared: ...)"
    by: Literal["words", "ai"] = "words"   # gap_check (plain code) or gap_verify (reviewer agent)


class GapReview(BaseModel):
    """The reviewer agent's verdict on one open gap (gap_verify.py)."""
    description: str
    verdict: Literal["exists", "partly", "missing"]
    evidence: list[str] = Field(default_factory=list)
    reason: str


class AnalystAnswer(BaseModel):
    summary: str
    components: list[Component]


class ArchitectureTwin(BaseModel):
    """The saved result: AI grouping + facts-derived links + who made it."""
    project: str
    commit: str
    summary: str
    components: list[Component]
    links: list[ComponentLink]     # computed from the code, not from the AI
    record: AgentRecord
    # What is missing: filled by M2 (gap_finder.py); older files hold it here already.
    gaps: list[Gap] = Field(default_factory=list)
    gaps_likely_existing: list[CheckedGap] = Field(default_factory=list)  # set by gap_check, with evidence
    gap_reviews: list[GapReview] = Field(default_factory=list)            # set by gap_verify


def facts(pmap: ProjectMap) -> str:
    """The compact fact sheet the Analyst reads (a few KB)."""
    out = [f"Project: {pmap.project} ({pmap.repository} @ {pmap.commit[:12]})",
           f"Modules ({len(pmap.modules)}):", ""]
    for m in pmap.modules:
        kind = "public" if m.public else "private helper"
        out.append(f"- {m.id} ({m.lines:,} lines, {kind})" + (f": {m.doc}" if m.doc else ""))
        classes = [c.qualname for c in m.classes if c.public and "." not in c.qualname and "@L" not in c.id]
        functions = [f.qualname for f in m.functions if f.kind == "function" and f.public and "@L" not in f.id]
        if classes:
            out.append(f"  classes: {', '.join(classes)}")
        if functions:
            out.append(f"  functions: {', '.join(functions)}")
        if pmap.coverage is not None:  # what the project's own tests run (coverage_map.py)
            nums = [pmap.coverage.functions[f.id] for f in m.functions if f.id in pmap.coverage.functions]
            statements = sum(n.statements for n in nums)
            if statements:
                pct = round(100 * sum(n.covered for n in nums) / statements)
                never = [f.qualname for f in m.functions if f.public and "@L" not in f.id
                         and (c := pmap.coverage.functions.get(f.id)) and c.statements and not c.covered]
                out.append(f"  tests run {pct}% of its code lines"
                           + (f"; public functions no test runs: {', '.join(never[:MAX_UNTESTED])}"
                              + (f" (+{len(never) - MAX_UNTESTED} more)" if len(never) > MAX_UNTESTED else "")
                              if never else ""))
        on_load = [e.target for e in m.import_edges if e.kind == "runtime"]
        lazy = [e.target for e in m.import_edges if e.kind == "lazy"]
        if on_load:
            out.append(f"  uses when loading: {', '.join(on_load)}")
        if lazy:
            out.append(f"  uses inside functions: {', '.join(lazy)}")
    return "\n".join(out) + "\n"


def check(pmap: ProjectMap, answer: AnalystAnswer) -> list[str]:
    problems = check_components(pmap, answer.components, min_parts=MIN_PARTS, max_parts=MAX_PARTS)
    sentences = answer.summary.count(".") + answer.summary.count("!") + answer.summary.count("?")
    if not 80 <= len(answer.summary) <= 1500 or sentences < 2:
        problems.append("summary must be 3 to 6 sentences (80 to 1500 characters)")
    for c in answer.components:
        if len(c.name.split()) > 6:
            problems.append(f"part {c.id!r}: name must be at most 6 words")
        if len(c.responsibility) > 200:
            problems.append(f"part {c.id!r}: responsibility must be one short sentence")
    return problems


def run(client: LLMClient, pmap: ProjectMap) -> ArchitectureTwin:
    prompt = ("FACTS (from the code):\n\n" + facts(pmap)
              + f"\nGroup all {len(pmap.modules)} modules into {min(MIN_PARTS, len(pmap.modules))} to "
                f"{min(MAX_PARTS, len(pmap.modules))} components.")
    answer = ask_checked(client, agent="analyst", system=load_prompt("analyst"), prompt=prompt,
                         schema=AnalystAnswer, check=lambda a: check(pmap, a))
    value = answer.value
    return ArchitectureTwin(project=pmap.project, commit=pmap.commit, summary=value.summary,
                            components=value.components, links=component_links(pmap, value.components),
                            record=answer.record)
