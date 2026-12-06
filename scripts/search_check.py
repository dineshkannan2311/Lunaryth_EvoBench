"""Does search by meaning really find more than word search? (measured, not guessed)

Question set: every feature whose source is the docstring of ONE function or class, so the right answer is known.
The name of that code is removed from the question, because a new idea does not know our names.
Writes reports/search-check.md. Usage: python scripts/search_check.py <target.yaml> <models.yaml>
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from evobench.m1_reverse_engineering import feature_index as fi  # noqa: E402
from evobench.shared.config import load_settings  # noqa: E402
from evobench.shared.target import load_target  # noqa: E402
from evobench.shared.textio import write_text  # noqa: E402


def question(statement: str, node: str) -> str:
    for name in [node.split(":")[1], *node.split(":")[1].split(".")]:
        statement = re.sub(rf"`?\b{re.escape(name)}\b(\(\))?`?", "it", statement)
    return statement


def main() -> int:
    index = fi.load(load_target(sys.argv[1]), load_settings(sys.argv[2], require_keys=False))
    cases = []
    for r in index.reqs.values():
        own = [c.removeprefix("docstring:") for c in r.cites if c.startswith("docstring:")]
        if len(own) == 1 and own[0] in index.code.words:
            cases.append((question(r.statement, own[0]), own[0]))
    if index.code.embedder:
        index.code.embedder.embed([q for q, _ in cases])     # all questions in one go
    rows = ["| Search | right place is 1st | in the first 5 | in the first 10 |", "|---|---|---|---|"]
    for mode in ("words", "meaning", "both") if index.code.embedder else ("words",):
        places = [[i for i, _ in index.code.rank(q, mode)].index(node) for q, node in cases]
        rows.append(f"| {mode} | " + " | ".join(f"{100 * sum(p < k for p in places) / len(places):.0f}%"
                                              for k in (1, 5, 10)) + " |")
    text = (f"# Search check\n\n{len(cases)} questions with a known answer, {len(index.code.ids)} code places to "
            "choose from. The questions do not contain the name of the code.\n\n" + "\n".join(rows) + "\n")
    write_text(ROOT / "reports" / "search-check.md", text)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
