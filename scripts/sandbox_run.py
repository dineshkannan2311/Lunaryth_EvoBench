"""Lets a Stage 3 builder run things in the offline click Docker image, from its own folder only.

    python scripts\\sandbox_run.py <role folder> --existing [test files ...]
        Developer: the project's existing tests with YOUR change applied; lists tests that passed before
        and fail now (whole suite when no file is given).
    python scripts\\sandbox_run.py <role folder> --script out/try.py
        Developer: runs one of your own scripts with your change applied and prints its output.
    python scripts\\sandbox_run.py <role folder> --feature
        Tester: runs out/test_task_feature.py against the UNCHANGED project; every test should fail.
"""

from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from evobench.m3_forward_engineering import workspace  # noqa: E402
from evobench.m1_reverse_engineering.preflight import baseline  # noqa: E402
from evobench.shared.sandbox import build_image, run_script, run_tests  # noqa: E402
from evobench.shared.target import load_target  # noqa: E402
from evobench.shared.textio import read_text, write_text  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("folder")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--existing", nargs="*")
    g.add_argument("--script")
    g.add_argument("--feature", action="store_true")
    args = p.parse_args()
    folder = Path(args.folder).resolve()
    info = workspace.load_info(folder)
    target = load_target(info.target_file or None)   # the same project the folder was made for

    if args.feature:
        if info.role not in ("tester", "repair_tests"):
            print("--feature is for the tester (and the test repairer) only")
            return 1
        test = read_text(folder / "out" / target.feature_test_file)
        path = f"{target.test_dir}/{target.feature_test_file}"
        run = run_tests(target, feature_test=test, select=path)
        if not run.outcomes:
            print("NO TESTS COLLECTED. pytest output:\n" + run.log[-4000:])
            return 1
        for t, o in sorted(run.outcomes.items()):
            print(f"  {o:<8} {t}")
        passed = [t for t, o in run.outcomes.items() if o == "passed"]
        print(f"{len(run.outcomes)} tests: {len(passed)} pass on the unchanged project (should be 0)")
        errors = [ln for ln in run.log.splitlines() if ln.startswith("E ") and ("Error" in ln)]
        kinds = sorted({ln.split(":")[0][2:].strip() for ln in errors})
        print("error kinds seen (expect missing-feature errors such as TypeError/AttributeError/AssertionError): "
              + (", ".join(kinds[:12]) or "none"))
        print("pytest output (last part):\n" + run.log[-3000:])
        return 0

    if info.role in ("tester", "repair_tests"):
        print("the tester runs only --feature (against the unchanged project)")
        return 1
    patch = workspace.diff(folder / "repo")
    if args.script is not None:
        src = folder / args.script
        image = build_image(target)
        with tempfile.TemporaryDirectory() as d:
            work = Path(d)
            write_text(work / "change.patch", patch if patch.endswith("\n") or not patch else patch + "\n")
            shutil.copy(src, work / "try.py")
            script = ["cd /app"]
            if patch.strip():
                script.append("git apply --whitespace=nowarn /work/change.patch || echo 'PATCH DID NOT APPLY'")
            script += ["mkdir -p /tmp/try && cd /tmp/try", "python /work/try.py > /work/out.txt 2>&1 || true"]
            run_script(image, work, script, timeout=600)
            print(read_text(work / "out.txt", lenient=True)[-8000:])
        return 0

    files = args.existing or []
    run = run_tests(target, patch=patch or None, select=" ".join(files) or None)
    if not run.patch_applied:
        print("YOUR CHANGE DID NOT APPLY:\n" + run.log[-3000:])
        return 1
    base = set(baseline(target))
    if files:
        base = {t for t in base if any(t.startswith(f) for f in files)}
    broken = sorted(t for t in base if run.outcomes.get(t) != "passed")
    print(f"existing tests run: {len(run.outcomes)}; passed before and still pass: {len(base) - len(broken)}; "
          f"BROKEN by your change: {len(broken)}")
    for t in broken[:40]:
        print(f"  broken: {t}")
    if broken:
        print("pytest output (last part):\n" + run.log[-4000:])
    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main())
