"""The Reviewer of M1: is what the Reader wrote TRUE? It reads every feature next to the real code.

The Reader reads documents, descriptions and tests, and these can be old or wrong. Here one AI call per batch sees the
features together with the code they are linked to, and answers for each one:

  true     the code does it; the proof is one line of code for each thing the sentence says
  wrong    the code does something else: a corrected sentence, and one line of code as the proof
  unclear  the code shown does not decide it; the sentence stays as it is and is marked

Plain code accepts a proof only if it finds that line in the code that was shown. The place of the proof also makes the
link between feature and code exact. When all the code fits in one request, the Reviewer sees the WHOLE project: it can
then also judge "nothing is saved" and take sentences without support out of the summary. It only checks; the list
itself is written before this, by another call (final_list.py). A corrected feature keeps its first sentence in
`original`, and every review is saved in feature-check.json, so a person can check it.
What is MISSING in the project is not asked here: that is M2.
"""

from __future__ import annotations

import ast
import re
import textwrap
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from evobench.m1_reverse_engineering.feature_index import PLACES, Feature, FeatureIndex
from evobench.m1_reverse_engineering.final_list import whole_code
from evobench.m1_reverse_engineering.reader import ReaderSummary, Requirement, RequirementList, label
from evobench.m1_reverse_engineering.req_sources import RequirementSources
from evobench.shared.agent_runner import ask_checked, load_prompt
from evobench.shared.llm.base import LLMClient
from evobench.shared.textio import read_text

BLOCK_CHARS = 6_000       # code shown of one function or class
BATCH_CHARS = 60_000      # about 15k tokens per call
BATCH_CLAIMS = 15         # statements per call when the whole project is shown (8: 70% more tokens, little faster)
MAX_PROOFS = 6
PROOF_LINES = 3           # lines kept of one proof
MIN_PROOF = 4             # letters of a proof, without spaces
NOT = re.compile(r"\b(no|not|nothing|never|none|only)\b", re.I)   # a sentence that says something does not happen


class Review(BaseModel):
    id: str
    verdict: Literal["true", "wrong", "unclear"]
    proofs: list[str] = Field(default_factory=list)   # lines copied from the code shown, one per thing it says
    correction: str = ""                       # only for "wrong"


class CheckAnswer(BaseModel):
    reviews: list[Review]


class Proof(BaseModel):
    where: str                                 # "calc.py:9"
    proof: str


class SavedReview(BaseModel):
    id: str
    verdict: Literal["true", "wrong", "unclear"]
    text: str                                  # the sentence that was checked
    correction: str = ""
    proof: str = ""                            # the first proof line ...
    where: str = ""
    node: str = ""                             # ... and the function or class it is in
    more: list[Proof] = Field(default_factory=list)


class FeatureCheck(BaseModel):
    reviews: list[SavedReview] = Field(default_factory=list)
    not_checked: list[str] = Field(default_factory=list)   # ids of batches without an accepted answer


@dataclass
class Claim:
    id: str
    text: str
    nodes: list[str]


@dataclass
class Batch:
    claims: list[Claim]
    code: dict[str, str]                       # node id -> the code shown
    whole: bool = False                        # `code` is all the code of the project


def _squeeze(text: str) -> str:
    return re.sub(r"\s+", "", text)


def description_lines(text: str) -> set[int]:
    """Lines that prove nothing: docstrings and comments (they can be old or wrong), and the name line of a function or
    class. A name line with a default value or a parent class does say something, so it counts."""
    out = {n for n, line in enumerate(text.splitlines(), start=1) if line.lstrip().startswith("#")}
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return out
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) \
                and ast.get_docstring(node, clean=False) is not None:
            out |= set(range(node.body[0].lineno, node.body[0].end_lineno + 1))
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            says = [*node.args.defaults, *filter(None, node.args.kw_defaults)]
        else:
            says = node.bases if isinstance(node, ast.ClassDef) else [node]
        if not says:
            out |= set(range(node.lineno, node.body[0].lineno))
    return out


