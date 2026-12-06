"""How different two tasks (or a new idea and an earlier task) are. Plain code; the AI only gives meaning vectors.

Three signals, as benchmark builders use them, because each alone can be fooled:
  words    shared rare words of the two texts (Jaccard, 0 = nothing shared, 1 = identical)
  meaning  cosine of the texts' embeddings (the same feature in other words is still caught); None without embeddings
  names    new public names that both ADD (the same new `click.X` twice is the same feature)
"copy" is refused; "near" is ranked down and recorded; the rest is "different".

Thresholds (Gayu, 6 Dec 2026), set above what our 12 accepted click tasks show: highest word overlap 0.35, highest
meaning 0.68 (the two CliRunner-prompt tasks), average meaning 0.50.
"""

from __future__ import annotations

import math
import re

WORDS_COPY, WORDS_NEAR = 0.50, 0.40
MEANING_COPY, MEANING_NEAR = 0.85, 0.72

_STOP_TEXT = """the a an and or of to in is it for be with that this on as by are not when its at from if any each must
no new one all only than then return returns value values option options click command commands test tests text
should shall will can may also into used uses use same other more such does done what which there their them they
example examples expected output given gets get set sets"""
_STOP = set(_STOP_TEXT.split())


def words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z_][a-z0-9_]{3,}", text.lower()) if w not in _STOP}


def added_names(text: str) -> set[str]:
    """The public names a task text ADDS (its "New public names:" line), not every name it mentions."""
    line = next((ln for ln in text.splitlines() if "New public names:" in ln), "")
    return set(re.findall(r"`([A-Za-z_][\w.]*)`", line))


def word_overlap(a: str, b: str) -> float:
    wa, wb = words(a), words(b)
    return round(len(wa & wb) / len(wa | wb), 3) if wa and wb else 0.0


def cosine(u, v) -> float | None:
    if u is None or v is None:
        return None
    nu, nv = math.sqrt(sum(x * x for x in u)), math.sqrt(sum(x * x for x in v))
    return round(sum(x * y for x, y in zip(u, v, strict=False)) / (nu * nv), 3) if nu and nv else None


def compare(a: str, b: str, va=None, vb=None, new_names: set[str] | None = None,
            other_names: set[str] | None = None) -> dict:
    """a, b: texts; va, vb: their meaning vectors (or None); new_names / other_names: the public names each ADDS
    (an idea's declared names; for a task text, read from its "New public names:" line when not given)."""
    mine = new_names if new_names is not None else added_names(a)
    theirs = other_names if other_names is not None else added_names(b)
    shared = sorted(mine & theirs)
    out = {"words": word_overlap(a, b), "meaning": cosine(va, vb), "names": shared}
    m = out["meaning"]
    if out["words"] >= WORDS_COPY or (m is not None and m >= MEANING_COPY) or shared:
        out["verdict"] = "copy"
    elif out["words"] >= WORDS_NEAR or (m is not None and m >= MEANING_NEAR):
        out["verdict"] = "near"
    else:
        out["verdict"] = "different"
    return out


def changed_code(patch: str) -> set[str]:
    """file:function places a reference solution changes (from the patch's hunk headers)."""
    places, current = set(), ""
    for line in patch.splitlines():
        if line.startswith("+++ b/"):
            current = line[6:].split("/")[-1]
        elif line.startswith("@@") and current:
            m = re.search(r"@@.*@@\s*(?:async\s+)?(?:def|class)\s+(\w+)", line)
            places.add(f"{current}:{m.group(1)}" if m else current)
    return places
