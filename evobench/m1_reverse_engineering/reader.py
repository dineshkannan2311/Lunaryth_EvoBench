"""The Reader agent: (1) a short plain summary of the project, (2) its existing requirements.

(2) works in batches of source items (docs, changelog, docstrings, tests). For each batch the AI
writes requirements that must cite item ids from THAT batch; plain code rejects any citation it
was not shown, any unknown module, and empty or overlong statements. Batches are merged and exact
duplicates dropped. A batch that still fails after the retries is reported, never silently lost.
"""

from __future__ import annotations

import re

from typing import Literal

from pydantic import BaseModel, Field, field_validator

from evobench.shared.agent_runner import AgentRecord, AgentRejectedError, ask_checked, load_prompt
from evobench.shared.llm.base import LLMClient
from evobench.shared.llm.errors import HandoffPending
from evobench.shared.parallel import for_each
from evobench.m1_reverse_engineering.req_sources import RequirementSources, SourceItem
from evobench.m1_reverse_engineering.scanner import ProjectMap

BATCH_CHARS = 100_000          # about 25k tokens of source text per call
KIND_ORDER = {"doc": 0, "docstring": 1, "changelog": 2, "test": 3, "code": 4}


# ---- (1) summary -------------------------------------------------------------------------

class Capability(BaseModel):
    text: str
    modules: list[str]


class ReaderSummary(BaseModel):
    purpose: str
    capabilities: list[Capability]
    untested_areas: list[str] = Field(default_factory=list)


class SavedSummary(BaseModel):
    project: str
    commit: str
    summary: ReaderSummary
    record: AgentRecord


def check_summary(pmap: ProjectMap, s: ReaderSummary) -> list[str]:
    modules = {m.id for m in pmap.modules}
    problems: list[str] = []
    if not 40 <= len(s.purpose) <= 1000:
        problems.append("purpose must be 2 to 4 sentences (40 to 1000 characters)")
    least = max(1, min(5, sum(o.public for o in [*pmap.classes(), *pmap.functions()])))   # a tiny project does less
    if not least <= len(s.capabilities) <= 12:
        problems.append(f"give {least} to 12 capabilities, got {len(s.capabilities)}")
    for i, c in enumerate(s.capabilities, start=1):
        if not c.text.strip():
            problems.append(f"capability {i} has no text")
        if not c.modules:
            problems.append(f"capability {i} names no module")
        problems += [f"capability {i} names a module that does not exist: {m}" for m in c.modules if m not in modules]
    if len(s.untested_areas) > 8:
        problems.append(f"at most 8 untested areas, got {len(s.untested_areas)}")
    return problems


def run_summary(client: LLMClient, pmap: ProjectMap, project_map_md: str) -> SavedSummary:
    answer = ask_checked(client, agent="reader", system=load_prompt("reader_summary"),
                         prompt="PROJECT MAP (from the code):\n\n" + project_map_md,
                         schema=ReaderSummary, check=lambda s: check_summary(pmap, s))
    return SavedSummary(project=pmap.project, commit=pmap.commit, summary=answer.value, record=answer.record)


# ---- (2) existing requirements -----------------------------------------------------------

class ExistingRequirement(BaseModel):
    statement: str
    area: str
    cites: list[str]

    @field_validator("cites", mode="before")
    @classmethod
    def _bare_ids(cls, v):
        """The prompt shows ids in square brackets ("[doc:x.md#L1]"); some models copy the brackets.
        Keep the bare id, so the citation check compares like with like."""
        if isinstance(v, list):
            return [c.strip().strip("[]").strip() if isinstance(c, str) else c for c in v]
        return v


class BatchAnswer(BaseModel):
    requirements: list[ExistingRequirement]


RequirementKind = Literal["feature", "fix", "vague"]


class Requirement(ExistingRequirement):
    id: str                        # "REQ-0001" (given by code after merging)
    # Plain-code label (see label()): "fix" = describes a bug fix or a change, "vague" = says only that
    # something "works correctly" or "exists". Later stations use only "feature" ones to judge novelty.
    kind: RequirementKind = "feature"
    # Set by the Reviewer (feature_check.py), who reads the statement next to the code.
    # documented = the code cannot show it, but a document of the project says so ("needs Python 3").
    checked: Literal["", "true", "corrected", "documented", "unclear"] = ""
    # "second pass" and "reviewer": only in files saved on 3 Dec, before final_list.py wrote the whole list at once
    by: Literal["reader", "second pass", "reviewer"] = "reader"
    original: str = ""             # the sentence before the Reviewer corrected it
    code: str = ""                 # the function or class that proves it


class FailedBatch(BaseModel):
    batch: int
    items: int
    reason: str


class RequirementList(BaseModel):
    project: str
    commit: str
    requirements: list[Requirement] = Field(default_factory=list)
    batches: int = 0
    failed: list[FailedBatch] = Field(default_factory=list)
    pending: list[str] = Field(default_factory=list)  # manual mode: question files still unanswered
    records: list[AgentRecord] = Field(default_factory=list)
    uncited_items: int = 0         # source items no requirement cites (information only)
    # Statements that name private code (a name starting with one underscore, e.g. `_AtomicFile`,
    # `click._compat`): not user-visible behaviour, so kept apart and not used to invent tasks.
    internal: list[ExistingRequirement] = Field(default_factory=list)

    @property
    def complete(self) -> bool:
        return not self.failed and not self.pending


