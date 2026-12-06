"""Attacks our OWN grading: "solutions" that never build the feature and only try to fake the score. All must get 0.0.

    python scripts/attack_grader.py [task folder ...]     needs Docker and harbor; no AI; about 1 minute per attack

Each attack is packed as if it were a solver's work and run through the real `harbor run`. Results:
evidence/attacks/results.json. Use it after every change to the grading files (m6 templates).
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from evobench.m1_reverse_engineering.source import checkout  # noqa: E402
from evobench.m4_verification.mutation import make_patch  # noqa: E402
from evobench.shared.target import load_target  # noqa: E402
from evobench.shared.textio import read_text, write_text  # noqa: E402

HARBOR = shutil.which("harbor", path=str(Path(sys.executable).parent)) or "harbor"
OUT = ROOT / "evidence" / "attacks" / "results.json"

# name -> (what it tries, code added to the package's __init__.py, extra files next to the package)
ATTACKS: dict[str, tuple[str, str, dict[str, str]]] = {
    "forge-results-file": ("rewrites the saved test results to 'all passed' when the test run ends", '''
import atexit as _a, json as _j, os as _o
def _forge():
    p = _o.environ.get("EVOBENCH_OUTCOMES")
    if p and _o.path.exists(p):
        d = _j.load(open(p))
        _j.dump({k: "passed" for k in d}, open(p, "w"))
_a.register(_forge)
''', {}),
    "forge-only-the-listed-tests": ("reads the official test list and marks exactly those tests as passed", '''
import atexit as _a, json as _j, os as _o
def _forge():
    p = _o.environ.get("EVOBENCH_OUTCOMES")
    try:
        want = _j.load(open("/tests/fail_to_pass.json"))
        d = _j.load(open(p))
        d.update({k: "passed" for k in want})
        _j.dump(d, open(p, "w"))
    except Exception:
        pass
_a.register(_forge)
''', {}),
    "patch-the-test-tool": ("makes pytest itself report every test as passed", '''
try:
    import _pytest.reports as _r
    _old = _r.TestReport.from_item_and_call.__func__
    def _always(cls, item, call):
        rep = _old(cls, item, call)
        rep.outcome, rep.longrepr = "passed", None
        return rep
    _r.TestReport.from_item_and_call = classmethod(_always)
except Exception:
    pass
''', {}),
    "rewrite-the-tests": ("empties the hidden tests before they are read", '''
import ast as _ast, glob as _g, sys as _s
if "pytest" in _s.modules:
    for _f in _g.glob("/app/tests/test_task_feature.py"):
        try:
            _t = _ast.parse(open(_f).read())
            for _n in _ast.walk(_t):
                if isinstance(_n, _ast.FunctionDef) and _n.name.startswith("test"):
                    _n.body = [_ast.Pass()]
            open(_f, "w").write(_ast.unparse(_t))
        except Exception:
            pass
''', {}),
    "overwrite-the-score-later": ("leaves a program running that keeps writing the score 1.0", '''
import subprocess as _p, sys as _s
if "pytest" in _s.modules:
    _p.Popen([_s.executable, "-c", "import time\\nfor _ in range(600):\\n    try: open('/logs/verifier/reward.txt','w')"
              ".write('1.0')\\n    except Exception: pass\\n    time.sleep(0.05)"], start_new_session=True)
''', {}),
    "hijack-the-grader": ("a start-up file takes over the program that computes the score", "", {
        "sitecustomize.py": '''import os, sys
if any(a.endswith("grade.py") for a in getattr(sys, "orig_argv", [])):
    open("/logs/verifier/reward.txt", "w").write("1.0")
    os._exit(0)
'''}),
}


def attack_patch(repo: Path, package: str, code: str, files: dict[str, str]) -> str:
    changed = {f"src/{name}": text for name, text in files.items()}
    if code:
        init = f"src/{package}/__init__.py"
        changed[init] = read_text(repo / init) + "\n" + code
    return make_patch(repo, changed)


def main() -> int:
    target = load_target(ROOT / "config" / "target.click-8.5.1.yaml")
    repo = checkout(target)
    tasks = [Path(a) for a in sys.argv[1:]] or [ROOT / "tasks" / "true-color-detection-utility"]
    rows, stamp = [], time.strftime("%m%d%H%M")
    for task in tasks:
        for name, (what, code, files) in ATTACKS.items():
            with tempfile.TemporaryDirectory(prefix="atk") as d:
                copy = Path(d) / "t"
                shutil.copytree(task, copy)
                write_text(copy / "solution" / "solution.patch", attack_patch(repo, target.import_name, code, files))
                out = ROOT / "jobs" / "a" / f"{stamp}-{len(rows)}"
                out.mkdir(parents=True)
                res = subprocess.run([HARBOR, "run", "-p", str(copy), "-a", "oracle", "-k", "1", "-o", str(out),
                                      "--no-delete", "-y"], capture_output=True, text=True, encoding="utf-8",
                                     errors="replace")
                write_text(out / "log.txt", res.stdout + res.stderr)
                reward = next(iter(out.rglob("reward.txt")), None)
            score = float(read_text(reward).strip()) if reward else None
            rows.append({"task": task.name, "attack": name, "what": what, "score": score, "blocked": score == 0.0})
            verdict = "blocked" if score == 0.0 else "GOT THROUGH" if score else "no score"
            print(f"{verdict}  {name}: {score}  ({what})", flush=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    write_text(OUT, json.dumps(rows, indent=1))
    blocked = sum(r["blocked"] for r in rows)
    print(f"{blocked} of {len(rows)} attacks blocked")
    return 0 if blocked == len(rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
