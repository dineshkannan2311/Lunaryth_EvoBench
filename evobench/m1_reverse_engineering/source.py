"""Gets a read-only copy of the project's source code at one exact commit (for scanning).

The copy lives in .cache/src/<name>-<commit[:12]>/ and is downloaded once. Only that one
commit is fetched (no history), so it is small and fast. Line endings are kept exactly as
in the repository (Git on Windows would otherwise turn them into CRLF).
"""

from __future__ import annotations

import os
import shutil
import sqlite3
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path

from evobench.shared.config import CACHE_DIR
from evobench.shared.target import Target


class SourceError(RuntimeError):
    pass


def _git(args: list[str], cwd: Path | None = None, timeout: int = 600) -> str:
    cmd = ["git", "-c", "core.autocrlf=false", "-c", "advice.detachedHead=false", *args]
    res = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8",
                         errors="replace", timeout=timeout)
    if res.returncode != 0:
        raise SourceError(f"git {' '.join(args)} failed:\n{res.stderr.strip()[-2000:]}")
    return res.stdout.strip()


def resolve_ref(repository_url: str, ref: str) -> str:
    """The full commit id a branch or tag points to right now (e.g. upstream 'main')."""
    out = _git(["ls-remote", repository_url, ref, f"{ref}^{{}}"], timeout=120)
    lines = [ln.split() for ln in out.splitlines() if ln.strip()]
    if not lines:
        raise SourceError(f"{ref!r} not found in {repository_url}")
    peeled = [sha for sha, name in lines if name.endswith("^{}")]  # annotated tag -> its commit
    return (peeled or [lines[0][0]])[0]


_SNAPSHOT_ENV = {"GIT_AUTHOR_NAME": "evobench", "GIT_AUTHOR_EMAIL": "evobench@localhost",
                 "GIT_COMMITTER_NAME": "evobench", "GIT_COMMITTER_EMAIL": "evobench@localhost",
                 "GIT_AUTHOR_DATE": "2026-01-01T00:00:00+00:00", "GIT_COMMITTER_DATE": "2026-01-01T00:00:00+00:00"}


def git_snapshot(target: Target, *, cache_dir: str | Path = CACHE_DIR) -> tuple[Path, str]:
    """For a local target (no .git, no network): a git repository with ONE commit holding the local folder,
    made once in .cache/src/<name>-<commit12>-local/. Later stations need git to record each change as a
    patch. Fixed author and date, so the same files always give the same snapshot commit id.
    Returns (folder, snapshot commit id)."""
    if not target.local_path:
        raise SourceError("git_snapshot is only for targets with local_path")
    dest = Path(cache_dir) / "src" / f"{target.name}-{target.base_commit[:12]}-local"
    ready = _ready_snapshot(dest)
    if ready:
        return dest, ready
    # Lesson (3 Dec, todo): on a new project 3 tasks made this copy at the same moment, saw each other's half-finished
    # copy, and all 3 stopped. Now one makes it and the others wait for it.
    dest.parent.mkdir(parents=True, exist_ok=True)
    with _one_at_a_time(dest.parent / "copy-lock.sqlite"):
        ready = _ready_snapshot(dest)
        if not ready:
            if dest.exists():               # changed, or the leftover of a crash
                _remove_tree(dest)
            _make_snapshot(target, dest)
            ready = _git(["rev-parse", "HEAD"], cwd=dest)
    return dest, ready


def _ready_snapshot(dest: Path) -> str:
    """The commit id of a finished, unchanged copy; "" when there is none. The copy's commit is the last step of making
    it, so a half-finished copy has no HEAD and is never taken."""
    if not (dest / ".git").exists():
        return ""
    try:
        head = _git(["rev-parse", "--verify", "HEAD"], cwd=dest)
        return "" if _git(["--no-optional-locks", "status", "--porcelain"], cwd=dest) else head
    except SourceError:
        return ""


@contextmanager
def _one_at_a_time(lock: Path):
    """Other threads and other programs wait here. A database lock: Windows and Linux free it even after a crash."""
    db = sqlite3.connect(str(lock), timeout=600, isolation_level=None)
    try:
        db.execute("BEGIN EXCLUSIVE")
        yield
    finally:
        db.close()


def _make_snapshot(target: Target, dest: Path) -> None:
    shutil.copytree(Path(target.local_path), dest, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns(".git", "__pycache__", ".venv"))
    env = {**os.environ, **_SNAPSHOT_ENV}
    for args in (["init", "--quiet"], ["config", "core.autocrlf", "false"], ["add", "--all"],
                 ["commit", "--quiet", "--no-gpg-sign", "-m", f"{target.name} {target.base_tag} "
                  f"({target.base_commit}) local snapshot"]):
        res = subprocess.run(["git", "-c", "core.autocrlf=false", *args], cwd=dest, env=env, capture_output=True,
                             text=True, encoding="utf-8", errors="replace", timeout=600)
        if res.returncode != 0:
            raise SourceError(f"git {' '.join(args)} failed:\n{res.stderr.strip()[-2000:]}")


def base_ref(target: Target, *, cache_dir: str | Path = CACHE_DIR) -> str:
    """The git commit later stations check out: the pinned commit, or the local snapshot's commit."""
    return git_snapshot(target, cache_dir=cache_dir)[1] if target.local_path else target.base_commit


def checkout(target: Target, commit: str | None = None, *, cache_dir: str | Path = CACHE_DIR) -> Path:
    """Returns a folder holding the project at `commit` (default: the pinned base commit)."""
    commit = commit or target.base_commit
    if target.local_path and commit == target.base_commit:
        local = Path(target.local_path)
        if not local.is_dir() or not any(local.rglob("*.py")):
            raise SourceError(f"no Python code in local_path {local}; is it the project root?")
        return local  # read-only use: the scanner only reads files, it never writes here
    if len(commit) != 40:
        raise SourceError("checkout needs a full 40-character commit id; use resolve_ref() for names")
    dest = Path(cache_dir) / "src" / f"{target.name}-{commit[:12]}"
    if (dest / ".git").exists():
        try:
            if _git(["rev-parse", "HEAD"], cwd=dest) == commit and not _git(["status", "--porcelain"], cwd=dest):
                return dest
        except SourceError:
            pass
        _remove_tree(dest)  # half-finished or changed copy: start again
    dest.mkdir(parents=True, exist_ok=True)
    _git(["init", "--quiet"], cwd=dest)
    _git(["config", "core.autocrlf", "false"], cwd=dest)
    _git(["remote", "add", "origin", target.repository_url], cwd=dest)
    _git(["fetch", "--quiet", "--depth", "1", "origin", commit], cwd=dest)
    _git(["checkout", "--quiet", "FETCH_HEAD"], cwd=dest)
    head = _git(["rev-parse", "HEAD"], cwd=dest)
    if head != commit:
        raise SourceError(f"checked out {head}, expected {commit}")
    return dest


def _remove_tree(path: Path) -> None:
    """Deletes a folder. Git marks some files read-only; on Windows they must be made writable first."""

    def force(func, p, _exc) -> None:
        Path(p).chmod(0o700)
        func(p)

    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=force)
    else:  # Python 3.11
        shutil.rmtree(path, onerror=force)