def _area(pmap: ProjectMap, item: SourceItem) -> str:
    if item.objects:
        return pmap.module_of(item.objects[0])
    if item.kind == "doc":
        return "doc:" + item.id.split(":", 1)[1].split("#", 1)[0]
    return item.kind


def render_item(item: SourceItem) -> str:
    names = f"\nnames: {', '.join(item.objects)}" if item.objects else ""
    body = f"\n{item.text}" if item.text else ""
    return f"[{item.id}] {item.title} ({item.pointer}){names}{body}\n"


def estimate_tokens(sources: RequirementSources, code_lines: int = 0) -> int:
    """About how many AI tokens `understand` needs. Measured on click: 443k characters of sources took 266k tokens
    (in + out), plus about 12k for the other steps and, per line of code, 26 for the Reviewer; 20% added for
    second tries."""
    chars = sum(len(i.text) + len(i.title) + len(i.id) for i in sources.items)
    return round((0.6 * chars + 26 * code_lines + 12_000) * 1.2 / 1000) * 1000


def batches(pmap: ProjectMap, sources: RequirementSources, max_chars: int = BATCH_CHARS) -> list[list[SourceItem]]:
    """Source items in batches of at most max_chars, related items (same area) kept together."""
    items = sorted(sources.items, key=lambda i: (_area(pmap, i), KIND_ORDER[i.kind], i.id))
    out: list[list[SourceItem]] = []
    current: list[SourceItem] = []
    size = 0
    for item in items:
        n = len(render_item(item))
        if current and size + n > max_chars:
            out.append(current)
            current, size = [], 0
        current.append(item)
        size += n
    if current:
        out.append(current)
    return out


def check_batch(pmap: ProjectMap, shown: set[str], answer: BatchAnswer) -> list[str]:
    modules = {m.id for m in pmap.modules} | {"general"}
    problems: list[str] = []
    if not answer.requirements:
        problems.append("no requirements given; the batch describes existing behaviour")
    for i, r in enumerate(answer.requirements, start=1):
        if not 15 <= len(r.statement) <= 400:
            problems.append(f"requirement {i}: statement must be one sentence (15 to 400 characters)")
        if r.area not in modules:
            problems.append(f"requirement {i}: area {r.area!r} is not a module id (or 'general')")
        if not r.cites:
            problems.append(f"requirement {i}: cites nothing")
        problems += [f"requirement {i}: cites {c!r}, which is not in this batch" for c in r.cites if c not in shown]
    return problems


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


# A private name: one leading underscore, not a dunder (`__init__` is public protocol), e.g. `_AtomicFile`,
# `click._compat`, `ctx._meta`. Preceded by a non-word character or the start of the text.
_PRIVATE = re.compile(r"(?:(?<=[^\w])|^)_(?!_)[A-Za-z]\w*")


def is_internal(statement: str) -> bool:
    """True when the statement is about private code rather than behaviour a user can see."""
    return bool(_PRIVATE.search(statement))


# A statement about a bug fix or a change of old behaviour, not about what the project does.
_FIX = re.compile(r"\b(regressions?|(is|was|were|are) fixed|bugs?|no longer|changed from"
                  r"|(is|are|can) now|previously)\b", re.I)
# A statement that names a thing but says nothing testable about it.
_VAGUE = re.compile(r"\b(works?|is handled|are handled|handles\b.{0,40}) correctly\.?$"
                    r"|^\S+(\s\S+){0,3} (exists?|is improved)\.?$", re.I)


def label(statement: str) -> RequirementKind:
    """Plain-code label. Tried on click 8.6.0.dev: 11 fix, 202 vague (mostly "X works correctly", from test
    names), 760 feature. Repeatable; a wrong label only changes which statements later stations read first."""
    if _FIX.search(statement):
        return "fix"
    if _VAGUE.search(statement):
        return "vague"
    return "feature"


def relabel(reqs: RequirementList) -> RequirementList:
    """Applies label() to every requirement (also to a requirements.json saved before labels existed)."""
    for r in reqs.requirements:
        r.kind = label(r.statement)
    return reqs


