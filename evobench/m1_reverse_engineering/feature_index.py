"""Feature index: every existing feature of the project linked to the exact code that does it, searchable by meaning.

Works for any Python project the scanner can read; nothing in here knows about click.

  1. Facts (plain code). Each feature cites its sources (docstring, test, doc section, changelog line). A docstring
     names its own function. A test names the functions it really runs (measured), a doc line the names it mentions.
  2. Meaning (embeddings, optional). They only ORDER the candidates from step 1, so a link always rests on a fact.
     When a feature has no candidates at all, the closest code is taken and marked "similar" (a guess).
  3. search(text): the features and the code closest to an idea, with file and line. Similar is not the same:
     whether the idea really exists is decided by the reviewer, who reads only these few places.

Without an `embedding:` model in the settings, everything still works with word matching.
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from evobench.m1_reverse_engineering import code_graph as cg
from evobench.m1_reverse_engineering.reader import RequirementList
from evobench.m1_reverse_engineering.req_sources import RequirementSources
from evobench.shared.llm.embeddings import Embedder, similarity
from evobench.shared.textio import read_text, write_text

NODE_CHARS = 600          # text of one function / class that is compared: its name, signature and first lines
PLACES = 3                # code places kept per feature
MAX_CANDIDATES = 60
How = Literal["checked", "docstring", "test", "named", "similar"]


class Place(BaseModel):
    node: str
    path: str
    line: int
    how: How              # checked = proved by the Reviewer; docstring = certain;
    #                       test / named = a fact narrowed it down; similar = a guess


class Feature(BaseModel):
    id: str
    statement: str
    area: str
    places: list[Place]
    checked: str = ""     # what the Reviewer said: true, corrected, unclear (empty: not checked)


class Hit(BaseModel):
    id: str
    text: str
    score: float
    where: list[str]      # "src/click/core.py:2702 (click.core:Option)"


def _stem(w: str) -> str:
    for suffix in ("ing", "ed", "es", "s"):
        if len(w) > 4 and w.endswith(suffix):
            return w[: -len(suffix)]
    return w


def _words(text: str) -> set[str]:
    """Words, with names split up (getDefaultMap, get_default_map -> get default map). No list of "unimportant" words:
    a word that is everywhere in THIS project counts for almost nothing by itself (idf)."""
    text = re.sub(r"(?<=[a-z0-9])(?=[A-Z])|[_.:]", " ", text).lower()
    return {_stem(w) for w in re.findall(r"[a-z][a-z0-9]+", text) if len(w) > 2}


class _Space:
    """Scores a query against a fixed list of texts: by meaning, by rare shared words, or both (ranks merged)."""

    def __init__(self, texts: dict[str, str], embedder: Embedder | None):
        self.ids = list(texts)
        self.words = {i: _words(t) for i, t in texts.items()}
        df = Counter(w for ws in self.words.values() for w in ws)
        self.idf = {w: math.log(1 + len(texts) / c) for w, c in df.items()}
        self.embedder = embedder
        self.vectors = dict(zip(self.ids, embedder.embed(list(texts.values())), strict=True)) if embedder else {}

    def by_words(self, query: str, ids=None) -> dict[str, float]:
        q = _words(query)
        return {i: sum(self.idf[w] for w in sorted(q & self.words[i])) / math.sqrt(4 + len(self.words[i]))
                for i in (ids or self.ids)}

    def by_meaning(self, query: str, ids=None) -> dict[str, float]:
        v = self.embedder.embed([query])[0]
        return {i: similarity(v, self.vectors[i]) for i in (ids or self.ids)}

    def rank(self, query: str, mode: str = "both", ids=None) -> list[tuple[str, float]]:
        runs = []
        if mode in ("words", "both") or not self.embedder:
            runs.append(self.by_words(query, ids))
        if mode in ("meaning", "both") and self.embedder:
            runs.append(self.by_meaning(query, ids))
        score: dict[str, float] = defaultdict(float)
        for run in runs:
            for place, (i, _) in enumerate(sorted(run.items(), key=lambda kv: (-kv[1], kv[0]))):
                score[i] += 1 / (20 + place)
        return sorted(score.items(), key=lambda kv: (-kv[1], kv[0]))


def node_texts(graph: cg.CodeGraph, root: Path) -> dict[str, str]:
    files: dict[str, list[str]] = {}
    out = {}
    has_code = {n.module for n in graph.nodes if n.kind != "module"}
    for n in graph.nodes:
        if n.kind == "module" and (n.module in has_code or n.path.endswith("__init__.py")):
            continue                       # a script without functions is compared as one piece
        lines = files.setdefault(n.path, read_text(root / n.path).splitlines())
        body = re.sub(r"\s+", " ", "\n".join(lines[n.lineno - 1:n.end_lineno]))
        out[n.id] = f"{n.id.replace(':', ' ')}: {body}"[:NODE_CHARS]
    return out


class FeatureIndex:
    def __init__(self, graph: cg.CodeGraph, root: Path, reqs: RequirementList, sources: RequirementSources,
                 tests_map: dict[str, list[str]] | None = None, embedder: Embedder | None = None):
        self.graph = graph
        self.sources = sources.by_id()
        self.tests_map = tests_map or {}
        self.runs: dict[str, list[str]] = defaultdict(list)      # test -> functions it runs
        for fn, tests in self.tests_map.items():
            for t in tests:
                self.runs[t.split("[")[0]].append(fn)
        self.code = _Space(node_texts(graph, root), embedder)
        self.reqs = {r.id: r for r in reqs.requirements}
        self.said = _Space({r.id: r.statement for r in reqs.requirements}, embedder)
        self._features: dict[str, Feature] | None = None

    # ------------------------------------------------------------ linking
    def _place(self, node_id: str, how: How) -> Place:
        n = self.graph.node(node_id)
        return Place(node=node_id, path=n.path, line=n.lineno, how=how)

    def candidates(self, cites: list[str]) -> dict[str, How]:
        """Code the feature's own sources point to (facts only)."""
        out: dict[str, How] = {}

        def add(ids, how: How):
            for i in ids:
                if i in self.code.words and i not in out:
                    out[i] = how
        for c in cites:
            kind, _, node = c.partition(":")
            if kind in ("docstring", "code"):
                add([node], "docstring")
                if ":" not in node:                            # a whole file: the code in it
                    add([n.id for n in self.graph.nodes if n.module == node], "named")
        for c in cites:
            if c.startswith("test:"):
                ran = set(self.runs.get(c.removeprefix("test:").split("[")[0], []))
                add(sorted(ran, key=lambda f: (len(self.tests_map[f]), f))[:MAX_CANDIDATES], "test")
            if not c.startswith("docstring:") and c in self.sources:
                add(self.sources[c].objects, "named")
        return out

    def _link(self, req) -> Feature:
        cands = self.candidates(req.cites)
        sure = [i for i, how in cands.items() if how == "docstring"]
        rest = [i for i in cands if i not in sure]
        if sure:
            chosen = [self._place(i, "docstring") for i in sure[:PLACES]]
        elif rest:
            chosen = [self._place(i, cands[i]) for i, _ in self.code.rank(req.statement, ids=rest)[:PLACES]]
        else:
            chosen = [self._place(i, "similar") for i, _ in self.code.rank(req.statement)[:1]]
        if req.code in self.code.words:
            chosen = [self._place(req.code, "checked"), *(p for p in chosen if p.node != req.code)][:PLACES]
        return Feature(id=req.id, statement=req.statement, area=req.area, places=chosen, checked=req.checked)

    @property
    def features(self) -> dict[str, Feature]:
        if self._features is None:
            self._features = {i: self._link(r) for i, r in self.reqs.items()}
        return self._features

    # ------------------------------------------------------------ questions
    def where(self, places: list[Place]) -> list[str]:
        return [f"{p.path}:{p.line} ({p.node})" for p in places]

    def search_features(self, text: str, limit: int = 5, mode: str = "both") -> list[Hit]:
        return [Hit(id=i, text=self.reqs[i].statement, score=round(s, 4), where=self.where(self.features[i].places))
                for i, s in self.said.rank(text, mode)[:limit]]

    def search_code(self, text: str, limit: int = 5, mode: str = "both") -> list[Hit]:
        return [Hit(id=i, text=i, score=round(s, 4), where=self.where([self._place(i, "similar")]))
                for i, s in self.code.rank(text, mode)[:limit]]

    def impact(self, node_id: str, depth: int = 2) -> dict:
        """What can break when this code changes: dependent code, its files, and the existing tests that run it."""
        reach = self.graph.impact(node_id, depth)
        n = self.graph.node(node_id)
        own = [node_id, *(self.graph.members(node_id) if n and n.kind == "class" else [])]
        return {"code": reach, "files": sorted({self.graph.node(i).path for i in reach if self.graph.node(i)}),
                "tests": sorted({t for i in own for t in self.tests_map.get(i, [])})}

    def save(self, path: Path) -> None:
        write_text(path, json.dumps([f.model_dump() for f in self.features.values()], indent=1, ensure_ascii=False))


def load(target, settings=None, cache_dir: Path | None = None) -> FeatureIndex:
    """The index of the target's base commit (needs `scan` and `understand` first). Embeddings are saved, so after
    the first time only changed text is paid for."""
    from evobench.m1_reverse_engineering.source import checkout
    from evobench.shared.config import CACHE_DIR

    cache_dir = Path(cache_dir or CACHE_DIR)
    folder = cache_dir / "understand" / f"{target.name}-{target.base_commit[:12]}"
    choice = getattr(settings, "embedding", None)
    return FeatureIndex(
        cg.load_or_build(target, cache_dir), checkout(target, target.base_commit),
        RequirementList.model_validate_json(read_text(folder / "requirements.json")),
        RequirementSources.model_validate_json(read_text(folder / "requirement-sources.json")),
        cg.load_tests_map(target, cache_dir), Embedder(choice) if choice else None)
