"""Settles unclear points of a task text BEFORE anyone builds an answer (4 Dec).

Until then the Tester reported unclear points only after both answers existed: 8 of 11 click tasks needed their
text repaired, and twice the repair added a rule that the finished answers did not follow. The same Tester model now
reads the text first. Plain code puts its changes into the text and checks them. It costs one short call per task, and
a text that is already clear stays as it is. A failure here never stops a build.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from pydantic import BaseModel, Field

from evobench.m3_forward_engineering import roles, workspace
from evobench.shared import story
from evobench.shared.agent_runner import AgentRejectedError, ask_checked, load_prompt
from evobench.shared.config import CACHE_DIR, Settings
from evobench.shared.llm import client_for
from evobench.shared.target import Target
from evobench.shared.textio import write_text

ON = os.environ.get("EVOBENCH_CLARIFY", "1") != "0"
MAX_POINTS = 8
MAX_GROWTH = 1.5                # the requirements may get this much longer at most


class Point(BaseModel):
    requirement: int
    question: str
    new_text: str


class ClarifyAnswer(BaseModel):
    points: list[Point] = Field(default_factory=list)


def apply(instruction: str, points: list[Point]) -> str:
    from evobench.m5_self_healing.undo import _blocks

    lines, blocks = instruction.splitlines(), _blocks(instruction)
    for p in sorted(points, key=lambda p: -p.requirement):
        start, end = blocks[p.requirement]
        lines[start:end] = [f"{p.requirement}. {' '.join(p.new_text.split())}"]
    return "\n".join(lines) + "\n"


def check(instruction: str, answer: ClarifyAnswer) -> list[str]:
    from evobench.m5_self_healing.repair import check_wording

    if not answer.points:
        return []
    old = roles.requirements_of(instruction)
    numbers = [p.requirement for p in answer.points]
    problems = [f"requirement {n} does not exist (1 to {len(old)})" for n in numbers if not 1 <= n <= len(old)]
    if len(set(numbers)) != len(numbers):
        problems.append("give each requirement once, with all its changes in one new text")
    if len(numbers) > MAX_POINTS:
        problems.append(f"at most {MAX_POINTS} requirements, got {len(numbers)}: keep the points that matter most")
    if problems:
        return problems
    new = apply(instruction, answer.points)
    before, after = (sum(len(r.split()) for r in roles.requirements_of(t)) for t in (instruction, new))
    if after > before * MAX_GROWTH:
        problems.append(f"the requirements grew from {before} to {after} words; write shorter (limit "
                        f"{int(before * MAX_GROWTH)})")
    return problems + check_wording(instruction, new, [], [])


def run(target: Target, settings: Settings, slug: str, *, modules: list[str] | None = None,
        cache_dir: Path = CACHE_DIR) -> list[Point]:
    """Clarifies the task once, only while no answer and no tests exist. Returns the settled points."""
    from evobench.m3_forward_engineering import station

    if not ON:
        return []
    folder = workspace.build_root(target, cache_dir) / slug
    built = any((folder / r / "result.json").exists() for r in workspace.ROLES)
    if built or (folder / "clarity.json").exists():
        return []
    instruction = station.instruction_for(target, slug, cache_dir)
    _, plan = station._graph_plan(target, instruction, modules or [])
    prompt = load_prompt("clarify").format(
        project=target.name, repository=target.repository, commit=target.base_commit, most=MAX_POINTS,
        facts=station.atlas_facts(target, plan) or "(not available)", instruction=instruction.strip())
    try:
        got = ask_checked(client_for(settings, "tester"), agent="tester", prompt=prompt, schema=ClarifyAnswer,
                          system="You find and settle unclear points in task texts.",
                          check=lambda a: check(instruction, a))
        points, record = got.value.points, got.record
    except AgentRejectedError as err:
        points, record = [], err.record         # the text stays as it was
    folder.mkdir(parents=True, exist_ok=True)
    write_text(folder / "clarity.json", json.dumps({"points": [p.model_dump() for p in points],
                                                    "record": record.model_dump()}, indent=1))
    if points:
        spec = station.specs_dir(target, cache_dir) / slug
        write_text(spec / "instruction.before-build.md", instruction)
        write_text(spec / "instruction.md", apply(instruction, points))
    story.tell("decide", f"tester: {len(points)} unclear point(s) settled in the task text before anyone builds it",
               task=slug, agent="tester", more="\n".join(f"R{p.requirement}: {p.question}" for p in points))
    return points
