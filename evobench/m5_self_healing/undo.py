"""Takes back the part of a repair that went too far (plain code, no AI, no repair round used).

A repair must clarify, not invent. The sign that it invented something: a test ADDED OR CHANGED by the last repair
round fails with BOTH independent answer keys, which were written from the text before that repair. Then
  - the requirements behind those tests get their old text back,
  - every test of that round about those requirements goes back to its old version (new ones are removed),
  - the Tester's open questions about them come back, so they are reported as known limits.
Everything else the round fixed is kept. What was taken back is listed in repair-history.json ("undone"), because a
person may want to look: both answer keys could also share a mistake.
"""

from __future__ import annotations

import ast
import re

from evobench.m3_forward_engineering import roles


def _spans(src: str) -> dict[str, tuple[int, int]]:
    """Test name -> its lines (decorators included), as a slice of src.splitlines()."""
    return {name: (min([node.lineno, *(d.lineno for d in node.decorator_list)]) - 1, node.end_lineno)
            for name, node in roles._test_functions(ast.parse(src))}


def _texts(src: str) -> dict[str, str]:
    lines = src.splitlines()
    return {name: "\n".join(lines[a:b]) for name, (a, b) in _spans(src).items()}


def restore_tests(new: str, old: str, names: set[str]) -> str:
    lines, old_texts = new.splitlines(), _texts(old)
    for name, (a, b) in sorted(_spans(new).items(), key=lambda kv: -kv[1][0]):
        if name in names:
            lines[a:b] = old_texts[name].splitlines() if name in old_texts else []
    return re.sub(r"\n{4,}", "\n\n\n", "\n".join(lines)).rstrip("\n") + "\n"


def _blocks(text: str) -> dict[int, tuple[int, int]]:
    """Requirement number -> its lines under '## What to build'."""
    lines, out, inside, current = text.splitlines(), {}, False, None
    for i, line in enumerate([*lines, "## end"]):
        starts = re.match(r"(\d+)\.\s", line) if inside else None
        if current and (starts or line.startswith("## ")):
            end = i
            while not lines[end - 1].strip():
                end -= 1
            out[current[0]], current = (current[1], end), None
        if line.startswith("## "):
            inside = line.strip() == "## What to build"
        elif starts:
            current = (int(starts.group(1)), i)
    return out


def changed_requirements(new: str, old: str) -> set[int]:
    a, b = roles.requirements_of(new), roles.requirements_of(old)
    return {i for i in range(1, len(a) + 1) if i > len(b) or a[i - 1] != b[i - 1]}


def restore_requirements(new: str, old: str, numbers: set[int]) -> str | None:
    """None when a requirement to restore did not exist before (then the whole round is taken back)."""
    lines, old_lines, was, now = new.splitlines(), old.splitlines(), _blocks(old), _blocks(new)
    if not numbers <= set(was):
        return None
    for n in sorted(numbers, reverse=True):
        (a, b), (c, d) = now[n], was[n]
        lines[a:b] = old_lines[c:d]
    return "\n".join(lines) + ("\n" if new.endswith("\n") else "")


def failing_with_both(findings) -> set[str]:
    """Short names of the tests the Evaluator saw failing with both independent answer keys."""
    return {f.detail.split(" fails with BOTH")[0].split("[")[0].rsplit("::", 1)[-1]
            for f in findings if f.route == "repair-tests" and " fails with BOTH" in f.detail}


def take_back(failing: set[str], tests: str, old_tests: str, text: str, old_text: str,
              coverage: dict[str, list[str]]) -> tuple[str, str, set[str], set[int]] | None:
    """(tests, task text, names taken back, requirements restored), or None if the last round is not the cause."""
    now, was = _texts(tests), _texts(old_tests)
    changed = {n for n, src in now.items() if was.get(n) != src}
    bad = {n for n in changed if n.rsplit("::", 1)[-1] in failing}
    if not bad:
        return None

    def reqs(name: str) -> set[int]:
        return {int(r[1:]) for r, names in coverage.items() if name in names}

    restored = changed_requirements(text, old_text) & set().union(*(reqs(n) for n in bad))
    names = bad | {n for n in changed if reqs(n) & restored}
    new_text = restore_requirements(text, old_text, restored)
    if new_text is None:
        return old_tests, old_text, changed, changed_requirements(text, old_text)
    return restore_tests(tests, old_tests, names), new_text, names, restored
