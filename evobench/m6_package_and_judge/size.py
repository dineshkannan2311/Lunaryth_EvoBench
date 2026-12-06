"""Task size: how much a solver must get right, counted by plain code from the task's own files. No AI is involved,
so the result does not depend on which models happen to be available (Gayu, 6 Dec 2026).

Four counts, each worth 0, 1 or 2 points:
    rules          numbered requirements in instruction.md      1 point from 9, 2 points from 12
    files          files the reference solution changes        1 point from 2, 2 points from 3
    lines added    lines the reference solution adds           1 point from 40, 2 points from 70
    secret tests   feature tests (fail_to_pass)                1 point from 30, 2 points from 60
Total 0-2 = easy, 3-5 = medium, 6-8 = hard. This label is the `difficulty` in task.toml. What outside AI students did
is kept apart (evidence/fairness/<task>/report.json, "Solved by" on the proof sheet).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from evobench.shared.textio import read_text

SCALE = {"rules": (9, 12), "files": (2, 3), "added": (40, 70), "tests": (30, 60)}   # 1 point, 2 points from here
LABELS = ((2, "easy"), (5, "medium"), (8, "hard"))                                 # highest total for each label


@dataclass(frozen=True)
class Size:
    rules: int
    files: int
    added: int
    tests: int

    @property
    def points(self) -> int:
        return sum(sum(getattr(self, name) >= step for step in steps) for name, steps in SCALE.items())

    @property
    def label(self) -> str:
        return next(label for top, label in LABELS if self.points <= top)

    def source(self) -> str:
        return (f"task size, plain code: {self.rules} rules, {self.files} file(s) changed, {self.added} lines added, "
                f"{self.tests} secret tests = {self.points} of 8 points (0-2 easy, 3-5 medium, 6-8 hard)")


def measure(instruction: str, patch: str, tests: int) -> Size:
    body = instruction.split("## What to build", 1)[-1].split("## Examples", 1)[0]
    return Size(rules=len(re.findall(r"^\d+\. ", body, re.M)),
                files=len(re.findall(r"^\+\+\+ b/", patch, re.M)),
                added=sum(1 for line in patch.splitlines() if line.startswith("+") and not line.startswith("+++")),
                tests=tests)


def of_task(task: Path) -> Size:
    """The size of a packed task, from its own files."""
    patch = read_text(next((task / "solution").glob("*.patch")))
    tests = len(json.loads(read_text(task / "tests" / "fail_to_pass.json")))
    return measure(read_text(task / "instruction.md"), patch, tests)
