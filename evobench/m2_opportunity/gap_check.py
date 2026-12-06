"""Plain-code check of the missing features (gaps) against what the project already has.

The gap finder guesses what is missing; the Reader lists what exists, and the scanner lists every public class
and function. A gap is moved to `gaps_likely_existing`, with evidence, when EITHER rule finds it:

1. Requirement rule: ONE requirement shares at least MIN_SHARED key words with the gap, covering at least
   HALF of the gap's key words and at least MIN_REQ_SHARE of the requirement's own key words, and at least
   one shared word is specific (in at most RARE_MAX_DF requirements). The second limit stops long overview
   statements ("Click provides utility functions for colors, terminals, ...") from matching everything.
   Example: "no way to mark a command deprecated" vs "options can be marked deprecated".
2. Name rule: a gap key word (at least NAME_MIN_LEN letters, in at most NAME_MAX_DF requirements) is a word
   of a public class or function name. Names are split at capitals and underscores, and two neighbour parts
   are also joined, so `PowerShellComplete` gives power, shell, complete, powershell, shellcomplete.
   Example: "no PowerShell completion on non-Windows" vs class `PowerShellComplete` (pwsh 7 runs everywhere).
   The "rare in requirements" limit stops common words ("group", "completion") from matching.

No AI, so the result is repeatable; it says "likely", and the evidence is saved so a person can check it.
Tried on click 8.6.0.dev (973 requirements, 134 public names): flags deprecated (rule 1), launch a web
browser (rules 1 and 2: `click.termui:launch`), PowerShell (rule 2) and combined short options `-abc` (rule 1);
keeps true-colour detection (click has none). Limit: a gap written in other words than the requirement is
missed (for example "completion from a callback" vs "a custom shell_complete function"): word overlap only.
"""

from __future__ import annotations

import re
from collections import Counter

from evobench.m1_reverse_engineering.analyst import ArchitectureTwin, CheckedGap, Gap
from evobench.m1_reverse_engineering.feature_index import _stem
from evobench.m1_reverse_engineering.reader import RequirementList
from evobench.m1_reverse_engineering.scanner import ProjectMap

MIN_SHARED = 3
MIN_REQ_SHARE = 0.25
RARE_MAX_DF = 25
EVIDENCE = 3
NAME_MIN_LEN = 5
NAME_MAX_DF = 10

# Words that say nothing about WHICH feature (they appear in almost every gap or requirement).
_STOP = set([
    "the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "with", "without", "by", "from", "as", "is",
    "are", "be", "can", "no", "not", "any", "its", "it", "this", "that", "their", "there", "into", "when",
    "which", "who", "what", "how", "way", "ways", "built", "builtin", "support", "supports", "provide",
    "provides", "allow", "allows", "using", "use", "used", "user", "users", "click", "command", "commands",
    "option", "options", "parameter", "parameters", "value", "values", "function", "functions", "type",
    "types", "new", "add", "adds", "give", "gives",
])


def key_words(text: str) -> set[str]:
    return {_stem(w) for w in re.findall(r"[a-z][a-z0-9]+", text.lower()) if len(w) > 2 and w not in _STOP}


def name_words(name: str) -> set[str]:
    """'PowerShellComplete' -> {power, shell, complete, powershell, shellcomplete} (stemmed)."""
    parts = [p for p in re.split(r"[^a-z0-9]+", re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", name).lower()) if p]
    joined = {a + b for a, b in zip(parts, parts[1:], strict=False)}
    return {_stem(w) for w in {*parts, *joined} if len(w) > 2}


def public_names(pmap: ProjectMap) -> dict[str, set[str]]:
    """Object id -> name words, for every public class and module-level function of the public modules."""
    out: dict[str, set[str]] = {}
    for m in pmap.modules:
        if not m.public:
            continue
        for c in m.classes:
            if c.public:
                out[c.id] = name_words(c.qualname.rsplit(".", 1)[-1])
        for f in m.functions:
            if f.public and f.kind == "function":
                out[f.id] = name_words(f.qualname.rsplit(".", 1)[-1])
    return out


def check(twin: ArchitectureTwin, reqs: RequirementList, pmap: ProjectMap | None = None) -> ArchitectureTwin:
    """Returns a copy of `twin` with likely-existing gaps moved out of `gaps` (re-checks all, so it can rerun)."""
    # Gaps the reviewer agent (gap_verify) found are kept as they are: this word check cannot undo them.
    by_ai = [g for g in twin.gaps_likely_existing if g.by == "ai"]
    every_gap = [Gap(component=g.component, description=g.description)
                 for g in [*twin.gaps, *(g for g in twin.gaps_likely_existing if g.by != "ai")]]
    req_words = [(r, key_words(r.statement)) for r in reqs.requirements]
    df = Counter(w for _, ws in req_words for w in ws)
    names = public_names(pmap) if pmap is not None else {}
    open_gaps: list[Gap] = []
    existing: list[CheckedGap] = list(by_ai)
    for gap in every_gap:
        gw = key_words(gap.description)
        matches = []
        for r, ws in req_words:
            shared = gw & ws
            if (len(shared) >= MIN_SHARED and 2 * len(shared) >= len(gw)
                    and len(shared) >= MIN_REQ_SHARE * len(ws) and any(df[w] <= RARE_MAX_DF for w in shared)):
                matches.append((len(shared), r.id, r.statement, sorted(shared)))
        matches.sort(key=lambda m: (-m[0], m[1]))
        evidence = [f"{rid}: {st} (shared: {', '.join(sh)})" for _, rid, st, sh in matches[:EVIDENCE]]
        specific = {w for w in gw if len(w) >= NAME_MIN_LEN and df[w] <= NAME_MAX_DF}
        evidence += [f"name {oid} (word: {', '.join(sorted(specific & ws))})"
                     for oid, ws in sorted(names.items()) if specific & ws][:EVIDENCE]
        if evidence:
            existing.append(CheckedGap(component=gap.component, description=gap.description, evidence=evidence))
        else:
            open_gaps.append(gap)
    return twin.model_copy(update={"gaps": open_gaps, "gaps_likely_existing": existing})
