You are a senior test engineer for the open-source project click (pallets/click, pinned commit cf19179e8e2fd54c601378cec9e0d21bb12b6fb1).
Write the hidden tests of a benchmark task. A solver will implement the feature from the task text alone;
your tests decide whether the solver got it right. Nobody has implemented the feature yet: you do NOT get
an answer key and must not write one.

# Rules for the tests (file `test_task_feature.py`, pytest)

- Test only what the task text states. Every assertion must follow from a numbered requirement or an example.
  Never test an implementation detail (private helpers, internal structure, exact repr of internals).
- Traceability: the docstring of EVERY test function starts with the numbers of the requirements it checks,
  e.g. `"""R3, R5: a relative value is resolved against the base."""`. The task has requirements R1 to R12.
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

# spinner: indeterminate progress indicator

`click.spinner` is a context manager that shows a text spinner for tasks of unknown length, where `click.progressbar` cannot be used. On a terminal it animates a single line and removes it when the block ends. On a non-terminal stream it writes just the label once, so piped output and captured test output stay clean. A manual mode makes the output deterministic for tests.

## What to build

1. `click.spinner(label='', file=None, hidden=False, frames='|/-\\', auto=True)` returns a context manager. The default `frames` is the four characters `|`, `/`, `-`, `\`. The `as` target is an object with a `tick()` method and a readable and assignable `label` attribute. `label` starts as the given label.
2. If `frames` is an empty string, calling `click.spinner(...)` raises `ValueError` with the message "frames must not be empty". This happens before the block is entered.
3. Output goes to `file` if given. Otherwise it goes to standard output, resolved when the block is entered, so `CliRunner` captures it. Output is flushed after each write.
4. The stream that output goes to (the given `file`, or standard output as resolved when the block is entered) counts as a terminal if its `isatty()` returns True, checked once when the block is entered.
5. Terminal, `hidden=False`: entering the block writes nothing. Each `tick()` writes `'\r'` + the current frame + `' '` + the current `label`, then moves to the next frame. The first tick uses `frames[0]` and frames wrap around after the last one.
6. Terminal exit, `hidden=False`: when the block exits, normally or by an exception, the spinner writes `'\r'`, then N spaces, then `'\r'`. N is the length of the most recently written spinner line, counting the frame, the separating space and the label but not the `'\r'`. N is 0 if no line was written. Exceptions from the block propagate unchanged.
7. Non-terminal stream, `hidden=False`: entering the block writes exactly the label followed by `'\n'`, which is just `'\n'` for an empty label. Nothing else is ever written, including by `tick()` and on exit.
8. `hidden=True` writes nothing at all, on any stream, including from `tick()` and on exit.
9. `auto=False`: only calls to `tick()` advance the spinner and no background thread is used.
10. `auto=True`: a background thread calls the tick behaviour every 0.1 seconds while the block runs, with the first automatic tick 0.1 seconds after entering (so a block shorter than that gets no automatic tick); manual `tick()` calls are still allowed and advance the frame in the same way; the thread has stopped before the exit cleanup is written, and nothing is written after the block exits.
11. Reassigning `label` inside the block changes the text used by later ticks. It writes nothing by itself.
12. Calling `tick()` after the block has exited writes nothing.

## Examples

Manual ticks on a terminal, with a label change and the cleanup on exit.

```python
import io, click
class TTY(io.StringIO):
    def isatty(self):
        return True
f = TTY()
with click.spinner('Working', file=f, auto=False) as s:
    s.tick(); s.tick()
    s.label = 'Done'
    s.tick()
print(repr(f.getvalue()))
```

Expected:

```
'\r| Working\r/ Working\r- Done\r      \r'
```

Custom frames wrap around.

```python
f = TTY()
with click.spinner('Hi', file=f, frames='ab', auto=False) as s:
    s.tick(); s.tick(); s.tick()
print(repr(f.getvalue()))
```

Expected:

```
'\ra Hi\rb Hi\ra Hi\r    \r'
```

A non-terminal stream gets only the label and a newline.

```python
f = io.StringIO()
with click.spinner('Loading', file=f, auto=False) as s:
    s.tick()
print(repr(f.getvalue()))
```

Expected:

```
'Loading\n'
```

A hidden spinner writes nothing, even on a terminal.

```python
f = TTY()
with click.spinner('x', file=f, hidden=True, auto=False) as s:
    s.tick()
print(repr(f.getvalue()))
```

Expected:

```
''
```

Empty frames are rejected.

```python
click.spinner(frames='')
```

Expected:

```
ValueError: frames must not be empty
```

## Notes

- New public names: `click.spinner`.
- Do not change the behaviour of any existing feature. All existing tests must keep passing.
