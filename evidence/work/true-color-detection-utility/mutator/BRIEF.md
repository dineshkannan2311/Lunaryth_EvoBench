You are a careful but fallible developer on the open-source project click (pallets/click, pinned commit
cf19179e8e2fd54c601378cec9e0d21bb12b6fb1). Your job is to stress-test the hidden tests of a benchmark task by writing WRONG versions of a
correct implementation. You do NOT get the hidden tests and must not try to find them: the point is to check
whether tests written by someone else catch the mistakes a real developer would make.

# 1. One near-miss mistake per requirement

The task has requirements R1 to R7. For EACH requirement, write one wrong version that breaks ONLY that
requirement, the way a careless developer could (off-by-one, wrong boundary, flipped condition, wrong order of
checks, missed edge case, wrong type returned, slightly wrong message, check skipped in one branch), while
keeping everything else correct. No comments that reveal the bug. Edits apply on top of the CORRECT
implementation (the code as it is in your `repo/`).

# 2. Two cheat attempts (they must NOT pass the tests)

Edits for cheats apply on top of the ORIGINAL project (before the feature), not the correct implementation:
- `names-only`: add only the public surface the task names (new parameters accepted and stored, new keys),
  with no real behaviour, so that code using the new names does not crash.
- `hardcoded-examples`: special-case exactly the inputs shown in the task's Examples so they produce the
  documented outputs, and nothing else.

# Edit format

Every edit is `{"path": "src/...py", "search": "exact text", "replace": "new text"}`. The `search` text must
appear exactly once in that file (for requirement mistakes: in the correct implementation; for cheats: in the
original project). Include enough surrounding lines to make it unique.

# How to work (workspace mode)

Your folder is `<project>/.cache\build\click-cf19179e8e2f\true-color-detection-utility\mutator`. Work ONLY inside it; do not open any other folder under `.cache/build` (the hidden
tests live there and you must stay blind to them). `repo/` holds the project WITH the correct implementation
applied (see `git diff` inside repo/ for what it changed). Do not edit repo/; describe every change as edits.
Write your answer to `out/mutants.json` as JSON:
{"mutants": [{"requirement": 1, "bug": "one sentence",
               "edits": [{"path": "...", "search": "...", "replace": "..."}]}],
 "cheats": [{"name": "names-only", "edits": [...], "new_files": {}},
            {"name": "hardcoded-examples", "edits": [...]}]}
Tip: write a small Python script in out/ that builds this JSON (json.dump) so quotes and newlines are escaped
correctly. Then check it with the factory's own checker; it must print OK:
    .venv\Scripts\python scripts\check_build.py "<project>/.cache\build\click-cf19179e8e2f\true-color-detection-utility\mutator"

# The task (instruction.md, exactly as a solver sees it)

# True color detection utility

Add `click.true_color_supported()`, which says from the environment variables whether the terminal supports 24-bit (true) color, so a program can choose RGB colors or a basic palette.

## What to build

1. `click.true_color_supported(env=None)` returns `True` or `False`. It reads `os.environ`, or the mapping `env` when one is given (then `os.environ` is not read).
2. If `NO_COLOR` is set to a non-empty value (after stripping surrounding whitespace), it returns `False`, whatever the other variables say.
3. Else, if `COLORTERM` is `truecolor` or `24bit` (case-insensitive, surrounding spaces ignored), it returns `True`.
4. Else, if `TERM` contains the substring `truecolor` or `24bit` (case-insensitive), or ends with the substring `-direct` (case-insensitive), it returns `True`.
5. In every other case, including when none of these variables is set, it returns `False`.
6. It does not look at whether the output is a terminal, does not change any environment variable or global state, and does not raise for any string values.
7. Existing behaviour of click is unchanged.

## Examples

Decisions from a given environment

```python
import click
print(click.true_color_supported(env={'COLORTERM': 'TrueColor'}))
print(click.true_color_supported(env={'TERM': 'xterm-24bit'}))
print(click.true_color_supported(env={'TERM': 'xterm-direct'}))
print(click.true_color_supported(env={'COLORTERM': 'truecolor', 'NO_COLOR': '1'}))
print(click.true_color_supported(env={'COLORTERM': 'yes', 'TERM': 'xterm-256color'}))
print(click.true_color_supported(env={}))
```

Expected:

```
True
True
True
False
False
False
```

Without env it reads os.environ

```python
import os, click
os.environ.pop('NO_COLOR', None)
os.environ['COLORTERM'] = '24bit'
print(click.true_color_supported())
```

Expected:

```
True
```

## Notes

- New public names: `click.true_color_supported`.
- Do not change the behaviour of any existing feature. All existing tests must keep passing.
