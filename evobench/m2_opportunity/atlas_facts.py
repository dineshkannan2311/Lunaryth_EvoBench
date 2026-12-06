"""What M2 asks the atlas (atlas.sqlite: M1's map of the project in one file). Plain SQL. The only AI is the meaning
(embedding) of each new idea text: about 60 tokens per idea, saved, so it is paid once.

  closest_features   each idea -> the existing features closest to it. They go to the AI idea check (does the project
                     already do this?) next to the ones found by shared words, and into ideas.json for a person.
  code_facts         the cards of the code an idea is about: what uses it, which tests run it, what it does today
                     with the proof line. The spec writer sees them, so its examples agree with the real code.

Measured on 44 click ideas with a known answer (3 Dec 2026): closeness of meaning alone does NOT tell "click has it"
from "click lacks it" (a feature click has scored 0.555, a missing one 0.634). So the atlas only CHOOSES what the
checker and the person see. It never changes a score and never drops an idea by itself.
"""

from __future__ import annotations

import re

from evobench.m1_reverse_engineering.atlas import Atlas
from evobench.m2_opportunity.stakeholder import Idea

NEAR_FEATURES = 10     # closest existing features added to the idea check, per idea
SHOWN = 3              # of them kept in ideas.json for a person to read
CODE_CARDS = 3         # cards of code in the spec writer's prompt
CARD_CHARS = 6000      # about 1,500 tokens


def idea_text(idea: Idea) -> str:
    return f"{idea.title}. {idea.problem} {idea.behaviour}"


def meanings(texts: list[str], embedder) -> list:
    """The meaning of each text, or None for each when there is no embedding model or no saved answer (replay)."""
    if embedder is None or not texts:
        return [None] * len(texts)
    try:
        return embedder.embed(texts)
    except Exception:  # noqa: BLE001 - no key, replay miss: shared words still work
        return [None] * len(texts)


def closest_features(at: Atlas, ideas: list[Idea], vectors: list, limit: int = NEAR_FEATURES
                     ) -> list[list[tuple[str, float]]]:
    """Per idea: (feature id, closeness) best first. By meaning when the idea has a vector, else by rare shared words
    (closeness 0.0 = found by words)."""
    features = {r["id"] for r in at.rows("SELECT id FROM feature")}
    out = []
    for idea, vector in zip(ideas, vectors, strict=True):
        hits = at.closest(vector, "feature", limit) if vector is not None else []
        if not hits:
            hits = [(i, 0.0) for i, _ in at.search(idea_text(idea), limit=limit * 3) if i in features][:limit]
        out.append(hits)
    return out


def shown(at: Atlas, hits: list[tuple[str, float]], n: int = SHOWN) -> list[str]:
    """'REQ-0948 (0.69): Short options ... -> core.py:120' for a person."""
    out = []
    for fid, score in hits[:n]:
        row = at.rows("SELECT statement FROM feature WHERE id = ?", fid)
        at_code = at.rows("SELECT file, line FROM feature_code WHERE feature = ? ORDER BY rowid LIMIT 1", fid)
        where = f" -> {at_code[0]['file']}:{at_code[0]['line']}" if at_code else ""
        how = f"{score:.2f}" if score else "shared words"
        out.append(f"{fid} ({how}): {row[0]['statement'] if row else '?'}{where}")
    return out


def names_in(idea: Idea, package: str) -> list[str]:
    """Names of existing code the idea writes in `backticks` (click.Option, Option.prompt), without the package."""
    text = " ".join([idea.title, idea.problem, idea.behaviour])
    out = []
    for raw in re.findall(r"`([^`]+)`", text):
        name = raw.split("(")[0].strip()
        if name.startswith(package + "."):
            name = name[len(package) + 1:]
        if re.fullmatch(r"[A-Za-z_][\w.]*", name):
            out.append(name)
    return out


def code_facts(at: Atlas, idea: Idea, vector, package: str, limit: int = CODE_CARDS) -> str:
    """Cards of the code an idea is about: the code it names first, then the code closest in meaning."""
    ids: list[str] = []
    for name in names_in(idea, package):
        ids += [i for i in at.named(name, limit=1) if i not in ids]
    if vector is not None:
        ids += [i for i, _ in at.closest(vector, "code", limit * 2) if i not in ids]
    return at.cards(ids[:limit], CARD_CHARS)
