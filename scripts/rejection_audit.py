"""Audit of checker rejections: which plain-code rules rejected AI answers, how often, with examples.

Reads the run logs (the CLI prints the problems of the last rejected attempt) and groups the problems by rule
(quoted text, names and numbers replaced by placeholders). A person then marks each rule: real mistake by the AI,
or a checker that is too strict. No AI calls.

Usage: python scripts/rejection_audit.py      -> reports/rejection-audit.md + .json
"""

from __future__ import annotations

import ast
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from evobench.shared.textio import read_text, write_text  # noqa: E402

LOGS = [*(ROOT / ".cache").glob("*.log"), *(ROOT / ".cache" / "logs").rglob("*.log"), *(ROOT / "runs").rglob("*.log")]


def rule_of(problem: str) -> str:
    s = re.sub(r"'[^']*'|\"[^\"]*\"|`[^`]*`", "<x>", problem)
    s = re.sub(r"\b\w+\.py\b", "<file>", s)
    s = re.sub(r"\btest_\w+", "<test>", s)
    s = re.sub(r"\d+", "<n>", s)
    return s[:140]


def problems_in(log: Path) -> list[tuple[str, str, str]]:
    """(task, agent/role, problem) found in one log."""
    out, task, role = [], log.stem, ""
    for line in read_text(log).splitlines():
        m = re.match(r"^(\S[\w-]+):\s*$", line)
        if m:
            task = m.group(1)
        m = re.match(r"^\s*REJECTED (\w+):", line)
        if m:
            role = m.group(1)
            continue
        m = re.match(r"^\s{6}- (.+)$", line)
        if m and role:
            out.append((task, role, m.group(1)))
            continue
        m = re.search(r"(\w+): no acceptable answer after \d+ attempts; last problems: (\[.*\])", line)
        if m:
            try:
                for p in ast.literal_eval(m.group(2)):
                    out.append((task, m.group(1), p))
            except (ValueError, SyntaxError):
                out.append((task, m.group(1), m.group(2)[:300]))
        if line.startswith("====="):
            role = ""
    return out


def main() -> int:
    seen: set[tuple[str, str, str]] = set()
    groups: dict[str, list[dict]] = defaultdict(list)
    for log in sorted(LOGS):
        for task, role, p in problems_in(log):
            if (task, role, p) in seen:
                continue
            seen.add((task, role, p))
            groups[rule_of(p)].append({"task": task, "agent": role, "problem": p, "log": str(log.relative_to(ROOT))})
    ranked = sorted(groups.items(), key=lambda kv: -len(kv[1]))
    data = [{"rule": r, "count": len(items), "tasks": sorted({i["task"] for i in items}), "examples": items[:3]}
            for r, items in ranked]
    write_text(ROOT / "reports" / "rejection-audit.json", json.dumps(data, indent=1))
    lines = ["# Checker rejections (from run logs)", "",
             f"{len(seen)} distinct problems in {len(ranked)} rule groups.", ""]
    for d in data:
        lines += [f"## {d['count']}x  {d['rule']}", f"tasks: {', '.join(d['tasks'])}", ""]
        lines += [f"- [{e['agent']}] {e['problem'][:400]}" for e in d["examples"]] + [""]
    write_text(ROOT / "reports" / "rejection-audit.md", "\n".join(lines))
    for d in data:
        print(f"{d['count']:3}  {d['rule'][:120]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
