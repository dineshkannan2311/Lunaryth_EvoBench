#!/bin/bash
# Grader. The code being graded is NOT trusted: it must not be able to change its own score.
#  1. The score starts at 0.0; only grade.py can raise it.
#  2. The project's original tests are put back, the new tests are added, and so are trap tests that must fail.
#  3. The tests run as an ordinary user that cannot change the tests, the score or the grading files.
#  4. Everything that user left running is stopped before the score is computed.
#  5. grade.py applies the official rule. It runs without loading anything the solver could have left behind.
APP_DIR="${APP_DIR:-/app}"
TESTS_DIR="${TESTS_DIR:-/tests}"
OUT="/logs/verifier"
BASE_COMMIT="cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"
SAFE_PYTHON="python -I -S"            # ignores PYTHON* settings, the current folder and start-up files
mkdir -p "$OUT"
echo 0.0 > "$OUT/reward.txt"
cd "$APP_DIR" || exit 0

printf '[core]\n\trepositoryformatversion = 0\n' > .git/config
git -c core.hooksPath=/dev/null checkout --quiet "$BASE_COMMIT" -- tests
git -c core.hooksPath=/dev/null clean -fdq -- tests
cp "$TESTS_DIR/test_task_feature.py" "tests/test_task_feature.py"

WORK="$(mktemp -d)"
mkdir "$WORK/out" "$WORK/secret"
cp "$TESTS_DIR/outcomes_plugin.py" "$WORK/"
$SAFE_PYTHON "$TESTS_DIR/grade.py" plant "tests/test_task_feature.py" "$WORK/secret/traps.json"
chown -R root:root "$APP_DIR"
chmod -R go-w,a+rX "$APP_DIR"
chmod 755 "$WORK"
chmod 700 "$WORK/secret" "$TESTS_DIR" "$OUT"
chown agent "$WORK/out"

runuser -u agent -- env HOME=/home/agent EVOBENCH_OUTCOMES="$WORK/out/outcomes.json" PYTHONPATH="$WORK" \
  PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider -p outcomes_plugin tests > "$OUT/pytest.log" 2>&1
runuser -u agent -- kill -9 -1 2> /dev/null

$SAFE_PYTHON "$TESTS_DIR/grade.py" "$TESTS_DIR" "$WORK/out/outcomes.json" "$OUT" "$WORK/secret/traps.json" \
  || echo 0.0 > "$OUT/reward.txt"
chmod -R a+rX "$OUT"
