"""Rebuilds the builders' private project copies (repo/) from their saved answers, on a machine that does not have
them (the copies are big and were not carried over from the office laptop).

For each task and each answer-key role (developer, alt_developer): a clean copy of the project at the pinned commit
is made in .cache/build/<project>/<slug>/<role>/repo and that role's own saved patch (result.json -> patch) is
applied. Nothing else in the role folder changes. Mutation testing reads these copies.

    python scripts/restore_repos.py [slug ...] --target config/target.click-8.5.1.yaml
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from evobench.m3_forward_engineering import workspace  # noqa: E402
from evobench.shared.target import load_target  # noqa: E402
from evobench.shared.textio import read_text, write_text  # noqa: E402

KEY_ROLES = ("developer", "alt_developer")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("slugs", nargs="*")
    ap.add_argument("--target", default=None)
    args = ap.parse_args()
    target = load_target(args.target)
    build = ROOT / ".cache" / "build" / f"{target.name}-{target.base_commit[:12]}"
    slugs = args.slugs or sorted(p.name for p in build.iterdir() if (p / "developer" / "result.json").exists())
    code = 0
    for slug in slugs:
        for role in KEY_ROLES:
            folder = workspace.role_dir(target, slug, role)
            if (folder / "repo").exists():
                print(f"{slug} / {role}: repo/ already there, kept")
                continue
            patch = json.loads(read_text(folder / "result.json"))["patch"]
            info = workspace.load_info(folder)
            try:
                # prepare() keeps the brief and role record as they were; it only adds repo/ with the patch applied.
                brief = read_text(folder / "BRIEF.md")
                workspace.prepare(target, slug, role, brief, {}, info.withheld, patch=patch)
            except Exception as err:  # report, keep going
                print(f"{slug} / {role}: FAILED: {err}")
                code = 1
                continue
            role_json = folder / "role.json"
            restored = workspace.RoleInfo.model_validate_json(read_text(role_json))
            if restored.inputs != info.inputs:  # put the original record of inputs back (prepare rewrote it)
                write_text(role_json, info.model_dump_json(indent=1))
            print(f"{slug} / {role}: repo/ restored with its own answer key")
        code = restore_mutator(target, slug) or code
    return code


def restore_mutator(target, slug: str) -> int:
    """The Mutator's copy = the project with the CHOSEN answer key applied (as mutation.run_mutator made it)."""
    folder = workspace.role_dir(target, slug, "mutator")
    if not (folder / "result.json").exists() or (folder / "repo").exists():
        return 0
    evaluation = json.loads(read_text(folder.parent / "evaluation.json"))
    key = evaluation.get("answer_key")
    if not key:
        print(f"{slug} / mutator: no answer key chosen; skipped")
        return 1
    patch = json.loads(read_text(workspace.role_dir(target, slug, key) / "result.json"))["patch"]
    info = workspace.load_info(folder)
    workspace.prepare(target, slug, "mutator", read_text(folder / "BRIEF.md"), {}, info.withheld, patch=patch)
    write_text(folder / "role.json", info.model_dump_json(indent=1))
    print(f"{slug} / mutator: repo/ restored with the chosen key ({key})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
