"""Station 2, dynamic part: which tests really run which functions ("coverage").

The project's whole test suite runs once in Docker under coverage.py, with every executed
line tagged by the test that ran it (pytest-cov "test contexts"). Each line is then mapped
back to the function that holds it, using the line ranges from scanner.py.

This needs a separate "analysis" image: the task image plus coverage and pytest-cov. The
task image judges build (environment/Dockerfile) is NOT changed.

Results are cached in .cache/, because the run takes a few minutes:
  coverage-<name>-<commit12>.json        summary per function (goes into the project map)
  coverage-tests-<name>-<commit12>.json  full list of tests per function (for later stations)
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections import defaultdict
from contextlib import contextmanager
from pathlib import Path

from evobench.shared.config import CACHE_DIR
from evobench.shared.sandbox import TEMPLATES, SandboxError, build_from_text, build_image, env_id, run_script
from evobench.m1_reverse_engineering.scanner import CoverageSummary, FunctionCoverage, ProjectMap
from evobench.shared.target import Target
from evobench.shared.textio import read_text, write_text

COVERAGE_VERSION = "7.18.0"
PYTEST_COV_VERSION = "7.1.0"
SAMPLE_TESTS = 10

# Keep every package already in the task image at its exact version (-c pins them), so the
# tests run under the same pytest as in grading; only the two coverage tools are added.
ANALYSIS_DOCKERFILE = """FROM {base}
RUN pip freeze --exclude-editable > /tmp/keep.txt \\
 && pip install --no-cache-dir -c /tmp/keep.txt coverage=={cov} pytest-cov=={pcov} \\
 && rm /tmp/keep.txt
"""

_PARAMS = re.compile(r"\[.*\]$")


def analysis_image(target: Target) -> str:
    base = build_image(target)
    tag = f"evobench/{target.name}-analysis:{env_id(target)}-cov{COVERAGE_VERSION}"
    text = ANALYSIS_DOCKERFILE.format(base=base, cov=COVERAGE_VERSION, pcov=PYTEST_COV_VERSION)
    return build_from_text(tag, text)


def _paths(target: Target, cache_dir: Path) -> tuple[Path, Path]:
    stem = f"{target.name}-{target.base_commit[:12]}-local" if target.local_path else f"{target.name}-{env_id(target)}"
    return cache_dir / f"coverage-{stem}.json", cache_dir / f"coverage-tests-{stem}.json"


def _base_test(context: str) -> str | None:
    """'tests/test_x.py::test_y[a-b]|run' -> 'tests/test_x.py::test_y'  ('' = import time -> None)."""
    if not context:
        return None
    return _PARAMS.sub("", context.rsplit("|", 1)[0])


def _match_file(files: dict, module_path: str) -> dict | None:
    for key, data in files.items():
        key = key.replace("\\", "/")
        if key == module_path or key.endswith("/" + module_path):
            return data
    return None


def build_coverage(
    pmap: ProjectMap, cov_json: dict, outcomes: dict[str, str]
) -> tuple[CoverageSummary, dict[str, list[str]]]:
    """Turns coverage.py's JSON (with contexts) into per-function numbers. Pure function: easy to test."""
    files = cov_json.get("files", {})
    per_function: dict[str, set[str]] = {}
    numbers: dict[str, tuple[int, int]] = {}
    total_statements = total_covered = 0
    for module in pmap.modules:
        data = _match_file(files, module.path)
        if data is None:
            continue
        executed = set(data.get("executed_lines", []))
        statements = executed | set(data.get("missing_lines", []))
        contexts = {int(k): v for k, v in (data.get("contexts") or {}).items()}
        total_statements += len(statements)
        total_covered += len(executed)
        # The scanner records only module- and class-level functions, so ranges never overlap;
        # a function's nested helpers count as part of it.
        for fn in module.functions:
            lines = [ln for ln in range(fn.body_lineno, fn.end_lineno + 1) if ln in statements]
            tests: set[str] = set()
            for ln in lines:
                tests |= {t for c in contexts.get(ln, []) if (t := _base_test(c))}
            per_function[fn.id] = tests
            numbers[fn.id] = (len(lines), sum(ln in executed for ln in lines))

    # A test that touches few functions is a focused example of what it tests: show those first.
    breadth: dict[str, int] = defaultdict(int)
    for tests in per_function.values():
        for t in tests:
            breadth[t] += 1
    summary = CoverageSummary(
        tool=f"coverage {COVERAGE_VERSION} + pytest-cov {PYTEST_COV_VERSION}",
        tests_passed=sum(o == "passed" for o in outcomes.values()),
        tests_failed=sum(o == "failed" for o in outcomes.values()),
        statements=total_statements, covered=total_covered,
    )
    full: dict[str, list[str]] = {}
    for fid, tests in per_function.items():
        ordered = sorted(tests, key=lambda t: (breadth[t], t))
        full[fid] = sorted(tests)
        statements, covered = numbers[fid]
        summary.functions[fid] = FunctionCoverage(statements=statements, covered=covered, tests=len(tests),
                                                  sample_tests=ordered[:SAMPLE_TESTS])
    return summary, full


