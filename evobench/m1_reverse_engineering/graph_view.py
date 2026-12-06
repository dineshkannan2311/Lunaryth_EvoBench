"""graph.html: the code graph as ONE page a person can open (no internet, no server).

A drawn map of features, code and new ideas, and a search.
Search a function or a feature -> its file and line, who uses it, what it uses, what else can break, and how many
existing tests run it. Made from the same graph the agents use, so people and agents see the same facts.
The page itself is graph_view.html; this module only fills in the data.
"""

from __future__ import annotations

import json
from pathlib import Path

from evobench.m1_reverse_engineering.code_graph import CodeGraph
from evobench.shared.textio import read_text, write_text

PAGE = Path(__file__).with_suffix(".html")
KINDS = ("calls", "creates", "uses", "refers", "runs", "inherits")


def render(graph: CodeGraph, features: list[dict] | None = None, extra: dict | None = None) -> str:
    # A file is shown when it runs code itself, outside every function (a script that ends with `main()`).
    shown = [n for n in graph.nodes if n.kind != "module" or graph.out(n.id, "refers")]
    ids = {n.id for n in shown}
    if not shown:
        return "<!doctype html><title>Code graph</title><p>This project has no functions or classes."
    nodes = {}
    for n in sorted(shown, key=lambda n: n.id):
        nodes[n.id] = {
            "kind": n.kind, "path": n.path, "line": n.lineno, "tests": n.tests,
            "in": sorted({x for k in KINDS for x in graph.into(n.id, k) if x in ids}),
            "out": sorted({x for k in KINDS for x in graph.out(n.id, k) if x in ids}),
            "impact": [x for x in graph.impact(n.id) if x in ids],
        }
    start = max(nodes, key=lambda i: (len(nodes[i]["in"]) + len(nodes[i]["out"]), i))
    features = [{**f, "places": [p for p in f["places"] if p["node"] in nodes]} for f in features or []]
    extra = extra or {"risk": {}, "seen": [], "ideas": []}
    ideas = [{**i, "near": [x for x in i["near"] if x in nodes]} for i in extra["ideas"]]
    data = json.dumps({"nodes": nodes, "risk": extra["risk"], "seen": extra["seen"], "ideas": ideas,
                       "features": features, "start": start,
                       "links": sum(e.kind != "contains" for e in graph.edges)}, ensure_ascii=False)
    title = f"Code graph of {graph.project}".replace("<", "")
    # "<" in the data would be read as a tag by the browser: write it as its JSON code instead.
    return read_text(PAGE).replace("__TITLE__", title).replace("__DATA__", data.replace("<", "\\u003c"))


def save(graph: CodeGraph, folder: Path) -> Path:
    """Writes graph.html, with the known features when `understand` has made them and the facts of the atlas."""
    from evobench.m1_reverse_engineering import atlas

    features, book = folder / "feature-graph.json", folder / atlas.FILE
    write_text(folder / "graph.html", render(graph, json.loads(read_text(features)) if features.exists() else None,
                                             atlas.page_data(book) if book.exists() else None))
    return folder / "graph.html"
