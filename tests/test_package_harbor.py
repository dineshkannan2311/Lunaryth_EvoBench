"""Packed tasks follow Harbor's safety rules: separate grader, no internet while grading, non-root solver,
pinned image, and only the code folder carried over to the grader."""

import tomllib
from pathlib import Path

from evobench.m6_package_and_judge.package import TaskSpec, artifact_path, write_task
from evobench.shared.target import load_target
from evobench.shared.textio import read_text

EXAMPLE = Path(__file__).resolve().parent.parent / "examples" / "percent-type"


def test_target_rejects_a_short_commit_id():
    import pytest
    from pydantic import ValidationError

    from evobench.shared.target import Target

    fields = dict(name="x", repository="a/x", repository_url="https://example.org/x", base_tag="1",
                  license="MIT", install="true")
    assert Target(base_commit="a" * 40, **fields).base_commit == "a" * 40
    with pytest.raises(ValidationError, match="40-character"):
        Target(base_commit="cf19179", **fields)


def test_artifact_path_is_the_one_code_folder():
    src_only = "--- a/src/click/types.py\n+++ b/src/click/types.py\n@@\n+x\n--- /dev/null\n+++ b/src/click/new.py\n"
    assert artifact_path(src_only) == "/app/src"
    assert artifact_path("--- a/calc.py\n+++ b/calc.py\n@@\n+x\n") == "/app"          # code at the top
    assert artifact_path("+++ b/src/a.py\n+++ b/docs/b.md\n") == "/app"                 # two top folders
    assert artifact_path("") == "/app"


def test_packed_task_meets_harbor_safety_rules(tmp_path):
    target = load_target()
    spec = TaskSpec(task_id="percent-type", title="Add a percentage parameter type",
                    instruction=read_text(EXAMPLE / "instruction.md"),
                    solution_patch=read_text(EXAMPLE / "solution.patch"),
                    feature_test=read_text(EXAMPLE / "test_task_feature.py"),
                    fail_to_pass=["tests/test_task_feature.py::test_name_and_repr"],
                    pass_to_pass=["tests/test_basic.py::test_basic_functionality"])
    task = write_task(spec, target, tmp_path)
    toml = tomllib.loads(read_text(task / "task.toml"))
    assert toml["artifacts"] == ["/app/src"]
    assert toml["verifier"]["environment_mode"] == "separate"
    assert toml["verifier"]["network_mode"] == "no-network"
    assert toml["agent"]["user"] == "agent"
    assert toml["metadata"]["base_commit"] == target.base_commit
    docker = read_text(task / "environment" / "Dockerfile")
    assert "@sha256:" in docker.splitlines()[3]                       # FROM line: one exact image
    assert "useradd" in docker and "safe.directory /app" in docker
    assert f'test "$(git -C /app rev-parse HEAD)" = "{target.base_commit}"' in docker