def measure(target: Target, pmap: ProjectMap, *, cache_dir: str | Path = CACHE_DIR, refresh: bool = False,
            timeout: int = 3600) -> CoverageSummary:
    """Runs the suite under coverage in Docker (once; cached) and returns the per-function summary."""
    if pmap.commit != target.base_commit:
        raise ValueError("coverage is measured at the pinned base commit only")
    cache_dir = Path(cache_dir)
    summary_path, full_path = _paths(target, cache_dir)
    if summary_path.exists() and full_path.exists() and not refresh:
        return CoverageSummary.model_validate_json(read_text(summary_path))

    if target.local_path:
        cov_json, outcomes = _run_local(target, pmap, cache_dir, timeout)
        return _save(target, pmap, cov_json, outcomes, cache_dir, tool_note=" (local run, no Docker)")

    image = analysis_image(target)
    with tempfile.TemporaryDirectory() as d:
        work = Path(d)
        shutil.copy(TEMPLATES / "outcomes_plugin.py", work / "outcomes_plugin.py")
        script = [
            "set -u",
            "cd /app",
            "export COVERAGE_FILE=/work/.coverage PYTHONDONTWRITEBYTECODE=1",
            "EVOBENCH_OUTCOMES=/work/outcomes.json PYTHONPATH=/work "
            f"python -m pytest -q -p no:cacheprovider -p outcomes_plugin --cov={pmap.package} "
            f"--cov-context=test --cov-report= {target.test_dir} > /work/pytest.log 2>&1 || true",
            "python -m coverage json --show-contexts -o /work/coverage.json > /work/json.log 2>&1 || true",
        ]
        run_script(image, work, script, timeout=timeout)
        if not (work / "coverage.json").exists():
            log = read_text(work / "pytest.log", lenient=True)[-3000:] if (work / "pytest.log").exists() else ""
            jlog = read_text(work / "json.log", lenient=True)[-2000:] if (work / "json.log").exists() else ""
            raise SandboxError(f"coverage produced no report.\npytest log:\n{log}\ncoverage log:\n{jlog}")
        cov_json = json.loads(read_text(work / "coverage.json"))
        outcomes_file = work / "outcomes.json"
        outcomes = json.loads(read_text(outcomes_file)) if outcomes_file.exists() else {}
    return _save(target, pmap, cov_json, outcomes, cache_dir)


def _save(target: Target, pmap: ProjectMap, cov_json: dict, outcomes: dict, cache_dir: Path,
          tool_note: str = "") -> CoverageSummary:
    summary_path, full_path = _paths(target, cache_dir)
    summary, full = build_coverage(pmap, cov_json, outcomes)
    summary.tool += tool_note
    if not summary.functions:
        raise SandboxError("coverage report matched none of the project's files")
    cache_dir.mkdir(parents=True, exist_ok=True)
    write_text(full_path, json.dumps(full, indent=0, sort_keys=True))
    write_text(summary_path, summary.model_dump_json(indent=1))
    return summary


_NOT_COPIED = shutil.ignore_patterns(".git", "__pycache__", ".venv", "venv", "node_modules", ".cache", ".tox", ".env")
PYTEST_VERSION = "8.4.1"   # the same pytest the task image installs (config/target*.yaml)


def _own_python(target: Target, cache_dir: Path) -> Path:
    """A private environment for ONE project: the test tools, the project and everything it and its tests need."""
    venv = cache_dir / f"venv-{target.name}-{target.base_commit[:12]}"
    py = venv / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    if (venv / "ready").exists():
        return py
    subprocess.run([sys.executable, "-m", "venv", "--clear", str(venv)], check=True, capture_output=True)
    with tempfile.TemporaryDirectory() as d:
        copy = Path(d) / "project"
        shutil.copytree(target.local_path, copy, ignore=_NOT_COPIED)
        # Projects that take their version from git have no git here: tell the build tool the version.
        version = target.base_tag if target.base_tag[:1].isdigit() else "0"
        env = {**os.environ, "SETUPTOOLS_SCM_PRETEND_VERSION": version}
        # A folder of scripts cannot be installed (no packaging file): then only what it needs is installed.
        pyproject = read_text(copy / "pyproject.toml", lenient=True) if (copy / "pyproject.toml").exists() else ""
        can_install = (copy / "setup.py").exists() or "[build-system]" in pyproject or "[project]" in pyproject
        res = subprocess.run([str(py), "-m", "pip", "install", "--quiet", f"pytest=={PYTEST_VERSION}",
                              f"coverage=={COVERAGE_VERSION}", f"pytest-cov=={PYTEST_COV_VERSION}",
                              *([str(copy)] if can_install else []), *(target.test_requires or [])],
                             cwd=d, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
                             timeout=900)
    if res.returncode != 0:
        raise SandboxError(f"could not install {target.name} and its test tools:\n{res.stderr[-2000:]}")
    write_text(venv / "ready", "ok\n")
    return py


