"""The Reader's list of what a SMALL project does, in one AI call that sees the documents, tests and ALL the code.

A small project (all code and all source items fit in one call) does not need the first pass in pieces: one call writes
the final list at once, one thing per sentence, plain words, every fact once, plus what only the code shows. Plain code
checks that every source item is used or left out with a reason. Nothing in the list is trusted yet: the Reviewer
(feature_check.py) checks every sentence after this. A bigger project uses reader.run_requirements (in pieces).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from evobench.m1_reverse_engineering.code_graph import CodeGraph
from evobench.m1_reverse_engineering.reader import Requirement, RequirementList, label, render_item
from evobench.m1_reverse_engineering.req_sources import RequirementSources
from evobench.shared.agent_runner import AgentRecord, ask_checked, load_prompt
from evobench.shared.llm.base import LLMClient
from evobench.shared.textio import read_text

WHOLE_CHARS = 60_000      # about 15k tokens: a project up to this size is shown whole
SOURCE_CHARS = 60_000     # documents, descriptions and test names shown with it (itsdangerous: 49,000)
MAX_WORDS = 25            # of one sentence
ALREADY = re.compile(r"\b(already|covered|repeats?|duplicates?|same as|included)\b", re.I)


class Item(BaseModel):
    text: str
    sources: list[str] = Field(default_factory=list)      # ids of the source items it comes from; empty = only code


class LeftOut(BaseModel):
    id: str
    why: str


class FinalList(BaseModel):
    kind: Literal["program", "library"]
    summary: list[str]
    items: list[Item]
    left_out: list[LeftOut] = Field(default_factory=list)


class SavedList(BaseModel):
    answer: FinalList
    record: AgentRecord


def project_kind(target, cache_dir: Path | None = None) -> Literal["program", "library"]:
    """"program" (people run it and type) or "library" (people write code with it), as the final list says. A big
    project has no final list: "library", as click."""
    from evobench.shared.config import CACHE_DIR

    path = Path(cache_dir or CACHE_DIR) / "understand" / f"{target.name}-{target.base_commit[:12]}" / "final-list.json"
    try:
        kind = json.loads(read_text(path))["answer"]["kind"]
    except Exception:  # noqa: BLE001 - no list (yet)
        return "library"
    return "program" if kind == "program" else "library"


def whole_code(graph: CodeGraph, root: Path) -> dict[str, str]:
    """Module id -> its text, when all the code of the project fits in one AI call; otherwise nothing."""
    files = {n.id: read_text(root / n.path) for n in graph.nodes if n.kind == "module"}
    return files if sum(map(len, files.values())) <= WHOLE_CHARS else {}


def fits(graph: CodeGraph, root: Path, sources: RequirementSources) -> bool:
    return bool(whole_code(graph, root)) and sum(map(len, map(render_item, sources.items))) <= SOURCE_CHARS


def code_names(graph: CodeGraph) -> set[str]:
    """Names a person who only runs the program does not know. "add_task" is code; "add" is also a normal word."""
    names = {n.id.split(":")[-1].split(".")[-1] for n in graph.nodes if n.kind != "module"}
    return {n for n in names if "_" in n.strip("_")}


def problems(answer: FinalList, shown: set[str], names: set[str]) -> list[str]:
    """Only DOCUMENTS must be accounted for: a lost README fact ("needs Python 3.7") is a real loss. A change-log line,
    test name or description that the list does not name is only marked as not used (163 sources of itsdangerous made
    GPT-5 fail 3 tries in a row when every one had to be named)."""
    used = {s for i in answer.items for s in i.sources}
    left = {x.id for x in answer.left_out}
    docs = {i for i in shown if i.startswith("doc:")}
    out = [f"unknown id {i}: copy ids exactly from the SOURCE ITEMS" for i in sorted((used | left) - shown)]
    out += [f"{i} is lost: name it in `sources` of an item, or in `left_out`" for i in sorted(docs - used - left)]
    out += [f"{x.id}: what is already in an item is no reason to leave it out; put {x.id} in `sources` of that item"
            for x in answer.left_out if x.id in docs and ALREADY.search(x.why)]
    if not answer.items:
        out.append("no items")
    if not 2 <= len(answer.summary) <= 5:
        out.append(f"`summary` needs 2 to 5 sentences, got {len(answer.summary)}")
    texts = [i.text for i in answer.items]
    out += [f"two times the same item: {t!r}" for t in sorted({t for t in texts if texts.count(t) > 1})]
    for t in texts + answer.summary:
        if len(t) < 10 or len(t.split()) > MAX_WORDS:
            out.append(f"{t[:60]!r}: one thing per sentence, at most {MAX_WORDS} words")
        own_words = re.sub(r'"[^"]*"', "", t)               # a message in quotes is what the person really sees
        found = sorted(w for w in set(re.findall(r"\w+", own_words)) if w in names)
        if answer.kind == "program" and found:
            out.append(f"{t[:60]!r}: a person who uses the program does not know {', '.join(found)}; say what they see")
    return out


def write(client: LLMClient, graph: CodeGraph, root: Path, sources: RequirementSources) -> SavedList | None:
    """None when the project is too big for one call."""
    if not fits(graph, root, sources):
        return None
    code = whole_code(graph, root)
    prompt = ("SOURCE ITEMS:\n\n" + ("\n".join(map(render_item, sources.items)) or "none")
              + "\n\nALL THE CODE:\n\n" + "\n\n".join(f"### {i}\n{text}" for i, text in code.items()) + "\n")
    shown, names = {i.id for i in sources.items}, code_names(graph)
    answer = ask_checked(client, agent="reader", system=load_prompt("final_list"), prompt=prompt, schema=FinalList,
                         check=lambda a: problems(a, shown, names))
    return SavedList(answer=answer.value, record=answer.record)


def requirements(saved: SavedList, sources: RequirementSources, project: str, commit: str) -> RequirementList:
    """The list as requirements. The area is the module of the code its sources name; the Reviewer sets it later
    from the proof when there is none."""
    by_id = sources.by_id()
    out = []
    for number, item in enumerate(saved.answer.items, start=1):
        modules = [o.split(":")[0] for s in item.sources if s in by_id for o in by_id[s].objects]
        out.append(Requirement(id=f"REQ-{number:04d}", statement=item.text, kind=label(item.text),
                               area=modules[0] if modules else "general", cites=sorted(set(item.sources))))
    used = {s for i in saved.answer.items for s in i.sources}
    return RequirementList(project=project, commit=commit, requirements=out, batches=1, records=[saved.record],
                           uncited_items=sum(i.id not in used for i in sources.items))
