"""pytest plugin: writes down which function of the project really calls which, while the project's own tests run.

Copied next to the project copy and loaded with `-p calls_plugin`; it uses nothing from EvoBench.
EVOBENCH_ROOT = the project copy, EVOBENCH_CALLS = the file to write: [[file, line, file, line], ...].
A line is always inside the function's body, so plain code can find the function again.
Library code between two project functions is stepped over (sorted(key=f), with f(): ...).
"""

import json
import os
import sys
import threading

ROOT = os.path.normcase(os.path.realpath(os.environ["EVOBENCH_ROOT"])) + os.sep
STEPS = 6                 # library frames stepped over at most
IS_FUNCTION = 1           # co_flags of a function; the code of a file or a class body does not have it
_places = {}              # id(code) -> (code, place or None, inside the project?)
_calls = {}


def _place(code):
    known = _places.get(id(code))
    if known is None:
        path = code.co_filename
        path = os.path.realpath(path) if os.path.isabs(path) else path
        inside = os.path.normcase(path).startswith(ROOT)
        place = None
        if inside and code.co_flags & IS_FUNCTION:
            lines = [ln for _, _, ln in code.co_lines() if ln]
            place = (path[len(ROOT):].replace(os.sep, "/"), max(lines, default=code.co_firstlineno))
        known = _places[id(code)] = (code, place, inside)        # keeps `code`, so its id stays its own
    return known


def _hook(frame, event, arg):
    if event != "call":
        return
    code, place, _ = _place(frame.f_code)
    if place is None:
        return
    back, steps = frame.f_back, 0
    while back is not None and steps < STEPS:
        _, source, inside = _place(back.f_code)
        if inside:
            if source is not None:
                _calls[source, place] = True
            return
        back, steps = back.f_back, steps + 1


def pytest_sessionstart(session):
    threading.setprofile(_hook)
    sys.setprofile(_hook)


def pytest_sessionfinish(session, exitstatus):
    sys.setprofile(None)
    threading.setprofile(None)
    with open(os.environ["EVOBENCH_CALLS"], "w", encoding="utf-8", newline="\n") as f:
        json.dump(sorted([*a, *b] for a, b in list(_calls)), f)
