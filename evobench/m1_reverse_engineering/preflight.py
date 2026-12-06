"""Setup check (station 1): the project builds at the exact commit and its own tests pass.

Saves the list of passing tests; every task later must keep all of them passing.
"""

from __future__ import annotations

import json
from pathlib import Path

from evobench.shared.config import CACHE_DIR
from evobench.shared.sandbox import build_image, env_id, run_tests
from evobench.shared.target import Target
from evobench.shared.textio import read_text, write_text


def baseline(target: Target, cache_dir: str | Path = CACHE_DIR, *, refresh: bool = False) -> list[str]:
    """Returns the ids of the project's tests that pass at the base commit (run twice to drop flaky ones)."""
    path = Path(cache_dir) / f"baseline-{target.name}-{env_id(target)}.json"
    if path.exists() and not refresh:
        return json.loads(read_text(path))
    build_image(target)
    first = run_tests(target)
    second = run_tests(target)
    stable = sorted(first.passed() & second.passed())
    if not stable:
        raise RuntimeError("No passing tests at the base commit. Last log:\n" + second.log[-3000:])
    path.parent.mkdir(parents=True, exist_ok=True)
    write_text(path, json.dumps(stable, indent=0))
    return stable
