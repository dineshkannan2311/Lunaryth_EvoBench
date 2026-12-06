"""Stage 3 workspaces: one private copy of the project per task and per role.

    .cache/build/<project>-<sha12>/<slug>/<role>/
        repo/        the project at the pinned commit (the role's own copy; others never see it)
        out/         where the role writes its answer (tests, probes, notes)
        BRIEF.md     everything the role is allowed to know (the same text an API model receives)
        role.json    which role, which task, and fingerprints of every input it was given
        result.json  the collected, checked answer (written by the station, not by the role)

Blindness is enforced by what is copied in: the Developer folders never receive tests, the Tester
folder never receives an answer key. Fingerprints (sha256) prove what each role was given.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

from pydantic import BaseModel, Field

from evobench.shared.config import CACHE_DIR
from evobench.m1_reverse_engineering.source import base_ref, checkout, git_snapshot
from evobench.shared.target import Target, target_file
from evobench.shared.textio import read_text, write_text

ROLES = ("developer", "alt_developer", "tester")             # the builders (stage 3)
LATER_ROLES = ("mutator", "repair_wording", "repair_tests")   # judge + repair stations
ALL_ROLES = ROLES + LATER_ROLES


class RoleInfo(BaseModel):
    role: str
    slug: str
    project: str
    base_commit: str
    inputs: dict[str, str] = Field(default_factory=dict)   # name -> sha256 of what the role was given
    withheld: list[str] = Field(default_factory=list)      # what the role must NOT see (by design)
    round: int = 1                                          # 2 = rebuilt once (e.g. too similar to the other key)
    target_file: str = ""                                   # the project's settings file (helper scripts load it)


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def build_root(target: Target, cache_dir: Path = CACHE_DIR) -> Path:
    return cache_dir / "build" / f"{target.name}-{target.base_commit[:12]}"


def role_dir(target: Target, slug: str, role: str, cache_dir: Path = CACHE_DIR) -> Path:
    if role not in ALL_ROLES:
        raise ValueError(f"unknown role {role!r}; known: {', '.join(ALL_ROLES)}")
    return build_root(target, cache_dir) / slug / role


def _git(repo: Path, *args: str) -> str:
    res = subprocess.run(["git", "-c", "core.autocrlf=false", "-C", str(repo), *args], capture_output=True,
                         text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {res.stderr.strip()[:500]}")
    return res.stdout


def _remove_tree(path: Path) -> None:
    def _writable(func, p, *_):
        Path(p).chmod(0o700)
        for wait in (0.2, 0.5, 1, 2, 4, 0):     # Windows: an editor or a virus scanner can hold a folder for a moment
            try:
                return func(p)
            except PermissionError:
                if not wait:
                    raise
                time.sleep(wait)

    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=_writable)
    else:  # pragma: no cover - Python 3.11
        shutil.rmtree(path, onerror=_writable)


def prepare(target: Target, slug: str, role: str, brief: str, inputs: dict[str, str], withheld: list[str], *,
            source: Path | None = None, cache_dir: Path = CACHE_DIR, fresh: bool = False,
            patch: str | None = None) -> Path:
    """Creates (or keeps) the role's folder with its own clean copy of the project and its brief.

    fresh=True throws the earlier work away and starts the next round (round number + 1).
    """
    folder = role_dir(target, slug, role, cache_dir)
    rnd = 1
    if (folder / "role.json").exists():
        rnd = load_info(folder).round
    if fresh and folder.exists():
        # Keep the earlier round's work (answer, records, brief); only the plain project copy repo/ is
        # not kept, because it can be made again from the snapshot at any time.
        keep = folder.parent / f"archive-{role}-r{rnd}"
        if not keep.exists():
            shutil.copytree(folder, keep, ignore=shutil.ignore_patterns("repo"))
        _remove_tree(folder)
        rnd += 1
    repo = folder / "repo"
    if not repo.exists():
        # A local target (no .git) uses its git snapshot (source.git_snapshot), so changes can be diffed.
        src = source or (git_snapshot(target, cache_dir=cache_dir)[0] if target.local_path else checkout(target))
        shutil.copytree(src, repo, symlinks=True)
        _git(repo, "checkout", "--quiet", "--force", base_ref(target, cache_dir=cache_dir))
        _git(repo, "clean", "-fdxq")
        if patch:  # e.g. the mutator works on top of the chosen answer key
            write_text(folder / "key.patch", patch if patch.endswith("\n") else patch + "\n")
            _git(repo, "apply", "--whitespace=nowarn", str(folder / "key.patch"))
            (folder / "key.patch").unlink()
    (folder / "out").mkdir(parents=True, exist_ok=True)
    write_text(folder / "BRIEF.md", brief)
    info = RoleInfo(role=role, slug=slug, project=target.name, base_commit=target.base_commit,
                    inputs={"BRIEF.md": sha256(brief), **{k: sha256(v) for k, v in inputs.items()}},
                    withheld=withheld, round=rnd, target_file=target_file(target))
    write_text(folder / "role.json", info.model_dump_json(indent=1))
    return folder


def load_info(folder: Path) -> RoleInfo:
    return RoleInfo.model_validate_json(read_text(folder / "role.json"))


def diff(repo: Path) -> str:
    """The role's change as a patch against the pinned commit (new files included)."""
    _git(repo, "add", "--intent-to-add", "--all")
    try:
        return _git(repo, "diff", "--no-color", "--no-ext-diff", "--binary", "HEAD")
    finally:
        _git(repo, "reset", "--quiet")


def changed_files(patch: str) -> list[str]:
    files = []
    for line in patch.splitlines():
        if line.startswith("diff --git a/"):
            files.append(line.split(" b/", 1)[1].strip())
    return files


MAX_TRIES = 3          # the same number of attempts an API model gets (agent_runner.MAX_ATTEMPTS)


def send_back(folder: Path, marker: str, problems: list[str]) -> bool:
    """Workspace (Claude Code) mode: an answer that fails the plain-code checks goes back to the SAME helper with
    the problems listed, exactly as the API mode re-asks (up to MAX_TRIES answers in all). The refused "done"
    file (`out/<marker>`) is kept in refused/ as evidence, and the problems are added to BRIEF.md, so the job is
    open again. Returns False when the tries are used up (the caller then reports the failure as before).
    Lesson (5 Dec): one wrongly written backslash in a helper's file ended a whole task."""
    done = folder / "out" / marker
    refused = folder / "refused"
    tries = len(list(refused.glob(f"{Path(marker).name}.try*"))) + 1 if refused.exists() else 1
    if tries >= MAX_TRIES or not done.exists():
        return False
    refused.mkdir(exist_ok=True)
    done.replace(refused / f"{Path(marker).name}.try{tries}")
    note = (f"\n\n# Your answer was refused (try {tries} of {MAX_TRIES}): fix these problems, then write "
            f"`out/{marker}` again\n\n" + "\n".join(f"- {p}" for p in problems[:20]) + "\n")
    brief = read_text(folder / "BRIEF.md") + note
    write_text(folder / "BRIEF.md", brief)
    info = load_info(folder)
    write_text(folder / "role.json", info.model_copy(update={"inputs": {**info.inputs, "BRIEF.md": sha256(brief)}})
               .model_dump_json(indent=1))
    return True


def save_result(folder: Path, result: BaseModel) -> None:
    write_text(folder / "result.json", result.model_dump_json(indent=1))


def load_json(path: Path) -> dict:
    return json.loads(read_text(path))
