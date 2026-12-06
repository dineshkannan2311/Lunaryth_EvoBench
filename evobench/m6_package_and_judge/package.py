"""Writes one finished task as a Harbor 0.25 folder.

<out>/<task_id>/
  instruction.md          the only thing a solver sees
  task.toml               repo, exact commit, license, difficulty
  environment/Dockerfile  the project at the exact commit, ready to test
  solution/               answer key (solution.patch + solve.sh)
  tests/                  feature tests, fail_to_pass.json, pass_to_pass.json, grader
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

from pydantic import BaseModel, Field

from evobench.m6_package_and_judge.seal import seal, verify
from evobench.shared.target import Target
from evobench.m6_package_and_judge import size as task_size
from evobench.shared.textio import read_text, write_text

TEMPLATES = Path(__file__).resolve().parent / "templates"
NOT_MEASURED = "not measured"             # until outside students have tried the task (set_difficulty)


class TaskSpec(BaseModel):
    task_id: str                       # short folder-safe name, e.g. "percent-type"
    title: str                         # one line
    instruction: str                   # markdown shown to the solver
    solution_patch: str                # git diff of the reference implementation (source only)
    feature_test: str                  # content of the feature test file
    fail_to_pass: list[str]            # feature test ids (fail before, pass after)
    pass_to_pass: list[str]            # existing test ids that must keep passing
    family: str = "general"
    difficulty: str = NOT_MEASURED
    keywords: list[str] = Field(default_factory=list)


def _toml_str(s: str) -> str:
    return json.dumps(s)  # JSON strings are valid TOML basic strings


def artifact_path(patch: str, app_dir: str = "/app") -> str:
    """The folder Harbor carries from the solver's container into the separate grading container.

    When every file the answer key changes sits in one top folder ("src" for click), only that folder crosses over,
    so the grader's tests, conftest.py and pyproject.toml stay the untouched copies. When the code sits at the top
    of the project (a folder of scripts, such as the calculator), the whole project crosses over; test.sh then puts
    the original test files back with git before grading."""
    files = re.findall(r"^\+\+\+ b/(\S+)", patch, flags=re.MULTILINE)
    tops = {f.split("/", 1)[0] for f in files}
    if files and all("/" in f for f in files) and len(tops) == 1:
        return f"{app_dir}/{tops.pop()}"
    return app_dir


def write_task(spec: TaskSpec, target: Target, out_root: str | Path) -> Path:
    root = Path(out_root) / spec.task_id
    if root.exists():
        shutil.rmtree(root)
    for sub in ("environment", "solution", "tests"):
        (root / sub).mkdir(parents=True)

    size = task_size.measure(spec.instruction, spec.solution_patch, len(spec.fail_to_pass))   # plain code, no AI
    fields = target.model_dump() | {
        "task_id": spec.task_id,
        "family": spec.family,
        "difficulty": size.label,
        "difficulty_source": _toml_str(size.source()),
        "title_toml": _toml_str(spec.title),
        "keywords_toml": json.dumps(["feature-development", target.name, *spec.keywords]),
        "artifact_path": artifact_path(spec.solution_patch),
        "test_pathspec": target.test_pathspec,       # tests beside the code: only test files, never "."
    }

    write_text(root / "instruction.md", spec.instruction.rstrip() + "\n")
    write_text(root / "task.toml", read_text(TEMPLATES / "task.toml.tmpl").format(**fields))
    if target.local_path:            # no online address: the project travels inside the task as a git bundle
        from evobench.shared.sandbox import dockerfile_text, snapshot_ref, write_bundle

        fields["base_commit"] = snapshot_ref(target)
        write_text(root / "task.toml", read_text(TEMPLATES / "task.toml.tmpl").format(**fields))
        write_text(root / "environment" / "Dockerfile", dockerfile_text(target))
        write_bundle(target, root / "environment")
    else:
        write_text(root / "environment" / "Dockerfile", read_text(TEMPLATES / "Dockerfile.tmpl").format(**fields))

    patch = spec.solution_patch if spec.solution_patch.endswith("\n") else spec.solution_patch + "\n"
    write_text(root / "solution" / "solution.patch", patch)
    shutil.copy(TEMPLATES / "solve.sh", root / "solution" / "solve.sh")

    tests = root / "tests"
    write_text(tests / target.feature_test_file, spec.feature_test)
    write_text(tests / "fail_to_pass.json", json.dumps(spec.fail_to_pass, indent=1))
    write_text(tests / "pass_to_pass.json", json.dumps(spec.pass_to_pass, indent=1))
    write_text(tests / "test.sh", read_text(TEMPLATES / "test.sh.tmpl").format(**fields))
    shutil.copy(TEMPLATES / "grade.py", tests / "grade.py")
    shutil.copy(TEMPLATES / "outcomes_plugin.py", tests / "outcomes_plugin.py")

    for script in (root / "solution" / "solve.sh", tests / "test.sh"):
        script.chmod(0o755)
    seal(root)  # last step: any later hand edit shows up in `evobench verify`
    return root


def set_size(task: Path) -> task_size.Size:
    """Writes the task's size (plain code) as its difficulty and seals it again. A task changed by hand is refused."""
    if problems := verify(task):
        raise ValueError(f"not sealed or changed by hand: {problems[0]}")
    size, toml = task_size.of_task(task), task / "task.toml"
    text = re.sub(r'^difficulty_source = .*\n', "", read_text(toml), flags=re.M)
    text = re.sub(r'^difficulty = .*$', f"difficulty = {_toml_str(size.label)}\n"
                  f"difficulty_source = {_toml_str(size.source())}", text, count=1, flags=re.M)
    write_text(toml, text)
    seal(task)
    return size
