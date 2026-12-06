"""Measures a candidate task in Docker and decides which tests count.

fail_to_pass = feature tests that FAIL on the original code and PASS with the answer key.
pass_to_pass = the project's own tests that pass before AND after the answer key.
A candidate is rejected if the answer key breaks any existing test or no feature test qualifies.
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field

from evobench.m1_reverse_engineering.preflight import baseline
from evobench.shared.config import PROJECT_ROOT
from evobench.shared.sandbox import is_local, run_tests
from evobench.shared.target import Target
from evobench.shared.textio import read_text


@dataclass
class Measurement:
    fail_to_pass: list[str]
    pass_to_pass: list[str]
    problems: list[str] = field(default_factory=list)
    note: str = ""

    @property
    def ok(self) -> bool:
        return not self.problems


def linux_tests(target: Target) -> set[str] | None:
    """The project's tests that pass on Linux (measured once in Docker, config/linux-tests/<name>-<commit12>.json)."""
    path = PROJECT_ROOT / "config" / "linux-tests" / f"{target.name}-{target.base_commit[:12]}.json"
    return set(json.loads(read_text(path))) if path.exists() else None


def keep_linux_safe(target: Target, tests: set[str], guards: list[str]) -> tuple[list[str], str]:
    """The judges grade on Linux. Lesson (3 Dec): tasks packed on Windows listed 27 click tests that only run on
    Windows as "must keep passing"; on Linux they are skipped, so even the right answer would have scored 0."""
    if not is_local(target) or sys.platform != "win32":
        return sorted(tests), ""
    linux = linux_tests(target)
    if linux is None:
        return sorted(tests), "measured on Windows only: run the Harbor check on Linux before you hand this task in"
    kept = sorted((tests & linux) | set(guards))
    return kept, f"{len(tests) - len(kept)} tests that only run on Windows were left out (the judges use Linux)"


def measure(target: Target, solution_patch: str, feature_test: str,
            unchanged_tests: frozenset[str] = frozenset()) -> Measurement:
    """unchanged_tests: feature tests (e.g. "TestX::test_y") that only check that existing behaviour is unchanged.
    They pass without the feature by design, so they become pass_to_pass (nop stays 0.0, they still guard)."""
    feature_path = target.feature_path
    base_ok = set(baseline(target))

    before = run_tests(target, feature_test=feature_test, select=feature_path)
    after = run_tests(target, patch=solution_patch, feature_test=feature_test)

    problems: list[str] = []
    if not after.patch_applied:
        problems.append("answer key (solution.patch) does not apply to the base commit")

    feature_ids = sorted(t for t in after.outcomes if t.startswith(feature_path + "::"))
    if not feature_ids:
        problems.append("no feature tests were collected")
    f2p = [t for t in feature_ids if after.outcomes[t] == "passed" and before.outcomes.get(t) != "passed"]
    guards = [t for t in feature_ids if t.split("::", 1)[1] in unchanged_tests
              and before.outcomes.get(t) == "passed" and after.outcomes[t] == "passed"]
    always_pass = [t for t in feature_ids if before.outcomes.get(t) == "passed" and t not in guards]
    failing_with_key = [t for t in feature_ids if after.outcomes[t] != "passed"]
    if always_pass:
        problems.append(f"{len(always_pass)} feature tests already pass without the feature: {always_pass[:5]}")
    if failing_with_key:
        problems.append(f"{len(failing_with_key)} feature tests fail even with the answer key: {failing_with_key[:5]}")

    broken = sorted(t for t in base_ok if after.outcomes.get(t) != "passed")
    if broken:
        problems.append(f"answer key breaks {len(broken)} existing tests: {broken[:5]}")
    p2p, note = keep_linux_safe(target, {t for t in base_ok if after.outcomes.get(t) == "passed"} | set(guards), guards)

    if not f2p and "no feature tests were collected" not in problems:
        problems.append("no feature test goes from fail to pass")
    return Measurement(f2p, p2p, problems, note)
