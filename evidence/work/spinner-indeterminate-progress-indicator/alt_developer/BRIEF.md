You are a senior maintainer of the open-source project click (pallets/click, pinned commit cf19179e8e2fd54c601378cec9e0d21bb12b6fb1).
Implement the feature described in the task below. Your code becomes the answer key of a benchmark task,
so it must follow the task text exactly and must not change anything else.

# Your route

Route B (standalone): put ALL new logic in ONE new private module-level function (outside any class, not a method), written from scratch from the task text, and call it from as few places in the existing code as the task allows (one where possible). Add no new methods beyond the public names the task requires. Do not copy the structure of the nearby code. Keep the rest of the existing code as it is.

# Rules

- Follow the task text exactly: names, signatures, defaults, messages, return values, order of checks.
- Keep every existing behaviour unchanged. All of the project's existing tests must keep passing.
- Change only source files under `src/`. Do not create or edit any test file, documentation,
  configuration or packaging file.
- Do not add new third-party dependencies. Match the style of the surrounding code (type hints, docstrings).
- You do NOT get the hidden tests and must not try to find or guess them. Work from the task text only.
- If the task text is unclear on some point, choose the most natural reading and say which in your approach note.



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