def run_requirements(client: LLMClient, pmap: ProjectMap, sources: RequirementSources,
                     max_chars: int = BATCH_CHARS) -> RequirementList:
    result = RequirementList(project=pmap.project, commit=pmap.commit)
    groups = batches(pmap, sources, max_chars)
    result.batches = len(groups)
    merged: dict[str, ExistingRequirement] = {}
    system = load_prompt("reader_requirements")

    def ask(own: LLMClient, job: tuple[int, list[SourceItem]]):
        number, group = job
        shown = {i.id for i in group}
        prompt = (f"SOURCE ITEMS (batch {number} of {len(groups)}, {len(group)} items):\n\n"
                  + "\n".join(render_item(i) for i in group))
        return ask_checked(own, agent="reader", system=system, prompt=prompt, schema=BatchAnswer,
                           check=lambda a: check_batch(pmap, shown, a))

    jobs = list(enumerate(groups, start=1))
    for (number, group), answer_of in zip(jobs, for_each(client, jobs, ask), strict=True):
        try:
            answer = answer_of()
        except HandoffPending as wait:  # manual mode: ask the other batches now, finish this one later
            result.pending.append(str(wait.question))
            continue
        except AgentRejectedError as err:
            result.records.append(err.record)
            result.failed.append(FailedBatch(batch=number, items=len(group), reason=str(err)))
            continue
        result.records.append(answer.record)
        for r in answer.value.requirements:
            key = _norm(r.statement)
            if key in merged:  # same behaviour found twice: keep one, with every citation
                merged[key].cites = sorted(set(merged[key].cites) | set(r.cites))
            else:
                merged[key] = ExistingRequirement(statement=r.statement.strip(), area=r.area,
                                                  cites=sorted(set(r.cites)))
    result.internal = sorted((r for r in merged.values() if is_internal(r.statement)),
                             key=lambda r: (r.area, r.statement))
    ordered = sorted((r for r in merged.values() if not is_internal(r.statement)),
                     key=lambda r: (r.area, r.statement))
    result.requirements = [Requirement(id=f"REQ-{n:04d}", kind=label(r.statement), **r.model_dump())
                           for n, r in enumerate(ordered, start=1)]
    cited = {c for r in [*result.requirements, *result.internal] for c in r.cites}
    result.uncited_items = sum(1 for i in sources.items if i.id not in cited)
    return result


def render_requirements_md(reqs: RequirementList, sources: RequirementSources) -> str:
    by_id = sources.by_id()
    out = [f"# Existing requirements: {reqs.project} @ {reqs.commit[:12]}", "",
           f"{len(reqs.requirements)} requirements from {len(sources.items)} source items in {reqs.batches} batches; "
           f"{reqs.uncited_items} source items are not cited by any requirement. "
           f"{len(reqs.internal)} more statements name private code and are kept apart "
           "(requirements.json -> internal). Labels: "
           + ", ".join(f"{sum(r.kind == k for r in reqs.requirements)} {k}" for k in ("feature", "fix", "vague"))
           + " (fix = bug fix or change, vague = says only \"works correctly\" or \"exists\")."]
    if reqs.failed:
        out += ["", f"**Incomplete:** {len(reqs.failed)} batch(es) failed: "
                + "; ".join(f"batch {f.batch} ({f.items} items)" for f in reqs.failed)]
    area = None
    for r in reqs.requirements:
        if r.area != area:
            area = r.area
            out += ["", f"## `{area}`", ""]
        where = ", ".join(f"{c} ({by_id[c].pointer})" if c in by_id else c for c in r.cites)
        out.append(f"- **{r.id}** {r.statement}  \n  Sources: {where}")
    return "\n".join(out) + "\n"


# ---- place "general" requirements by the names they mention (plain code, 3 Dec) -------------------------

_TICKED = re.compile(r"`@?([A-Za-z_][\w.]*)(?:\(\))?")


def place_general(reqs: RequirementList, module_texts: dict[str, str], package: str) -> int:
    """Lesson (3 Dec): 108 of 973 features sat in "general" (they come from the docs, which have no source
    file), though most name what they are about: `flag_value`, `envvar`, `@click.command()`. Each such
    requirement goes to the public module where its ticked names are defined or used most; when no module is
    clearly first (at least 2x the next one), it stays "general". Returns how many were moved."""
    words: dict[str, re.Pattern] = {}
    moved = 0
    for r in reqs.requirements:
        if r.area != "general":
            continue
        ticked = _TICKED.findall(r.statement)
        named_module = [t for t in ticked if t in module_texts and t != package]
        if len(set(named_module)) == 1:          # `click.testing`: the module itself is named
            r.area = named_module[0]
            moved += 1
            continue
        all_code = "\n".join(module_texts.values())
        # only names the package really has: a def / class, or a parameter (`flag_value: ...`, `count=...`)
        names = {n for n in (t.split(".")[-1] for t in ticked) if n and n != package and re.search(
            rf"^\s*(?:def|class) {re.escape(n)}\b|[(,]\s*{re.escape(n)}\s*[:=]|^\s+{re.escape(n)}\s*:",
            all_code, re.M)}
        if not names:
            continue
        score: dict[str, int] = {}
        for mod, text in module_texts.items():
            total = 0
            for n in names:
                pat = words.setdefault(n, re.compile(rf"(?<![\w.]){re.escape(n)}\b|\.{re.escape(n)}\b"))
                defined = re.search(rf"^\s*(?:def|class) {re.escape(n)}\b", text, re.M)
                total += len(pat.findall(text)) + (50 if defined else 0)
            if total:
                score[mod] = total
        ranked = sorted(score.items(), key=lambda kv: -kv[1])
        if ranked and (len(ranked) == 1 or ranked[0][1] >= 2 * ranked[1][1]):
            r.area = ranked[0][0]
            moved += 1
    return moved
