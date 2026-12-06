"""Repeats the planted-mistakes test of a finished task from the saved files. Needs Docker; no AI and no keys.

    python scripts/recheck.py ip-address-parameter-type       one or more task names; a few minutes per task

It rebuilds the two answers and the planted mistakes from evidence/work/<task>/, runs the hidden tests against every
mistake again and compares the result with the saved one. Nothing in evidence/ is changed.
"""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from evobench.m3_forward_engineering import workspace  # noqa: E402
from evobench.m3_forward_engineering.station import specs_dir  # noqa: E402
from evobench.m4_verification import mutation  # noqa: E402
from evobench.shared.config import load_settings  # noqa: E402
from evobench.shared.target import load_target  # noqa: E402
from evobench.shared.textio import read_text  # noqa: E402

SAME = ("requirement_mutants_killed", "cheats_failed", "passed")


def rebuild(target, slug: str, cache: Path) -> Path:
    """The working folders of a task, made again from its saved files. Returns the saved files."""
    saved, build = ROOT / "evidence" / "work" / slug, workspace.build_root(target, cache) / slug
    shutil.copytree(saved, build, ignore=shutil.ignore_patterns("spec"))
    shutil.copytree(saved / "spec", specs_dir(target, cache) / slug)
    chosen = json.loads(read_text(saved / "evaluation.json"))["answer_key"]
    for role, key in (("developer", "developer"), ("alt_developer", "alt_developer"), ("mutator", chosen)):
        patch = json.loads(read_text(saved / key / "result.json"))["patch"]
        workspace.prepare(target, slug, role, "", {}, [], cache_dir=cache, patch=patch)
    return saved


def main() -> int:
    target = load_target(ROOT / "config" / "target.click-8.5.1.yaml")
    settings = load_settings(ROOT / "config" / "models.manual.yaml", require_keys=False)      # no AI is called
    if not sys.argv[1:]:
        print(__doc__)
        return 2
    code = 0
    for slug in sys.argv[1:]:
        cache = Path(tempfile.mkdtemp(prefix="ev"))      # a short path: Windows stops at 260 characters
        try:
            saved = json.loads(read_text(rebuild(target, slug, cache) / "mutation.json"))
            report, _, problems = mutation.run(target, settings, slug, cache_dir=cache)
        finally:
            workspace._remove_tree(cache)
        now = report.model_dump() if report else {}
        same = bool(now) and all(now[k] == saved[k] for k in SAME)
        print(f"{'SAME' if same else 'DIFFERENT'}  {slug}: mistakes caught {now.get('requirement_mutants_killed')}, "
              f"cheats that fail {now.get('cheats_failed')} {problems or ''}")
        code = code or int(not same)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