def _local_python(cache_dir: Path, target: Target | None = None) -> Path:
    """A private virtual environment (.cache/venv-coverage) with the pinned test tools, made once.
    The user's own Python is not changed. A project with a `test_requires` list gets its own environment."""
    if target is not None and target.test_requires is not None:
        return _own_python(target, cache_dir)
    venv = cache_dir / "venv-coverage"
    py = venv / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    if not py.exists():
        subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True, capture_output=True)
    probe = subprocess.run([str(py), "-c", "import pytest, coverage, pytest_cov"], capture_output=True)
    if probe.returncode != 0:
        res = subprocess.run([str(py), "-m", "pip", "install", "--quiet", f"pytest=={PYTEST_VERSION}",
                              f"coverage=={COVERAGE_VERSION}", f"pytest-cov=={PYTEST_COV_VERSION}"],
                             capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
        if res.returncode != 0:
            raise SandboxError(f"could not install the test tools into {venv}:\n{res.stderr[-2000:]}")
    return py


@contextmanager
def local_copy(target: Target, cache_dir: Path):
    """A temporary copy of target.local_path, ready to run its tests: (python, copy, work folder, environment).
    The user's folder gets no new files."""
    py = _local_python(cache_dir, target)
    with tempfile.TemporaryDirectory() as d:
        work = Path(d)
        copy = work / "project"
        shutil.copytree(target.local_path, copy, ignore=_NOT_COPIED)
        # Install the copy (editable, like `pip install -e /app` in Docker): some tests read the
        # installed package's version, so putting src/ on the path is not enough.
        # (A project with its own environment is installed there already; PYTHONPATH makes this copy win.)
        path = [str(work)]
        if target.test_requires is None:
            inst = subprocess.run([str(py), "-m", "pip", "install", "--quiet", "--no-deps", "-e", str(copy)],
                                  capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
            if inst.returncode != 0:
                raise SandboxError(f"could not install the project copy:\n{inst.stderr[-2000:]}")
        else:
            path += [str(p) for p in (copy / "src", copy) if p.is_dir()]
        yield py, copy, work, {
            **os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": os.pathsep.join(path),
            # some tests start the project's own command: it is in the environment's folder
            "PATH": str(py.parent) + os.pathsep + os.environ.get("PATH", "")}


def _run_local(target: Target, pmap: ProjectMap, cache_dir: Path, timeout: int) -> tuple[dict, dict]:
    """Runs the project's own tests under coverage on THIS computer (no Docker). Results differ slightly from the
    Linux Docker run: tests for Linux-only behaviour are skipped or fail on Windows (reported in the summary)."""
    with local_copy(target, cache_dir) as (py, copy, work, env):
        shutil.copy(TEMPLATES / "outcomes_plugin.py", work / "outcomes_plugin.py")
        env |= {"COVERAGE_FILE": str(work / ".coverage"), "EVOBENCH_OUTCOMES": str(work / "outcomes.json")}
        run = subprocess.run([str(py), "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "outcomes_plugin",
                              f"--cov={'.' if pmap.all_code else pmap.package}", "--cov-context=test",
                              "--cov-report=", target.test_dir],
                             cwd=copy, env=env, capture_output=True, text=True, encoding="utf-8",
                             errors="replace", timeout=timeout, stdin=subprocess.DEVNULL)
        write_text(cache_dir / f"coverage-{target.name}-{target.base_commit[:12]}-local.log",
                   run.stdout[-200000:] + "\n" + run.stderr[-20000:])
        subprocess.run([str(py), "-m", "coverage", "json", "--show-contexts", "-o", str(work / "coverage.json")],
                       cwd=copy, env=env, capture_output=True, timeout=600)
        if not (work / "coverage.json").exists():
            raise SandboxError(f"coverage produced no report.\npytest log:\n{run.stdout[-3000:]}\n{run.stderr[-2000:]}")
        cov_json = json.loads(read_text(work / "coverage.json"))
        outcomes_file = work / "outcomes.json"
        outcomes = json.loads(read_text(outcomes_file)) if outcomes_file.exists() else {}
    return cov_json, outcomes


def tests_for(target: Target, function_id: str, *, cache_dir: str | Path = CACHE_DIR) -> list[str]:
    """Every test that runs at least one line of `function_id` (after measure() has run)."""
    _, full_path = _paths(target, Path(cache_dir))
    return json.loads(read_text(full_path)).get(function_id, [])
