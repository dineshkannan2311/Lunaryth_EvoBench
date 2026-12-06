"""Reading and writing text files the same way on Windows, macOS and Linux.

On Windows, Python's plain `Path.write_text` turns every "\\n" into "\\r\\n" and uses the
old Windows character set (cp1252). Our scripts, patches and tests run inside a Linux
container, where "\\r\\n" breaks bash scripts and stops patches from applying, and AI-written
text often holds characters cp1252 cannot store. So every file EvoBench reads or writes
goes through these two helpers: always UTF-8, always "\\n" line endings.
"""

from __future__ import annotations

import os
from pathlib import Path


def long_path(path: str | Path) -> Path:
    """Windows refuses paths of 260 characters and more, unless they start with a special mark."""
    path = Path(path)
    if os.name == "nt" and len(full := os.path.abspath(path)) >= 250 and not full.startswith("\\\\"):
        return Path("\\\\?\\" + full)
    return path


def read_text(path: str | Path, *, lenient: bool = False) -> str:
    """Reads a UTF-8 file. lenient=True swaps undecodable bytes for '?' (use for logs only)."""
    return long_path(path).read_text(encoding="utf-8", errors="replace" if lenient else "strict")


def write_text(path: str | Path, text: str) -> None:
    """Writes a UTF-8 file with Linux line endings, on every operating system."""
    long_path(path).write_text(text, encoding="utf-8", newline="\n")
