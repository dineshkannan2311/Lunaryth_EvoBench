"""Checks the new ideas of an M2 round before any task is built.

1. plain code: drops ideas whose title repeats an earlier idea's title (>= 75% of title words) or that
   ideas-<round>.json already marks as duplicates;
2. one AI call (evobench.m2_opportunity.idea_verify): exists / partly / copy / missing per remaining idea.
Writes <opportunity folder>/idea-review-<round>.json and prints a table.

Usage: python scripts/idea_check.py [--round r2] [--models config/models.mixed.yaml]
                                    [--target config/target.click-main.yaml]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from evobench.m1_reverse_engineering import project_map  # noqa: E402
from evobench.m1_reverse_engineering.scanner import scan_target  # noqa: E402
from evobench.m2_opportunity import idea_verify  # noqa: E402
from evobench.m2_opportunity.opportunity import _load_understanding, _overlap, _words, out_dir  # noqa: E402
from evobench.m2_opportunity.stakeholder import Idea  # noqa: E402
from evobench.shared.config import load_settings  # noqa: E402
from evobench.shared.llm import client_for  # noqa: E402
from evobench.shared.target import load_target  # noqa: E402
from evobench.shared.textio import read_text  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", default="r2")
    ap.add_argument("--models", default="config/models.mixed.yaml")
    ap.add_argument("--target", default="config/target.click-main.yaml")
    args = ap.parse_args()
    target = load_target(args.target)
    settings = load_settings(args.models)
    pmap = scan_target(target)
    saved = project_map.out_dir(pmap) / "project-map.json"
    if saved.exists():
        pmap = project_map.load(saved)
    twin, _, reqs, _ = _load_understanding(pmap)
    folder = out_dir(pmap)
    scored = json.loads(read_text(folder / f"ideas-{args.round}.json"))
    earlier = [s for s in scored if not s["persona"].endswith("-" + args.round)]
    new = [s for s in scored if s["persona"].endswith("-" + args.round)]

    keep: list[tuple[str, Idea]] = []
    dropped: list[tuple[str, str, str]] = []
    seen = [e["idea"]["title"] for e in earlier]
    for s in new:
        title = s["idea"]["title"]
        same = next((t for t in seen if _overlap(_words(title), _words(t)) >= 0.75), None)
        if s["duplicate_of"] or same:
            dropped.append((s["id"], title, f"copy of {s['duplicate_of'] or same!r}"))
        else:
            keep.append((s["id"], Idea.model_validate(s["idea"])))
        seen.append(title)

    new_personas = {x["persona"] + "-" for x in new}
    tasks = sorted(read_text(p.parent / "instruction.md").splitlines()[0].lstrip("# ").strip()
                   for p in (folder / "specs").glob("*/spec.json")
                   if not json.loads(read_text(p)).get("idea_id", "").startswith(tuple(new_personas)))
    reviews, record = idea_verify.run(client_for(settings, "reviewer"), keep, tasks, twin, reqs, pmap,
                                      out=folder / f"idea-review-{args.round}.json")
    print(f"{len(new)} new ideas: {len(dropped)} dropped by plain code, {len(keep)} reviewed by AI "
          f"({record.model}, {len(record.attempts)} attempt(s))\n")
    for iid, title, why in dropped:
        print(f"  COPY     {iid:14} {title}  -- {why}")
    for r in reviews:
        print(f"  {r.verdict.upper():8} {r.id:14} {r.title}  -- {r.reason}")
        for e in r.evidence[:3]:
            print(f"           . {e[:150]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
