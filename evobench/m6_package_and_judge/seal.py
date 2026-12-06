"""Tamper-evident seal for task folders: proof that nothing was edited by hand after validation.

seal(task)      writes MANIFEST.sha256: one line per file, "<sha256>  <path>", sorted by path
verify(task)    recomputes every fingerprint; reports changed, missing and unlisted files
combined(tasks) one fingerprint over all manifests: publish it in the README and write-up, and
                anyone can recompute it with `evobench verify` (no secret key needed)
"""

from __future__ import annotations

import hashlib
from pathlib import Path

MANIFEST = "MANIFEST.sha256"


def _files(task_dir: Path) -> list[Path]:
    return sorted((p for p in task_dir.rglob("*")
                   if p.is_file() and p.name != MANIFEST and "__pycache__" not in p.parts),
                  key=lambda p: p.relative_to(task_dir).as_posix())


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def seal(task_dir: str | Path) -> str:
    """Writes the manifest and returns its own fingerprint."""
    task_dir = Path(task_dir)
    lines = [f"{_digest(p)}  {p.relative_to(task_dir).as_posix()}" for p in _files(task_dir)]
    data = ("\n".join(lines) + "\n").encode("utf-8")
    (task_dir / MANIFEST).write_bytes(data)  # bytes: the same file on every operating system
    return hashlib.sha256(data).hexdigest()


def verify(task_dir: str | Path) -> list[str]:
    """Problems found (empty list = intact)."""
    task_dir = Path(task_dir)
    manifest = task_dir / MANIFEST
    if not manifest.is_file():
        return [f"{task_dir.name}: no {MANIFEST} (not sealed)"]
    listed: dict[str, str] = {}
    for line in manifest.read_bytes().decode("utf-8").splitlines():
        digest, _, rel = line.partition("  ")
        listed[rel] = digest
    problems = []
    for rel, digest in listed.items():
        path = task_dir / rel
        if not path.is_file():
            problems.append(f"{task_dir.name}: missing {rel}")
        elif _digest(path) != digest:
            problems.append(f"{task_dir.name}: changed {rel}")
    on_disk = {p.relative_to(task_dir).as_posix() for p in _files(task_dir)}
    problems += [f"{task_dir.name}: not in the seal {rel}" for rel in sorted(on_disk - set(listed))]
    return problems


def combined(task_dirs: list[Path]) -> str:
    """One fingerprint for a whole set of sealed tasks (order-independent)."""
    h = hashlib.sha256()
    for task in sorted(task_dirs, key=lambda p: p.name):
        h.update(f"{task.name}\n".encode())
        h.update(hashlib.sha256((task / MANIFEST).read_bytes()).hexdigest().encode())
    return h.hexdigest()
