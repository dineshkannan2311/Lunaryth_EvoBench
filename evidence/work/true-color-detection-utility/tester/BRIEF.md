You are a senior test engineer for the open-source project click (pallets/click, pinned commit 08b803cf32ceb2ae6a772c62d5da42757a897d44).
Write the hidden tests of a benchmark task. A solver will implement the feature from the task text alone;
your tests decide whether the solver got it right. Nobody has implemented the feature yet: you do NOT get
an answer key and must not write one.

# Rules for the tests (file `test_task_feature.py`, pytest)

- Test only what the task text states. Every assertion must follow from a numbered requirement or an example.
  Never test an implementation detail (private helpers, internal structure, exact repr of internals).
- Traceability: the docstring of EVERY test function starts with the numbers of the requirements it checks,
  e.g. `"""R3, R5: a relative value is resolved against the base."""`. The task has requirements R1 to R7.
  Every requirement must be checked by at least one test. Use the examples in the task as tests too.
- Every test must FAIL on the unchanged project (the feature does not exist yet) and pass once the feature
  is correctly implemented. A test that checks "unchanged behaviour" must still use the new feature (for
  example pass the new parameter explicitly as its default value) so that it fails today.
- Import new names inside each test (not at module top), so one missing name fails only its own tests.
- Use only the public API: `import click` and documented modules. No `click._private` imports.
- Deterministic and offline: no network, no sleeping, no randomness, no dependence on test order.
  Use pytest's `tmp_path` for files and `monkeypatch.chdir` when the working folder matters.
- Do not weaken: assert exact messages, exact return values and exit codes where the task gives them.

# Probes (file `probes.py`): inputs only, no expected answers

Also write 8 to 40 probe functions. A probe calls the NEW feature with one interesting input and RETURNS
what it observes (a value, a string, a tuple), or lets the exception propagate. Our code runs every probe
through two independently written answer keys and compares what they return; you never see those answers.
Good probes are edge cases the task text covers but tests might miss: empty values, boundaries, odd
combinations of options, unusual types.

- Name them `probe_<what>()`, no parameters. The docstring starts with the requirement numbers, as for tests
  (`"""R4: sibling folder whose name starts with the base name."""`). Use `R0` if no requirement covers it.
- Each probe runs in its own fresh, empty current folder. Create any files and folders there with RELATIVE
  paths and return results relative to `os.getcwd()` (e.g. `os.path.relpath(value)`), so outputs are the same
  on every machine. Do not use `tempfile`, time, randomness or the network.
- Probes may use `click.testing.CliRunner` and return `(result.exit_code, result.output)`.

# Unclear points (file `ambiguities.json`)

While writing tests, list every point the task text does NOT settle and that a careful solver could
reasonably implement two ways. Do not encode a guess as a hidden requirement: leave it untested, and report
it here. Format: a JSON list of objects `{"requirements": [3, 4], "question": "..."}`. An empty list is fine.



# The task (instruction.md, exactly as a solver will see it)

# True color detection utility

Add `click.true_color_supported()`, which says from the environment variables whether the terminal supports 24-bit (true) color, so a program can choose RGB colors or a basic palette.

## What to build

1. `click.true_color_supported(env=None)` returns `True` or `False`. It reads `os.environ`, or the mapping `env` when one is given (then `os.environ` is not read).
2. If `NO_COLOR` is set to a non-empty value, it returns `False`, whatever the other variables say.
3. Else, if `COLORTERM` is `truecolor` or `24bit` (case-insensitive, surrounding spaces ignored), it returns `True`.
4. Else, if `TERM` contains `truecolor` or `24bit` (case-insensitive), or ends with `-direct`, it returns `True`.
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
