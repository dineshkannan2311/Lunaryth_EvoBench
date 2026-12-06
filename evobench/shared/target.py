"""The open-source project we build tasks for (read from config/target.yaml)."""

from __future__ import annotations

import os
import re
from pathlib import Path

import yaml
from pydantic import BaseModel, field_validator

from evobench.shared.config import PROJECT_ROOT
from evobench.shared.textio import read_text

DEFAULT_TARGET_FILE = Path(__file__).resolve().parent.parent.parent / "config" / "target.yaml"


class Target(BaseModel):
    name: str
    repository: str
    repository_url: str
    base_tag: str
    base_commit: str
    license: str
    language: str = "python"
    python_image: str = "python:3.12"
    test_dir: str = "tests"
    feature_test_file: str = "test_task_feature.py"
    install: str
    # Optional: a folder on this computer that already holds the project at base_commit (for example an
    # unzipped GitHub download). When set, scanning reads this folder and nothing is downloaded.
    local_path: str | None = None
    # What the project's own tests need besides pytest (found by m1 detect). A list (also an empty one) gives the
    # project its own private test environment; None = the shared one (.cache/venv-coverage, pytest only).
    test_requires: list[str] | None = None
    # True (set by m1 detect): M1 reads ALL Python code of the project, not only the package called `name`.
    all_code: bool = False
    # The import name of the main code when it differs from `name` (a folder of scripts: "library" runs cli.py).
    package: str = ""

    @property
    def import_name(self) -> str:
        return self.package or self.name

    @property
    def tests_beside_code(self) -> bool:
        """True when the tests sit next to the code (test_dir "."), as in a folder of scripts (calculator)."""
        return self.test_dir in ("", ".")

    @property
    def feature_path(self) -> str:
        """Where the hidden feature test goes, as pytest names it."""
        return self.feature_test_file if self.tests_beside_code else f"{self.test_dir}/{self.feature_test_file}"

    @property
    def test_pathspec(self) -> str:
        """What git restores and cleans before grading. Tests beside the code: only the test files, never "." (that
        would also undo the answer key)."""
        return "':(glob)**/test_*.py'" if self.tests_beside_code else self.test_dir

    @field_validator("base_commit")
    @classmethod
    def _full_sha(cls, v: str) -> str:
        if not re.fullmatch(r"[0-9a-f]{40}", v):
            raise ValueError("base_commit must be the full 40-character commit id")
        return v


def code_dir(repo: str | Path) -> str:
    """"src" when the project keeps its code in src/ (click); "" when the code is at the top (calculator)."""
    return "src" if (Path(repo) / "src").is_dir() else ""


_LOADED_FROM: dict[tuple[str, str], str] = {}     # (name, base_commit) -> the settings file it was read from


def target_file(target: Target) -> str:
    """The settings file this target was loaded from ("" if unknown), so helper scripts can load the same one."""
    return _LOADED_FROM.get((target.name, target.base_commit), "")


def load_target(path: str | Path | None = None) -> Target:
    path = Path(path or os.environ.get("EVOBENCH_TARGET_FILE") or DEFAULT_TARGET_FILE)
    target = Target(**yaml.safe_load(read_text(path)))
    if target.local_path:            # a relative folder is inside this project (sample-projects/...)
        target = target.model_copy(update={"local_path": (PROJECT_ROOT / target.local_path).as_posix()})
    online = target.repository_url.startswith("https://github.com/")
    if target.local_path and not Path(target.local_path).is_dir() and online:
        # The folder belongs to another computer: use the same commit from GitHub, with Docker.
        target = target.model_copy(update={"local_path": None})
    _LOADED_FROM[(target.name, target.base_commit)] = str(path.resolve())
    return target