class Checker:
    def __init__(self, index: FeatureIndex, root: Path, summary: ReaderSummary | None = None):
        self.index, self.root = index, root
        self._lines: dict[str, list[str]] = {}
        self._described: dict[str, set[int]] = {}
        self.claims = [Claim(f.id, f.statement, self._shown(f)) for f in index.features.values()]
        if summary and index.code.embedder:
            index.code.embedder.embed([c.text for c in summary.capabilities])   # one call for all, rank() reuses it
        for number, cap in enumerate(summary.capabilities if summary else [], start=1):
            inside = [n.id for n in index.graph.nodes if n.module in cap.modules and n.id in index.code.words]
            ranked = index.code.rank(cap.text, ids=inside) if inside else []
            self.claims.append(Claim(f"CAP-{number}", cap.text, [i for i, _ in ranked[:PLACES]]))
        self.whole = whole_code(index.graph, root)
        if self.whole and summary:
            self.claims += [Claim(f"SUM-{n}", s, []) for n, s in enumerate(sentences(summary.purpose), start=1)]

    @staticmethod
    def _shown(f: Feature) -> list[str]:
        """A certain place is enough; otherwise the two best (a third one doubled the cost on a big project)."""
        sure = [p.node for p in f.places if p.how in ("checked", "docstring")]
        return sure[:1] or [p.node for p in f.places[:2]]

    def code(self, node_id: str) -> str:
        n = self.index.graph.node(node_id)
        if n.path not in self._lines:
            self._lines[n.path] = read_text(self.root / n.path).splitlines()
        return "\n".join(self._lines[n.path][n.lineno - 1:n.end_lineno])[:BLOCK_CHARS]

    def batches(self) -> list[Batch]:
        """Features about the same code go together, so that code is paid for once."""
        if self.whole:
            parts = [self.claims[i:i + BATCH_CLAIMS] for i in range(0, len(self.claims), BATCH_CLAIMS)]
            return [Batch(p, self.whole, whole=True) for p in parts]

        def place(c: Claim):
            n = self.index.graph.node(c.nodes[0])
            return n.path, n.lineno, c.id
        out: list[Batch] = []
        size = 0
        for c in sorted((c for c in self.claims if c.nodes), key=place):
            new = {i: self.code(i) for i in c.nodes if not out or i not in out[-1].code}
            cost = len(c.text) + sum(map(len, new.values()))
            if not out or size + cost > BATCH_CHARS:
                out.append(Batch([], {}))
                size, new = 0, {i: self.code(i) for i in c.nodes}
                cost = len(c.text) + sum(map(len, new.values()))
            out[-1].claims.append(c)
            out[-1].code.update(new)
            size += cost
        return out

    def find(self, proof: str, batch: Batch, first: list[str]) -> tuple[str, int, str] | None:
        """The exact code (smallest function or class), line and source text of a proof; the feature's own code is
        tried first. Lines that prove nothing are left out of the text."""
        want = _squeeze(proof)
        if len(want) < MIN_PROOF:
            return None
        for node_id in [*first, *(i for i in batch.code if i not in first)]:
            text = batch.code[node_id] if node_id in batch.code else self.code(node_id)
            node, squeezed = self.index.graph.node(node_id), _squeeze(text)
            if node.path not in self._described:
                self._described[node.path] = description_lines(read_text(self.root / node.path))
            at = squeezed.find(want)
            while at >= 0:
                seen, lines = 0, []
                for number, line in enumerate(text.splitlines(), start=node.lineno):
                    start, seen = seen, seen + len(_squeeze(line))
                    if max(start, at) < min(seen, at + len(want)) and number not in self._described[node.path]:
                        lines.append((number, line))
                if lines:
                    number = lines[0][0]
                    shown = textwrap.dedent("\n".join(ln for _, ln in lines[:PROOF_LINES])).strip()
                    inside = [n for n in self.index.graph.nodes if n.path == node.path and n.id in self.index.code.words
                              and n.lineno <= number <= n.end_lineno]
                    return min(inside, key=lambda n: n.end_lineno - n.lineno, default=node).id, number, shown
                at = squeezed.find(want, at + 1)
        return None

    def seen(self, proof: str, batch: Batch, first: list[str]) -> bool:
        """The proof's text is in the code shown at all (find() also leaves out lines that prove nothing)."""
        want = _squeeze(proof)
        return len(want) >= MIN_PROOF and any(
            want in _squeeze(batch.code[i] if i in batch.code else self.code(i))
            for i in [*first, *(i for i in batch.code if i not in first)])

    def problems(self, batch: Batch, answer: CheckAnswer) -> list[str]:
        claims = {c.id: c for c in batch.claims}
        ids = [r.id for r in answer.reviews]
        out = [f"no review for {i}" for i in claims if i not in ids]
        out += [f"{i} was not asked" for i in sorted(set(ids) - set(claims))]
        out += [f"more than one review for {i}" for i in sorted({i for i in ids if ids.count(i) > 1})]
        for r in answer.reviews:
            if r.id not in claims or r.verdict == "unclear":
                continue
            if r.verdict == "true" and not r.proofs and batch.whole and NOT.search(claims[r.id].text):
                continue                                     # nothing happens: no line can show that (see apply)
            if not 1 <= len(r.proofs) <= MAX_PROOFS:
                out.append(f"{r.id}: give 1 to {MAX_PROOFS} proofs, got {len(r.proofs)}")
            for p in r.proofs:
                if self.find(p, batch, claims[r.id].nodes) is None:
                    if self.seen(p, batch, claims[r.id].nodes):      # it is there, but on a line that proves nothing
                        out.append(f"{r.id}: the proof {p[:80]!r} is a function or class name line, a docstring or a "
                                   "comment; these prove nothing: copy a line from the body that runs")
                    else:
                        out.append(f"{r.id}: the proof {p[:80]!r} is not in the code shown; copy the line character "
                                   "for character (or use \"unclear\")")
            if r.verdict == "wrong" and (not 10 <= len(r.correction) <= 400 or r.correction == claims[r.id].text):
                out.append(f"{r.id}: 'wrong' needs a corrected sentence (10 to 400 characters)")
        return out

    def ask(self, client: LLMClient, batch: Batch) -> list[SavedReview]:
        code = "\n\n".join(f"### {i} ({self.index.graph.node(i).path})\n{text}" for i, text in batch.code.items())
        said = "\n".join(f"- {c.id}: {c.text}" + (f" [code: {', '.join(c.nodes)}]" if c.nodes else "")
                         for c in batch.claims)
        if batch.whole:
            code = "This is ALL the code of the project.\n\n" + code
        answer = ask_checked(client, agent="reviewer", system=load_prompt("feature_check"),
                             prompt=f"CODE:\n\n{code}\n\nSTATEMENTS ({len(batch.claims)}):\n{said}\n",
                             schema=CheckAnswer, check=lambda a: self.problems(batch, a))
        claims = {c.id: c for c in batch.claims}
        out = []
        for r in answer.value.reviews:
            places: dict[str, tuple[str, str]] = {}                  # line -> (function, proof): each line once
            for p in r.proofs if r.verdict != "unclear" else []:
                node, line, text = self.find(p, batch, claims[r.id].nodes)
                if not any(node == n and text in t for n, t in places.values()):
                    places.setdefault(f"{self.index.graph.node(node).path}:{line}", (node, text))
            first, *rest = places.items() or [("", ("", ""))]
            out.append(SavedReview(id=r.id, verdict=r.verdict, text=claims[r.id].text, correction=r.correction,
                                   where=first[0], node=first[1][0], proof=first[1][1],
                                   more=[Proof(where=w, proof=p) for w, (_, p) in rest]))
        return out


def sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]


def _document_line(req: Requirement, sources: RequirementSources, root: Path) -> tuple[str, str]:
    """("README.md:3", the line) of the document that says it: the cited line with the most words of the statement."""
    by_id, want = sources.by_id(), set(re.findall(r"\w+", req.statement.lower()))
    best = (0, "", "")
    for c in req.cites:
        if c.startswith("doc:") and c in by_id:
            path, _, start = by_id[c].pointer.rpartition(":")
            lines = read_text(root / path).splitlines() if (root / path).exists() else []
            size = len(by_id[c].text.splitlines()) + 5          # the heading and empty lines are not in the text
            for number, line in enumerate(lines[int(start) - 1:int(start) - 1 + size], start=int(start)):
                shared = len(want & set(re.findall(r"\w+", line.lower())))
                if shared > best[0]:
                    best = (shared, f"{path}:{number}", line.strip())
    return best[1:]


def apply(reviews: list[SavedReview], reqs: RequirementList, summary: ReaderSummary | None,
          sources: RequirementSources | None = None, root: Path | None = None) -> None:
    """Writes the verdicts into the features and the summary: corrected sentences, forgotten features, and document
    lines for what the code cannot show. Summary sentences without support are left out (they stay in the reviews)."""
    by_id = {r.id: r for r in reqs.requirements}
    if summary and (about := [r for r in reviews if r.id.startswith("SUM-")]):
        kept = [r.correction if r.verdict == "wrong" else r.text
                for r in sorted(about, key=lambda r: int(r.id[4:])) if r.verdict != "unclear"]
        summary.purpose = " ".join(kept) or summary.purpose
    for r in reviews:
        if r.id in by_id:
            req = by_id[r.id]
            req.checked = "corrected" if r.verdict == "wrong" else r.verdict
            req.code = r.node
            if r.node:
                req.cites = req.cites or [f"code:{r.node}"]
                req.area = r.node.split(":")[0] if req.area == "general" else req.area
            if r.verdict == "wrong":
                req.original = req.original or req.statement
                req.statement = r.correction
                req.kind = label(req.statement)
            if r.verdict == "true" and not r.where and sources and root:
                r.where, r.proof = _document_line(req, sources, root)   # "nothing is saved": the document says it
            if r.verdict == "unclear" and sources and root:
                r.where, r.proof = _document_line(req, sources, root)
                req.checked = "documented" if r.where else "unclear"
        elif summary and r.verdict == "wrong" and r.id.startswith("CAP-"):
            summary.capabilities[int(r.id.removeprefix("CAP-")) - 1].text = r.correction
