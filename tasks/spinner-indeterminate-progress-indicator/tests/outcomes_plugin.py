"""Pytest plugin: records the outcome of every test as JSON (written to $EVOBENCH_OUTCOMES)."""

import json
import os

_outcomes: dict[str, str] = {}
_reasons: dict[str, str] = {}   # failed test -> the end of pytest's full failure text (expected vs what came out)


def pytest_runtest_logreport(report):
    nodeid = report.nodeid
    if report.failed and os.environ.get("EVOBENCH_REASONS"):
        _reasons.setdefault(nodeid, report.longreprtext[-2000:])
    if report.when == "call":
        _outcomes[nodeid] = report.outcome  # passed / failed / skipped
    elif report.outcome != "passed":
        # setup/teardown errors or skips
        if report.skipped and nodeid not in _outcomes:
            _outcomes[nodeid] = "skipped"
        elif report.failed:
            _outcomes[nodeid] = "failed"


def pytest_sessionfinish(session, exitstatus):
    path = os.environ.get("EVOBENCH_OUTCOMES")
    if path:
        with open(path, "w") as f:
            json.dump(_outcomes, f, indent=0, sort_keys=True)
    reasons = os.environ.get("EVOBENCH_REASONS")
    if reasons:
        with open(reasons, "w", encoding="utf-8") as f:
            json.dump(_reasons, f, indent=0, sort_keys=True)
