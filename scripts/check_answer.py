"""Check a manual-mode answer with the factory's own checker, before re-running the stage.

    .venv\\Scripts\\python scripts\\check_answer.py .cache\\handoff\\<id>.prompt.md

Works out from the question which checker applies (Reader requirements batch, Stakeholder ideas,
or Stakeholder spec) and runs it on <id>.answer.json. Prints "OK: ..." or the list of problems
(exit code 1).
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from evobench.m2_opportunity import stakeholder as sh  # noqa: E402
from evobench.m1_reverse_engineering.analyst import ArchitectureTwin  # noqa: E402
from evobench.m1_reverse_engineering.reader import BatchAnswer, check_batch  # noqa: E402
from evobench.m1_reverse_engineering import project_map  # noqa: E402
from evobench.m2_opportunity.upstream import UpstreamDiff  # noqa: E402
from evobench.shared.target import load_target  # noqa: E402
from evobench.shared.textio import read_text  # noqa: E402

_ITEM = re.compile(r"^\[((?:doc|changelog|docstring|test):[^\]]+)\] ", re.MULTILINE)


class _Key:  # out_dir only needs project and commit
    def __init__(self, target):
        self.project, self.commit = target.name, target.base_commit


def main() -> int:
    question = Path(sys.argv[1])
    answer = question.with_name(question.name.replace(".prompt.md", ".answer.json"))
    if not answer.exists():
        print(f"no answer file yet: {answer}")
        return 1
    text = read_text(question)
    body = text.split("## Question", 1)[1].split("## Answer format", 1)[0]
    folder = project_map.out_dir(_Key(load_target()))
    pmap = project_map.load(folder / "project-map.json")
    raw = read_text(answer)
    try:
        if "Write the task specification for this idea." in body:
            idea_json = body.split("THE CHOSEN IDEA:", 1)[1].split("Write the task specification", 1)[0]
            idea = sh.Idea.model_validate_json(idea_json.strip())
            diff = UpstreamDiff.model_validate_json(read_text(folder / "upstream.json"))
            spec = sh.SpecAnswer.model_validate_json(raw)
            problems, what = sh.check_spec(pmap, diff, idea, spec), f"spec with {len(spec.requirements)} requirements"
        elif "feature ideas." in body:
            diff = UpstreamDiff.model_validate_json(read_text(folder / "upstream.json"))
            twin = ArchitectureTwin.model_validate_json(read_text(folder / "architecture.json"))
            ideas = sh.IdeasAnswer.model_validate_json(raw)
            problems = sh.check_ideas(pmap, diff, {c.id for c in twin.components}, ideas)
            what = f"{len(ideas.ideas)} ideas"
        else:
            parsed = BatchAnswer.model_validate_json(raw)
            shown = set(_ITEM.findall(body))
            problems, what = check_batch(pmap, shown, parsed), f"{len(parsed.requirements)} requirements"
    except Exception as err:  # report, do not crash
        print(f"NOT VALID JSON for the schema: {str(err)[:1500]}")
        return 1
    if problems:
        print(f"{len(problems)} problem(s):")
        for p in problems[:50]:
            print(f"  - {p}")
        return 1
    print(f"OK: {what}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
