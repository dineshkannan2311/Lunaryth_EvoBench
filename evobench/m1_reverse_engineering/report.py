"""report.html: the result of M1 on one page a person can read (no AI, no internet). Each requirement once, with its
status and the line that proves it. The same list is printed by `understand`. The data comes from the saved files."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from html import escape
from pathlib import Path

from evobench.shared.textio import read_text, write_text

STATUS = {"true": "Proved by the code", "corrected": "Corrected, then proved", "documented": "Only in the documents",
          "unclear": "Not proved", "": "Not checked"}
MARK = {"true": "✓", "corrected": "✎", "documented": "¶", "unclear": "?", "": "–"}
MANY = 40                 # functions listed on the page (a big project: the ones most code depends on)

_STYLE = """
:root { --bg: #f7f8f8; --card: #fff; --ink: #1c2526; --dim: #5d6b6d; --line: #d5dcdc; --ok: #0f766e; --ask: #b45309 }
@media (prefers-color-scheme: dark) {
  :root { --bg: #141a1b; --card: #1d2526; --ink: #e6ecec; --dim: #9aa9ab; --line: #334042;
          --ok: #2dd4bf; --ask: #fbbf24 }
}
* { box-sizing: border-box }
body { margin: 0; background: var(--bg); color: var(--ink); font: 16px/1.55 system-ui, sans-serif }
main { max-width: 1000px; margin: 0 auto; padding: 28px 20px 60px }
h1 { font-size: 28px; margin: 0 0 6px } h2 { font-size: 19px; margin: 34px 0 10px }
p { max-width: 70ch; margin: 0 0 10px } .dim, small { color: var(--dim) }
table { width: 100%; border-collapse: collapse; background: var(--card); border: 1px solid var(--line) }
th, td { text-align: left; vertical-align: top; padding: 10px 12px; border-bottom: 1px solid var(--line) }
th { font-size: 14px; color: var(--dim); font-weight: 600 }
code { font: 13px/1.5 ui-monospace, Consolas, monospace; white-space: pre-wrap; overflow-wrap: anywhere;
       display: block }
.status { white-space: nowrap } .true, .corrected { color: var(--ok) } .unclear, .documented { color: var(--ask) }
td.num { font-variant-numeric: tabular-nums } a { color: var(--ok) }
@media (max-width: 720px) {
  thead { display: none } tr { display: block; padding: 8px 0; border-bottom: 1px solid var(--line) }
  td { display: block; border: 0; padding: 3px 12px }
  td[data-name]::before { content: attr(data-name) ": "; color: var(--dim) }
}
"""


def _load(folder: Path, name: str, empty):
    return json.loads(read_text(folder / name)) if (folder / name).exists() else empty


def requirements(folder: Path) -> list[dict]:
    """Every requirement once: text, status, main place and proofs. In the order of the code; documents-only last."""
    said = {r["id"]: r for r in _load(folder, "feature-check.json", {"reviews": []})["reviews"]}
    places = {f["id"]: f["places"] for f in _load(folder, "feature-graph.json", [])}
    out = []
    for r in _load(folder, "requirements.json", {"requirements": []})["requirements"]:
        proof = said.get(r["id"], {})
        where = proof.get("where", "")
        if not where and r["checked"] == "" and places.get(r["id"]):
            where = f"{places[r['id']][0]['path']}:{places[r['id']][0]['line']}"
        proofs = [(where, proof.get("proof", "")), *((m["where"], m["proof"]) for m in proof.get("more", []))]
        proofs = [(w, p.strip()) for w, p in proofs if w]

        def place(p: tuple) -> tuple:
            path, _, line = p[0].rpartition(":")
            return path, int(line) if line.isdigit() else 0
        out.append({"text": r["statement"], "status": r["checked"], "where": where,
                    "proofs": sorted(proofs, key=place)})

    def order(r: dict):
        path, _, line = r["where"].rpartition(":")
        return r["status"] in ("documented", "unclear"), path, int(line) if line.isdigit() else 0
    return sorted(out, key=order)


def counts(reqs: list[dict]) -> str:
    found = [(STATUS[s], sum(r["status"] == s for r in reqs)) for s in STATUS]
    return ", ".join(f"{n} {name[0].lower() + name[1:]}" for name, n in found if n)


def text(folder: Path, limit: int = 60) -> str:
    """The list for the terminal."""
    reqs = requirements(folder)
    out = [f"\nWhat the project does: {len(reqs)} requirements ({counts(reqs)})"]
    for r in reqs[:limit]:
        where = ", ".join(w for w, _ in r["proofs"])
        out.append(f"  {MARK[r['status']]} {r['text']}" + (f"  [{where}]" if where else ""))
    if len(reqs) > limit:
        out.append(f"  ... and {len(reqs) - limit} more, all in report.html")
    return "\n".join(out)


def _table(heads: list[str], rows: list[list[str]], classes: list[str]) -> str:
    head = "".join(f"<th>{h}</th>" for h in heads)
    body = "".join("<tr>" + "".join(f'<td class="{c}" data-name="{h}">{v}</td>' if h != heads[0] else f"<td>{v}</td>"
                                    for h, v, c in zip(heads, row, classes, strict=True)) + "</tr>\n" for row in rows)
    return f"<table><thead><tr>{head}</tr></thead><tbody>\n{body}</tbody></table>"


def render(folder: Path) -> str:
    pmap = _load(folder, "project-map.json", {})
    summary = _load(folder, "reader-summary.json", {"summary": {"purpose": ""}})["summary"]
    twin = _load(folder, "architecture.json", {"components": []})
    reqs = requirements(folder)
    name = escape(pmap.get("project", folder.name))
    out = [f"<h1>{name}</h1>", f"<p>{escape(summary['purpose'])}</p>"]

    cov = pmap.get("coverage")
    tests = f" Its own tests: {cov['tests_passed']} pass, {cov['tests_failed']} fail." if cov else ""
    out += [f"<h2>What it does: {len(reqs)} requirements</h2>",
            f'<p class="dim">{escape(counts(reqs).capitalize())}.{tests}</p>']
    rows = []
    for r in reqs:
        proof = "".join(f"<small>{escape(w)}</small>" + (f"<code>{escape(p)}</code>" if p else "")
                        for w, p in r["proofs"])
        rows.append([escape(r["text"]), f'<span class="{r["status"]}">{MARK[r["status"]]} {STATUS[r["status"]]}</span>',
                     proof or "none"])
    out.append(_table(["Requirement", "Status", "Proof"], rows, ["", "status", ""]))

    if len(twin["components"]) > 1:
        out += ["<h2>Its parts</h2>", _table(
            ["Part", "What it does"], [[escape(c["name"]), escape(c["responsibility"])] for c in twin["components"]],
            ["", ""])]
    with closing(sqlite3.connect(folder / "atlas.sqlite")) as db:
        code = db.execute("SELECT name, file, line, depend_on_it, tests, risk FROM code WHERE kind = 'function' "
                          "ORDER BY depend_on_it DESC, file, line LIMIT ?", (MANY,)).fetchall()
        total = db.execute("SELECT count(*) FROM code WHERE kind = 'function'").fetchone()[0]
    out += [f"<h2>Its code: {total} functions</h2>",
            f'<p class="dim">{"The " + str(MANY) + " that most code depends on. " if total > MANY else ""}'
            'See how they connect: <a href="graph.html">open the map</a>.</p>',
            '<p class="dim">Risk of a change. <b>High</b>: no test runs it, but people or other code use it. '
            "<b>Medium</b>: more code depends on it than tests run it. <b>Low</b>: the rest.</p>",
            _table(["Function", "Place", "Code that depends on it", "Tests that run it", "Risk of a change"],
                   [[f"<code>{escape(n)}</code>", escape(f"{f}:{ln}"), str(d), str(t), r]
                    for n, f, ln, d, t, r in code],
                   ["", "", "num", "num", ""])]
    models = _load(folder, "models-used.json", {})
    used = "; ".join(f"{agent}: {m['model']}" for agent, m in sorted(models.items()) if isinstance(m, dict))
    out.append(f'<p class="dim"><br><small>Made by EvoBench module 1. AI models: {escape(used) or "none"}. '
               "Plain code checked every proof line against the source.</small></p>")
    return ('<!doctype html>\n<html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<title>{name}: what it does</title><style>{_STYLE}</style></head><body><main>\n"
            + "\n".join(out) + "\n</main></body></html>\n")


def save(folder: Path) -> Path:
    write_text(folder / "report.html", render(folder))
    return folder / "report.html"
