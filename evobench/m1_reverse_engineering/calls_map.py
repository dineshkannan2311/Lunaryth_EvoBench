"""Real calls, seen while the project's own tests ran (no AI). They add links that nobody can read from the text:
`x.save()` where the type of x is unknown, a method of a subclass, getattr(self, "do_" + name).

A separate run from the coverage run, so the saved test results never change. Saved in .cache/calls-<project>.json.
Only code that the tests run is seen, so this ADDS to the links read from the code and never removes one.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

from evobench.shared.config import CACHE_DIR
from evobench.shared.target import Target
from evobench.shared.textio import read_text

PLUGIN = Path(__file__).with_name("calls_plugin.py")
Call = tuple[str, int, str, int]         # file, line -> file, line


def _path(target: Target, cache_dir: Path) -> Path:
    return Path(cache_dir) / f"calls-{target.name}-{target.base_commit[:12]}.json"


def record(target: Target, *, cache_dir: str | Path = CACHE_DIR, refresh: bool = False, timeout: int = 1800) -> str:
    """Runs the tests once and saves the calls. Returns "" or why there are none (the graph works without them)."""
    from evobench.m1_reverse_engineering.coverage_map import local_copy

    out = _path(target, Path(cache_dir))
    if out.exists() and not refresh:
        return ""
    if not target.local_path or not target.test_dir:
        return "no tests on this computer"
    with local_copy(target, Path(cache_dir)) as (py, copy, work, env):
        shutil.copy(PLUGIN, work / "calls_plugin.py")
        env |= {"EVOBENCH_ROOT": str(copy), "EVOBENCH_CALLS": str(work / "calls.json")}
        try:
            run = subprocess.run([str(py), "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "calls_plugin",
                                  target.test_dir], cwd=copy, env=env, capture_output=True, text=True,
                                 encoding="utf-8", errors="replace", timeout=timeout, stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            return f"the tests took more than {timeout} seconds"
        if not (work / "calls.json").exists():
            return (run.stdout + run.stderr)[-500:]
        shutil.copy(work / "calls.json", out)
    return ""


def load(target: Target, cache_dir: str | Path = CACHE_DIR) -> list[Call]:
    path = _path(target, Path(cache_dir))
    return [tuple(c) for c in json.loads(read_text(path))] if path.exists() else []


def links(calls: list[Call], nodes: list) -> set[tuple[str, str]]:
    """(caller, called) ids. `nodes` are the graph's; calls from or into test files match none and drop out."""
    by_file: dict[str, list] = {}
    for n in nodes:
        if n.kind == "function":
            by_file.setdefault(n.path, []).append(n)

    def owner(path: str, line: int) -> str | None:
        inside = [n for n in by_file.get(path, []) if n.lineno <= line <= n.end_lineno]
        return min(inside, key=lambda n: n.end_lineno - n.lineno).id if inside else None

    places = {p: owner(*p) for c in calls for p in (c[:2], c[2:])}
    found = {(places[c[:2]], places[c[2:]]) for c in calls}
    return {(a, b) for a, b in found if a and b and a != b}
