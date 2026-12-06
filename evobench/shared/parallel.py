"""AI jobs that do not need each other run at the same time.

At most LIMIT new AI calls are open at once in one process (env EVOBENCH_PARALLEL, default 10; 1 = one after another).
The token budget is safe: every call reserves its tokens first (llm/cache.py). The order of the results never changes.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from threading import BoundedSemaphore
from typing import TypeVar

T = TypeVar("T")
Item = TypeVar("Item")
LIMIT = max(1, int(os.environ.get("EVOBENCH_PARALLEL", "10") or 10))
SLOTS = BoundedSemaphore(LIMIT)      # held during one new AI call


def together(jobs: list[Callable[[], T]]) -> list[Callable[[], T]]:
    """Runs the jobs at the same time and waits for all. Gives one function per job, in the same order: it returns the
    job's answer or raises the job's error, so the caller handles errors as if the job ran there."""
    if len(jobs) < 2 or LIMIT < 2:
        return jobs
    with ThreadPoolExecutor(max_workers=min(len(jobs), 16)) as pool:
        futures = [pool.submit(job) for job in jobs]
    return [f.result for f in futures]


def for_each(client, items: list[Item], ask: Callable[[object, Item], T]) -> list[Callable[[], T]]:
    """`ask(client, item)` for every item. Each job gets its own copy of the client (a saved-answers file can only be
    used by the thread that opened it). A client that cannot be copied is used for one item after another."""
    jobs = [lambda item=item: ask(client.copy() if hasattr(client, "copy") else client, item) for item in items]
    return together(jobs) if hasattr(client, "copy") else jobs
