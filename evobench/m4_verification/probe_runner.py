"""Runs the Tester's probes against one answer key, inside the container. Standard library only.

    python probe_runner.py <probes.py> <out.json> <root folder>

Each probe runs in its own fresh, empty folder under <root> (the same path for every answer key, so
outputs are comparable). Records the returned value (repr, memory addresses masked), or the exception
type and message, plus anything printed. A probe gets 10 seconds.
"""

import contextlib
import importlib.util
import io
import json
import os
import re
import shutil
import signal
import sys


class _Timeout(Exception):
    pass


def _alarm(signum, frame):
    raise _Timeout()


def _hide(text, root):
    """The run's own folder name is different in every run: it must not make two equal results look different."""
    names = {root, os.path.abspath(root), os.path.realpath(root)}
    names |= {n.replace("\\", "/") for n in names} | {n.replace("\\", "\\\\") for n in names}
    for name in sorted(names, key=len, reverse=True):
        text = text.replace(name, "<probe folder>")
    return text


def _show(value):
    return re.sub(r"0x[0-9a-fA-F]+", "0x?", repr(value))


def main(probes_path, out_path, root):
    shutil.rmtree(root, ignore_errors=True)
    os.makedirs(root)
    os.chdir(root)
    results = {}
    spec = importlib.util.spec_from_file_location("probes", probes_path)
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except BaseException as err:  # noqa: BLE001 - report everything
        results["__load__"] = {"kind": "error", "type": type(err).__qualname__, "message": str(err), "stdout": ""}
        names = []
    else:
        names = sorted(n for n in vars(mod) if n.startswith("probe_") and callable(getattr(mod, n)))
    # SIGALRM is Linux-only. On Windows (local mode, no Docker) probes run without the 10 s limit; the
    # caller's time limit for the whole run still applies. Before this, Windows crashed here: 0 probes ran.
    alarm = hasattr(signal, "SIGALRM")
    if alarm:
        signal.signal(signal.SIGALRM, _alarm)
    for name in names:
        folder = os.path.join(root, name)
        os.makedirs(folder)
        os.chdir(folder)
        buf = io.StringIO()
        if alarm:
            signal.alarm(10)
        try:
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                value = getattr(mod, name)()
            rec = {"kind": "value", "value": _show(value)}
        except _Timeout:
            rec = {"kind": "timeout"}
        except BaseException as err:  # noqa: BLE001 - SystemExit and friends are observations too
            kind = type(err)
            rec = {"kind": "error", "type": f"{kind.__module__}.{kind.__qualname__}", "message": str(err)}
        finally:
            if alarm:
                signal.alarm(0)
        rec["stdout"] = buf.getvalue()
        results[name] = {k: _hide(v, root) for k, v in rec.items()}
    os.chdir(os.path.dirname(os.path.abspath(root)))
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=1, sort_keys=True)


if __name__ == "__main__":
    main(*sys.argv[1:4])
