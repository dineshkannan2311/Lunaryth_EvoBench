"""The atlas: everything M1 knows about a project in ONE file that people, agents and SQL can ask (atlas.sqlite, no AI).

  code      every function, class and file: where it is, how many things depend on it, how many tests run it, its risk
  link      who uses whom, and HOW WE KNOW: read in the code, seen running in a test, or both
  breaks    what can break when this code changes (1 = uses it directly, 2 = through one other)
  test      which existing test runs which code
  feature   what the project does (its requirements); feature_code: the code that does it, and the line that proves it
  idea      invented requirements: what M2 found missing; idea_near: the existing code and features closest to each
  embedding the meaning of every text as numbers (copied from what was already paid for)
  node, edge   all of this as ONE graph: code, features and ideas, and every link between them

`answer(question)` takes plain words. A name in the question gives everything about that code; the other words find the
closest features and code. Words match by their beginning too (division -> divide), so it needs no AI and no tokens.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import sqlite3
from array import array
from collections import Counter
from contextlib import closing
from pathlib import Path

from evobench.m1_reverse_engineering.code_graph import CodeGraph
from evobench.shared.llm.embeddings import similarity
from evobench.shared.textio import read_text

FILE = "atlas.sqlite"
VERSION = 2               # of the tables; an older file is written again
NEAR = 2                  # pieces of code linked to an idea
LINKS = ("calls", "creates", "uses", "refers", "runs", "inherits")
_SCHEMA = """
CREATE TABLE code (id TEXT PRIMARY KEY, name TEXT, kind TEXT, file TEXT, line INTEGER, end_line INTEGER,
                   public INTEGER, depend_on_it INTEGER, tests INTEGER, risk TEXT, text TEXT);
CREATE TABLE link (source TEXT, target TEXT, kind TEXT, proof TEXT, PRIMARY KEY (source, target, kind));
CREATE TABLE breaks (code TEXT, other TEXT, steps INTEGER, PRIMARY KEY (code, other));
CREATE TABLE test (code TEXT, test TEXT, PRIMARY KEY (code, test));
CREATE TABLE feature (id TEXT PRIMARY KEY, statement TEXT, area TEXT, checked TEXT);
CREATE TABLE feature_code (feature TEXT, code TEXT, file TEXT, line INTEGER, how TEXT, proof TEXT,
                           PRIMARY KEY (feature, code));
CREATE TABLE idea (id TEXT PRIMARY KEY, statement TEXT, area TEXT, state TEXT, reason TEXT);
CREATE TABLE idea_near (idea TEXT, other TEXT, how TEXT, score REAL, PRIMARY KEY (idea, other));
CREATE TABLE embedding (id TEXT PRIMARY KEY, model TEXT, text_hash TEXT, vector BLOB);
CREATE VIEW node AS SELECT id, kind AS type, name AS text FROM code
  UNION ALL SELECT id, 'feature', statement FROM feature UNION ALL SELECT id, 'idea', statement FROM idea;
CREATE VIEW edge AS SELECT source, target, kind AS type, proof FROM link
  UNION ALL SELECT feature, code, 'done by', CASE proof WHEN '' THEN how ELSE proof END FROM feature_code
  UNION ALL SELECT idea, other, 'close to', how FROM idea_near;
