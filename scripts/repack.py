"""Re-packs finished Harbor tasks with the CURRENT templates (task.toml, Dockerfile, test.sh, grader), keeping
the task's own content exactly: instruction.md, the answer key, the hidden tests and both test lists. No AI, no
re-measuring. Use it after a template change, then run Harbor again.

    python scripts/repack.py <tasks folder or one task> --out <new folder> [--target config/target.click-8.5.1.yaml]
                             [--p2p-from-harbor jobs/v2-check]

--p2p-from-harbor widens each task's pass_to_pass list (old tests that must keep passing) with Linux evidence:
a test is added only when it is in config/linux-tests/<name>-<commit12>.json (measured twice in Docker) AND it
passed in that task's real Harbor nop run AND in its oracle run (outcomes.json of both). The task's own guard
tests (feature-file tests that check unchanged behaviour) are kept. Nothing is ever removed silently: a listed
test that is missing from the evidence stops the task.

The new folders are sealed again (MANIFEST.sha256). The old folders are not touched.
"""

from __future__ import annotations

import argparse
import json
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from evobench.m6_package_and_judge.package import TaskSpec, write_task  # noqa: E402
from evobench.shared.target import load_target  # noqa: E402
from evobench.shared.textio import read_text  # noqa: E402


def spec_from_folder(task: Path, feature_test_file: str) -> TaskSpec:
    meta = tomllib.loads(read_text(task / "task.toml"))
    keywords = meta["task"].get("keywords", [])
    return TaskSpec(
        task_id=task.name,
        title=meta["task"]["description"],
        instruction=read_text(task / "instruction.md"),
        solution_patch=read_text(task / "solution" / "solution.patch"),
        feature_test=read_text(task / "tests" / feature_test_file),
        fail_to_pass=json.loads(read_text(task / "tests" / "fail_to_pass.json")),
        pass_to_pass=json.loads(read_text(task / "tests" / "pass_to_pass.json")),
        family=meta["metadata"].get("family", "general"),
        difficulty=meta["metadata"].get("difficulty", "medium"),
        keywords=keywords[2:],  # write_task adds "feature-development" and the project name again
    )


def widened_p2p(spec: TaskSpec, linux: set[str], jobs: Path) -> tuple[list[str] | None, str]:
    """The pass_to_pass list proven on Linux by the task's own Harbor runs, or None with the reason."""
    outcomes = {}
    for agent in ("nop", "oracle"):
        found = sorted((jobs / spec.task_id / agent).glob("**/verifier/outcomes.json"))
        if not found:
            return None, f"no Harbor {agent} outcomes under {jobs / spec.task_id / agent}"
        outcomes[agent] = json.loads(read_text(found[-1]))
    proven = {t for t in linux if outcomes["nop"].get(t) == "passed" and outcomes["oracle"].get(t) == "passed"}
    guards = [t for t in spec.pass_to_pass if t not in linux]
    lost = sorted(t for t in spec.pass_to_pass if t in linux and t not in proven)
    if lost:
        return None, f"{len(lost)} listed old tests did not pass in both Harbor runs, e.g. {lost[:3]}"
    return sorted(proven | set(guards)), f"{len(spec.pass_to_pass)} -> {len(proven | set(guards))} old tests"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("source", help="a folder of tasks, or one task folder")
    ap.add_argument("--out", required=True, help="where the re-packed tasks go")
    ap.add_argument("--target", default=None, help="project settings (default config/target.yaml)")
    ap.add_argument("--p2p-from-harbor", default=None, help="folder of Harbor jobs: <task>/nop and <task>/oracle")
    args = ap.parse_args()

    target = load_target(args.target)
    linux: set[str] = set()
    if args.p2p_from_harbor:
        linux_file = ROOT / "config" / "linux-tests" / f"{target.name}-{target.base_commit[:12]}.json"
        linux = set(json.loads(read_text(linux_file)))
    src = Path(args.source)
    tasks = [src] if (src / "task.toml").exists() else sorted(p for p in src.iterdir() if (p / "task.toml").exists())
    if Path(args.out).resolve() in {t.resolve() for t in tasks} | {src.resolve()}:
        print("--out must be a different folder from the source")
        return 2
    for task in tasks:
        spec = spec_from_folder(task, target.feature_test_file)
        old = tomllib.loads(read_text(task / "task.toml"))["metadata"]["base_commit"]
        if old != target.base_commit:
            print(f"{task.name}: made for commit {old[:12]}, but the target is {target.base_commit[:12]}; skipped")
            continue
        if args.p2p_from_harbor:
            p2p, note = widened_p2p(spec, linux, Path(args.p2p_from_harbor))
            if p2p is None:
                print(f"{task.name}: NOT re-packed: {note}")
                continue
            print(f"{task.name}: pass_to_pass {note}")
            spec = spec.model_copy(update={"pass_to_pass": p2p})
        out = write_task(spec, target, args.out)
        print(f"{task.name}: re-packed -> {out}  (f2p {len(spec.fail_to_pass)}, p2p {len(spec.pass_to_pass)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
