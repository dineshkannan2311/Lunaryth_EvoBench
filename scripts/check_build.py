"""Checks a helper's work with the factory's own checker (the same one the stations use).

    .venv\\Scripts\\python scripts\\check_build.py <role folder>

Works for every role: developer, alt_developer, tester, mutator, repair_wording, repair_tests.
Prints "OK: ..." or the list of problems (exit code 1). It never saves anything.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from evobench.m3_forward_engineering import roles, station, workspace  # noqa: E402
from evobench.m4_verification import mutation  # noqa: E402
from evobench.m5_self_healing import repair  # noqa: E402
from evobench.shared.config import ModelChoice  # noqa: E402
from evobench.shared.target import load_target  # noqa: E402
from evobench.shared.textio import read_text  # noqa: E402


def _report(problems: list[str], ok: str) -> int:
    if problems:
        print(f"{len(problems)} problem(s):")
        for p in problems[:50]:
            print(f"  - {p}")
        return 1
    print(f"OK: {ok}")
    return 0


def _repair(folder: Path, info, target) -> int:
    history = repair.load_history(target, info.slug)
    current = history.rounds[-1]
    out = folder / "out"
    if not (out / "changes.json").exists():
        return _report(["not finished: write out/changes.json"], "")
    changes = repair._changes(out / "changes.json")
    if info.role == "repair_wording":
        before = station.specs_dir(target) / info.slug / "instruction.md"
        problems = repair.check_wording(read_text(before), read_text(out / "instruction.md"),
                                        current.wording.orders, changes)
        return _report(problems, f"{len(changes)} points settled")
    tester = roles.TesterResult.model_validate_json(
        read_text(workspace.role_dir(target, info.slug, "tester") / "result.json"))
    ambiguities = roles.parse_ambiguities(read_text(out / "ambiguities.json")) \
        if (out / "ambiguities.json").exists() else []
    instruction = station.instruction_for(target, info.slug)
    problems, coverage, _ = repair.check_test_repair(tester.test_file, read_text(out / target.feature_test_file),
                                                     tester.probes, ambiguities, instruction,
                                                     current.tests.orders, changes, target)
    return _report(problems, f"{len(changes)} work orders handled, {len(coverage)} requirements covered")


def main() -> int:
    folder = Path(sys.argv[1]).resolve()
    info = workspace.load_info(folder)
    target = load_target(info.target_file or None)   # the same project the folder was made for
    if info.role in ("repair_wording", "repair_tests"):
        return _repair(folder, info, target)
    if info.role == "mutator":
        path = folder / "out" / "mutants.json"
        if not path.exists():
            return _report(["not finished: write out/mutants.json"], "")
        try:
            ans = mutation.MutatorAnswer.model_validate_json(read_text(path))
        except Exception as err:  # report, do not crash
            return _report([f"out/mutants.json does not match the format: {str(err)[:1500]}"], "")
        repo = folder / "repo"
        paths = mutation._source_paths(repo)
        n = len(roles.requirements_of(station.instruction_for(target, info.slug)))
        problems = mutation.check_mutator(ans, n, mutation._texts(repo, paths, base=False),
                                          mutation._texts(repo, paths, base=True))
        return _report(problems, f"{len(ans.mutants)} requirement mistakes, {len(ans.cheats)} cheats")
    if not station.done_signal(info.role, folder, target):
        need = "out/test_task_feature.py, out/probes.py and out/ambiguities.json" if info.role == "tester" \
            else "out/approach.md"
        print(f"not finished: write {need} first")
        return 1
    instruction = station.instruction_for(target, info.slug)
    choice = ModelChoice(provider="manual", model="check", temperature=0)
    result, problems = station.collect(info.role, folder, target, choice, instruction)
    if info.role == "tester":
        ok = "" if problems else (f"tests cover {sum(1 for v in result.coverage.values() if v)}/"
                                  f"{len(result.coverage)} requirements, {len(result.probe_tags)} probes, "
                                  f"{len(result.ambiguities)} unclear points")
    else:
        ok = "" if problems else f"change touches {', '.join(result.files)}"
    return _report(problems, ok)


if __name__ == "__main__":
    sys.exit(main())