CREATE INDEX link_target ON link (target);
CREATE INDEX feature_of_code ON feature_code (code);
"""
PROOF = {(True, True): "read in the code and seen in a test", (True, False): "read in the code",
         (False, True): "seen in a test"}


def risk(depend_on_it: int, tests: int, public: bool, measured: bool) -> str:
    """Many things depend on it and few tests watch it = risky to change."""
    if not measured:
        return "unknown"
    if tests == 0:
        return "high" if depend_on_it or public else "low"
    return "medium" if depend_on_it > tests else "low"


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def ideas_of(folder: Path) -> list[tuple]:
    """(id, statement, area, state, reason): what M2 found missing (an older project: the Analyst's list)."""
    files = [folder.parent.parent / "opportunity" / folder.name / "missing-features.json", folder / "architecture.json"]
    data = next((json.loads(read_text(f)) for f in files if f.exists()), {})
    why = {r["description"]: r["reason"] for r in data.get("gap_reviews", [])}
    found = [(g, "missing") for g in data.get("gaps", [])]
    found += [(g, "exists already") for g in data.get("gaps_likely_existing", [])]
    return [(f"NEW-{n}", g["description"], g["component"], state, why.get(g["description"], ""))
            for n, (g, state) in enumerate(found, start=1)]


def _vectors(texts: dict[str, str], path: Path, embedder) -> dict[str, tuple[str, array]]:
    """id -> (model, vector). With an embedder, unknown texts are asked (and saved, so paid once). Without one, the
    vectors of unchanged texts are kept from the atlas that is there."""
    from evobench.shared.llm.cache import ReplayMissError

    if embedder:
        try:
            return {i: (embedder.choice.model, v)
                    for i, v in zip(texts, embedder.embed(list(texts.values())), strict=True)}
        except ReplayMissError:
            pass
    if not path.exists():
        return {}
    with closing(sqlite3.connect(path)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name = 'embedding'").fetchone():
            return {}
        old = {i: (m, h, v) for i, m, h, v in db.execute("SELECT id, model, text_hash, vector FROM embedding")}
    return {i: (old[i][0], array("f", old[i][2])) for i, t in texts.items() if i in old and old[i][1] == _hash(t)}


def _near(ideas: list[tuple], vectors: dict[str, tuple[str, array]], kinds: dict[str, set[str]]) -> list[tuple]:
    """Each idea -> the closest code (best 2) and the closest existing feature. A guess by meaning, marked as one."""
    out = []
    for idea in (i[0] for i in ideas):
        for ids, count in ((kinds["code"], NEAR), (kinds["feature"], 1)):
            if idea in vectors:
                ranked = sorted(((similarity(vectors[idea][1], vectors[i][1]), i) for i in ids if i in vectors),
                                key=lambda s: (-s[0], s[1]))
                out += [(idea, i, "a guess, by meaning", round(s, 3)) for s, i in ranked[:count]]
    return out


def save(graph: CodeGraph, root: Path, folder: Path, tests_map: dict[str, list[str]], embedder=None) -> Path:
    from evobench.m1_reverse_engineering.feature_index import node_texts

    def rows(name: str) -> list | dict:
        return json.loads(read_text(folder / name)) if (folder / name).exists() else []

    texts = node_texts(graph, root)
    proofs = {r["id"]: r for r in (rows("feature-check.json") or {"reviews": []})["reviews"]}
    code, breaks, tests = [], [], []
    for n in sorted(graph.nodes, key=lambda n: n.id):
        reach = graph.impact(n.id)
        own = [n.id, *(graph.members(n.id) if n.kind == "class" else [])]
        runs = sorted({t for i in own for t in tests_map.get(i, [])})
        measured = any(i in tests_map for i in own)        # a class without functions: no test can be counted
        level = "" if n.kind == "module" else risk(len(reach), len(runs), n.public, measured)
        code.append((n.id, n.id.split(":")[-1], n.kind, n.path, n.lineno, n.end_lineno, int(n.public), len(reach),
                     len(runs), level, texts.get(n.id, "")))
        breaks += [(n.id, other, steps) for other, steps in sorted(reach.items())]
        tests += [(n.id, t) for t in runs]
    links = [(e.source, e.target, e.kind, PROOF[e.kind != "runs", e.seen]) for e in graph.edges if e.kind in LINKS]
    features = rows("feature-graph.json")
    places = []
    for f in features:
        for p in {p["node"]: p for p in reversed(f["places"])}.values():
            said = proofs.get(f["id"], {})
            sure = said.get("node") == p["node"] and said.get("proof")
            places.append((f["id"], p["node"], p["path"], int(said["where"].rsplit(":", 1)[1]) if sure else p["line"],
                           p["how"], said["proof"].strip() if sure else ""))
    path, ideas = folder / FILE, ideas_of(folder)
    said = {f["id"]: f["statement"] for f in features}
    everything = {**texts, **said, **{i[0]: i[1] for i in ideas}}
    vectors = _vectors(everything, path, embedder)
    near = _near(ideas, vectors, {"code": set(texts), "feature": set(said)})
    with closing(sqlite3.connect(path)) as db, db:          # one step: a reader never sees a half-written atlas
        db.execute("BEGIN")
        old = db.execute("SELECT type, name FROM sqlite_master WHERE type IN ('table', 'view') ORDER BY type DESC")
        for kind, name in old.fetchall():
            db.execute(f'DROP {kind} "{name}"')
        for statement in filter(str.strip, _SCHEMA.split(";")):
            db.execute(statement)
        for table, data in (("code", code), ("link", sorted(links)), ("breaks", breaks), ("test", tests),
                            ("feature", [(f["id"], f["statement"], f["area"], f.get("checked", "")) for f in features]),
                            ("feature_code", places), ("idea", ideas), ("idea_near", near),
                            ("embedding", [(i, m, _hash(everything[i]), v.tobytes())
                                           for i, (m, v) in vectors.items()])):
            if data:
                db.executemany(f"INSERT INTO {table} VALUES ({', '.join('?' * len(data[0]))})", data)
        db.execute(f"PRAGMA user_version = {VERSION}")
    return path


def _words(text: str) -> set[str]:
    from evobench.m1_reverse_engineering.feature_index import _words as words

    return words(text)


def _same(a: str, b: str) -> float:
    """1 = the same word; less for words with the same beginning (division, divide); 0 = different words."""
    if a == b:
        return 1.0
    n = next((i for i, (x, y) in enumerate(zip(a, b, strict=False)) if x != y), min(len(a), len(b)))
    short = min(len(a), len(b))
    return n / max(len(a), len(b)) if n >= 3 and (n == short or (n >= 4 and n >= 0.6 * short)) else 0.0


class Atlas:
    def __init__(self, path: Path):
        if not Path(path).exists():
            raise FileNotFoundError(f"no atlas yet: {path}")
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self._vectors: dict[str, dict[str, array]] = {}

    def close(self) -> None:
        self.db.close()

    def rows(self, sql: str, *values) -> list[sqlite3.Row]:
        return self.db.execute(sql, values).fetchall()

    # ------------------------------------------------------------ questions
    def named(self, question: str, limit: int = 2) -> list[str]:
        """Code the question names: `add`, Option.prompt. The name that the fewest pieces of code share comes first."""
        found: dict[str, int] = {}
        for word in re.findall(r"[A-Za-z_][\w.:]*\w|\w", question):
            ids = [r["id"] for r in self.rows(
                "SELECT id FROM code WHERE kind != 'module' AND (name = ? OR id = ? OR name LIKE '%.' || ?) "
                "ORDER BY id", word, word, word)]
            exact = [i for i in ids if i.split(":")[-1] == word or i == word]
            found |= {i: len(ids) for i in exact or ids}
        return sorted(found, key=lambda i: (found[i], i))[:limit]

    def search(self, question: str, limit: int = 5, vector=None) -> list[tuple[str, str]]:
        """(feature, idea or code id, its text) closest to the question: by rare shared words, and by meaning too when
        `vector` (the question's embedding) is given."""
        docs = {r["id"]: r["statement"] for r in self.rows("SELECT id, statement FROM feature")}
        docs |= {r["id"]: r["statement"] for r in self.rows("SELECT id, statement FROM idea WHERE state = 'missing'")}
        docs |= {r["id"]: r["text"] for r in self.rows("SELECT id, text FROM code WHERE text != ''")}
        words = {i: _words(t) for i, t in docs.items()}
        df = Counter(w for ws in words.values() for w in ws)
        asked = {q: {w: s for w in df if (s := _same(q, w))} for q in _words(question)}
        score = {i: sum(max((s * math.log(1 + len(docs) / df[w]) for w, s in near.items() if w in ws), default=0)
                        for near in asked.values()) / math.sqrt(4 + len(ws)) for i, ws in words.items()}
        best = sorted((i for i in score if score[i] > 0), key=lambda i: (-score[i], i))
        if vector is not None:
            close = {r["id"]: similarity(vector, array("f", r["vector"])) for r in self.rows("SELECT * FROM embedding")}
            order = sorted(close, key=lambda i: (-close[i], i))
            place = Counter({i: 1 / (20 + n) for n, i in enumerate(order)})
            place.update({i: 1 / (20 + n) for n, i in enumerate(best)})
            return [(i, docs[i]) for i, _ in sorted(place.items(), key=lambda p: (-p[1], p[0])) if i in docs][:limit]
        return [(i, docs[i]) for i in best if score[i] >= 0.5 * score[best[0]]][:limit]

    def card(self, code_id: str, limit: int = 8) -> str:
        """Everything about one function or class, short enough for an agent's prompt."""
        c = self.rows("SELECT * FROM code WHERE id = ?", code_id)[0]

        def short(items: list[str]) -> str:
            more = f" (+{len(items) - limit} more)" if len(items) > limit else ""
            return (", ".join(items[:limit]) + more) if items else "nothing"

        def linked(near: str, far: str) -> list[str]:
            rows = self.rows(f"SELECT {far} AS other, group_concat(DISTINCT proof) AS proof FROM link WHERE {near} = ? "
                             f"GROUP BY {far} ORDER BY {far}", code_id)
            return [f"{r['other']} [{r['proof']}]" for r in rows]

        from evobench.m1_reverse_engineering.reader import label

        out = [f"{c['id']}  ({c['kind']}, {c['file']}:{c['line']})"]
        does = self.rows("SELECT statement, proof, fc.line AS line FROM feature_code fc JOIN feature ON id = feature "
                         "WHERE code = ? ORDER BY proof = '', id", code_id)
        # "X works correctly" (a test name made into a sentence) tells an agent nothing: left out
        for f in [f for f in does if label(f["statement"]) != "vague"][:limit]:
            proof = f" [proof, line {f['line']}: {' '.join(f['proof'].split())}]" if f["proof"] else ""
            out.append(f"  does: {f['statement']}{proof}")
        for i in self.rows("SELECT statement FROM idea_near JOIN idea ON id = idea WHERE other = ? AND "
                           "state = 'missing' ORDER BY id LIMIT ?", code_id, limit):
            out.append(f"  new idea close to it: {i['statement']}")
        breaks = [r["other"] for r in self.rows(
            "SELECT other FROM breaks WHERE code = ? ORDER BY steps, other", code_id)]
        tests = [r["test"] for r in self.rows("SELECT test FROM test WHERE code = ? ORDER BY test", code_id)]
        out += [f"  used by: {short(linked('target', 'source'))}", f"  uses: {short(linked('source', 'target'))}",
                f"  can break if it changes: {short(breaks)}", f"  tests that run it: {short(tests)}",
                f"  risk of a change: {c['risk']} ({len(breaks)} depend on it, {len(tests)} tests run it)"]
        return "\n".join(out)

    def cards(self, ids: list[str], max_chars: int = 8000, limit: int = 5) -> str:
        """The cards of several pieces of code, for an agent's prompt; ids that are not code are skipped."""
        out, used = [], 0
        for i in dict.fromkeys(ids):
            if not self.rows("SELECT 1 FROM code WHERE id = ?", i):
                continue
            text = self.card(i, limit)
            if used + len(text) > max_chars:
                break
            out.append(text)
            used += len(text)
        return "\n\n".join(out)

    def vectors(self, kind: str) -> dict[str, array]:
        """id -> meaning vector of every feature (kind "feature") or every function and class (kind "code")."""
        sql = {"feature": "SELECT t.id, e.vector FROM feature t JOIN embedding e ON e.id = t.id",
               "code": "SELECT t.id, e.vector FROM code t JOIN embedding e ON e.id = t.id WHERE t.kind != 'module'"}
        if kind not in self._vectors:
            self._vectors[kind] = {r["id"]: array("f", r["vector"]) for r in self.rows(sql[kind])}
        return self._vectors[kind]

    def closest(self, vector, kind: str, limit: int = 5) -> list[tuple[str, float]]:
        """(id, closeness 0..1) of the features or code closest in meaning to `vector`, best first."""
        ranked = sorted(((round(similarity(vector, v), 3), i) for i, v in self.vectors(kind).items()),
                        key=lambda s: (-s[0], s[1]))
        return [(i, s) for s, i in ranked[:limit]]

    def riskiest(self, limit: int = 10) -> list[sqlite3.Row]:
        return self.rows("SELECT id, file, line, depend_on_it, tests, risk FROM code WHERE risk IN ('high', 'medium') "
                         "ORDER BY risk = 'high' DESC, depend_on_it - tests DESC, id LIMIT ?", limit)

    def answer(self, question: str, vector=None) -> str:
        names = self.named(question)
        out = [self.card(i) for i in names]
        if not names or len(question.split()) > 1:
            found = [(i, t) for i, t in self.search(question, vector=vector) if i not in names]
            if found:
                out.append("Closest to your question:" if not names else "Also close to your question:")
            for i, text in found:
                code = self.rows("SELECT file, line FROM code WHERE id = ?", i)
                if code:
                    out.append(f"  code: {i}  ->  {code[0]['file']}:{code[0]['line']}")
                    continue
                at = self.rows("SELECT file, line, code FROM feature_code WHERE feature = ? ORDER BY rowid LIMIT 1", i)
                where = f"{at[0]['file']}:{at[0]['line']} ({at[0]['code']})" if at else "no code found"
                if i.startswith("NEW-"):
                    at = self.rows("SELECT other FROM idea_near JOIN code ON id = other WHERE idea = ? "
                                   "ORDER BY score DESC LIMIT 1", i)
                    out.append(f"  new idea (not built yet): {text}" + (f"  ->  near {at[0]['other']}" if at else ""))
                    continue
                out.append(f"  feature: {text}  ->  {where}")
        return "\n".join(out) or "Nothing found. Use a name from the code, or other words."


def page_data(path: Path) -> dict:
    """What graph.html shows besides the links: risks, links seen in tests, and the new ideas."""
    with closing(sqlite3.connect(path)) as db:
        near: dict[str, list[str]] = {}
        for idea, other in db.execute("SELECT idea, other FROM idea_near JOIN code ON id = other ORDER BY score DESC"):
            near.setdefault(idea, []).append(other)
        return {
            "risk": dict(db.execute("SELECT id, risk FROM code WHERE risk != ''")),
            "seen": [f"{s}>{t}" for s, t in
                     db.execute("SELECT DISTINCT source, target FROM link WHERE proof LIKE '%seen%'")],
            "ideas": [{"id": i, "text": t, "near": near.get(i, [])} for i, t in
                      db.execute("SELECT id, statement FROM idea WHERE state = 'missing' ORDER BY id")]}


def build(target, graph: CodeGraph | None = None, cache_dir: Path | None = None, settings=None) -> Path:
    """Writes atlas.sqlite and the page (graph.html). Texts without a saved embedding are only paid for when
    `settings` name an embedding model."""
    from evobench.m1_reverse_engineering import code_graph as cg
    from evobench.m1_reverse_engineering import graph_view
    from evobench.m1_reverse_engineering.source import checkout
    from evobench.shared.config import CACHE_DIR
    from evobench.shared.llm.embeddings import Embedder

    cache_dir = Path(cache_dir or CACHE_DIR)
    graph, folder = graph or cg.load_or_build(target, cache_dir), folder_of(target, cache_dir)
    choice = getattr(settings, "embedding", None)
    path = save(graph, checkout(target, target.base_commit), folder, cg.load_tests_map(target, cache_dir),
                Embedder(choice) if choice else None)
    graph_view.save(graph, folder)
    return path


def folder_of(target, cache_dir: Path) -> Path:
    return Path(cache_dir) / "understand" / f"{target.name}-{target.base_commit[:12]}"


def load(target, cache_dir: Path | None = None) -> Atlas:
    """The atlas of a scanned project; made now when an older scan did not write one."""
    from evobench.shared.config import CACHE_DIR

    path = folder_of(target, Path(cache_dir or CACHE_DIR)) / FILE
    if path.exists():
        with closing(sqlite3.connect(path)) as db:
            current = db.execute("PRAGMA user_version").fetchone()[0] == VERSION
    else:
        current = not path.parent.exists()
    if not current:
        build(target, cache_dir=cache_dir)
    return Atlas(path)


def try_load(target, cache_dir: Path | None = None) -> Atlas | None:
    """The atlas, or None when there is none and it cannot be made. M2 and M3 then work as before: the atlas helps an
    agent, it is never a reason to stop."""
    try:
        return load(target, cache_dir)
    except Exception:  # noqa: BLE001
        return None
