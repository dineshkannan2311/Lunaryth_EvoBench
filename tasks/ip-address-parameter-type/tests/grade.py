"""Computes the Harbor reward from test outcomes, using the official rule:

- any pass_to_pass (existing) test not passing  -> 0.0
- else all fail_to_pass (feature) tests passing  -> 1.0
- else                                          -> share of feature tests passing

Trap tests are added to the hidden tests before each run. They always fail. If one is reported as passed, or is
missing, the results were faked: 0.0.

Usage: python grade.py plant <feature test file> <traps.json>
       python grade.py <tests_dir> <outcomes.json> <out_dir> [<traps.json>]
"""

import json
import random
import re
import sys
from pathlib import Path

TRAPS = 3


def plant(test_file: Path, traps_file: Path) -> None:
    """Adds trap tests with ordinary-looking, random names and values."""
    text = test_file.read_text(encoding="utf-8")
    names = re.findall(r"^def (test_\w+)", text, re.MULTILINE) or ["test_feature"]
    rng, traps = random.SystemRandom(), []
    for _ in range(TRAPS):
        name = f"{rng.choice(names)}_{rng.choice(['case', 'again', 'more', 'other'])}{rng.randrange(10, 99)}"
        while name in names or name in traps:
            name += "x"
        value = "".join(rng.choice("abcdefgh") for _ in range(rng.randrange(4, 12)))
        wrong = len(value) + rng.randrange(1, 5)
        text += f"\n\ndef {name}():\n    value = {value!r}\n    assert len(value) == {wrong}\n"
        traps.append(name)
    test_file.write_text(text, encoding="utf-8")
    traps_file.write_text(json.dumps(traps), encoding="utf-8")


def faked(traps_file: Path, outcomes: dict) -> bool:
    short = {t.rsplit("::", 1)[-1]: o for t, o in outcomes.items()}
    return any(short.get(name) != "failed" for name in json.loads(traps_file.read_text(encoding="utf-8")))


def main() -> None:
    if sys.argv[1] == "plant":
        plant(Path(sys.argv[2]), Path(sys.argv[3]))
        return
    tests_dir, outcomes_path, out_dir = (Path(a) for a in sys.argv[1:4])
    out_dir.mkdir(parents=True, exist_ok=True)
    f2p = json.loads((tests_dir / "fail_to_pass.json").read_text())
    p2p = json.loads((tests_dir / "pass_to_pass.json").read_text())
    try:
        outcomes = json.loads(outcomes_path.read_text())
    except (OSError, ValueError):
        outcomes = {}

    tampered = len(sys.argv) > 4 and bool(outcomes) and faked(Path(sys.argv[4]), outcomes)
    p2p_failed = [t for t in p2p if outcomes.get(t) != "passed"]
    f2p_passed = [t for t in f2p if outcomes.get(t) == "passed"]

    if p2p_failed or tampered:
        reward = 0.0
    elif len(f2p_passed) == len(f2p):
        reward = 1.0
    else:
        reward = round(len(f2p_passed) / len(f2p), 4) if f2p else 0.0

    report = {
        "reward": reward,
        "results_faked": tampered,
        "feature_tests_total": len(f2p),
        "feature_tests_passed": len(f2p_passed),
        "feature_tests_failed": [t for t in f2p if t not in f2p_passed],
        "regression_tests_total": len(p2p),
        "regression_tests_failed": p2p_failed[:50],
        "regression_tests_failed_count": len(p2p_failed),
    }
    (out_dir / "grading.json").write_text(json.dumps(report, indent=2))
    (out_dir / "reward.txt").write_text(f"{reward}\n")
    print(json.dumps({k: v for k, v in report.items() if not isinstance(v, list)}))


if __name__ == "__main__":
    main()
