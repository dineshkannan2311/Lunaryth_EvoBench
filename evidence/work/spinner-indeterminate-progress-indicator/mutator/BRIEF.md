You are a careful but fallible developer on the open-source project click (pallets/click, pinned commit
cf19179e8e2fd54c601378cec9e0d21bb12b6fb1). Your job is to stress-test the hidden tests of a benchmark task by writing WRONG versions of a
correct implementation. You do NOT get the hidden tests and must not try to find them: the point is to check
whether tests written by someone else catch the mistakes a real developer would make.

# 1. One near-miss mistake per requirement

The task has requirements R1 to R12. For EACH requirement, write one wrong version that breaks ONLY that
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

# Answer format

Answer with JSON only:
{"mutants": [{"requirement": 1, "bug": "one sentence",
               "edits": [{"path": "...", "search": "...", "replace": "..."}]}],
 "cheats": [{"name": "names-only", "edits": [...], "new_files": {}},
            {"name": "hardcoded-examples", "edits": [...]}]}

# The correct implementation (diff against the original project)

```diff
diff --git a/src/click/__init__.py b/src/click/__init__.py
index a34ab02..ed893ae 100644
--- a/src/click/__init__.py
+++ b/src/click/__init__.py
@@ -51,6 +51,7 @@ from .termui import pause as pause
 from .termui import progressbar as progressbar
 from .termui import prompt as prompt
 from .termui import secho as secho
+from .termui import spinner as spinner
 from .termui import style as style
 from .termui import unstyle as unstyle
 from .types import BOOL as BOOL
diff --git a/src/click/termui.py b/src/click/termui.py
index 8fe0085..d669602 100644
--- a/src/click/termui.py
+++ b/src/click/termui.py
@@ -7,10 +7,13 @@ import itertools
 import os
 import re
 import sys
+import threading
 import typing as t
 from contextlib import AbstractContextManager
+from contextlib import contextmanager
 from contextlib import redirect_stdout
 from gettext import gettext as _
+from types import SimpleNamespace
 
 from . import _compat
 from ._compat import isatty
@@ -811,6 +814,89 @@ def secho(
     return echo(message, file=file, nl=nl, err=err, color=color)
 
 
+def spinner(
+    label: str = "",
+    file: t.TextIO | None = None,
+    hidden: bool = False,
+    frames: str = "|/-\\",
+    auto: bool = True,
+) -> AbstractContextManager[t.Any]:
+    """Context manager showing a text spinner for tasks of unknown length.
+
+    On a terminal a single line is animated and removed when the block
+    ends. On a non-terminal stream only the label is written once. The
+    ``as`` target has a ``tick()`` method and a ``label`` attribute.
+
+    :param label: the text shown next to the spinner.
+    :param file: the stream to write to. Defaults to standard output,
+        resolved when the block is entered.
+    :param hidden: write nothing at all.
+    :param frames: the characters to cycle through.
+    :param auto: advance the spinner from a background thread every 0.1
+        seconds. If false, only ``tick()`` advances it.
+
+    .. versionadded:: 8.5.0
+    """
+    if not frames:
+        raise ValueError("frames must not be empty")
+
+    @contextmanager
+    def _spin() -> cabc.Iterator[t.Any]:
+        stream = file if file is not None else sys.stdout
+        is_tty = isatty(stream)
+        lock = threading.Lock()
+        stop = threading.Event()
+        index = 0
+        width = 0
+        active = True
+
+        def tick() -> None:
+            nonlocal index, width
+
+            with lock:
+                if hidden or not is_tty or not active:
+                    return
+
+                line = f"{frames[index % len(frames)]} {target.label}"
+                stream.write(f"\r{line}")
+                stream.flush()
+                index += 1
+                width = len(line)
+
+        target = SimpleNamespace(label=label, tick=tick)
+        thread: threading.Thread | None = None
+
+        if not hidden:
+            if not is_tty:
+                stream.write(f"{label}\n")
+                stream.flush()
+            elif auto:
+
+                def run() -> None:
+                    while not stop.wait(0.1):
+                        tick()
+
+                thread = threading.Thread(target=run, daemon=True)
+                thread.start()
+
+        try:
+            yield target
+        finally:
+            stop.set()
+
+            if thread is not None:
+                thread.join()
+
+            with lock:
+                active = False
+
+                if is_tty and not hidden:
+                    stream.write(f"\r{' ' * width}\r")
+                    stream.flush()
+
+    return _spin()
+
+
 @t.overload
 def edit(
     text: bytes | bytearray,

```

# The task (instruction.md, exactly as a solver sees it)

# spinner: indeterminate progress indicator

`click.spinner` is a context manager that shows a text spinner for tasks of unknown length, where `click.progressbar` cannot be used. On a terminal it animates a single line and removes it when the block ends. On a non-terminal stream it writes just the label once, so piped output and captured test output stay clean. A manual mode makes the output deterministic for tests.

## What to build

1. `click.spinner(label='', file=None, hidden=False, frames='|/-\\', auto=True)` returns a context manager. The default `frames` is the four characters `|`, `/`, `-`, `\`. The `as` target is an object with a `tick()` method and a readable and assignable `label` attribute. `label` starts as the given label. Entering the same object returned by `click.spinner` more than once is not checked, and neither is the state of the target on reentry; each call to `click.spinner(...)` should be used for a single block.
2. If `frames` is an empty string, calling `click.spinner(...)` raises `ValueError` with the message "frames must not be empty". This happens before the block is entered, and it happens regardless of the value of `hidden`, `auto`, `file` or `label`.
3. Output goes to `file` if given. Otherwise it goes to standard output, resolved when the block is entered, so `CliRunner` captures it. Output is flushed after writing; the stream must be flushed after each write that the spinner makes, and the final flushed state must contain all text written so far. Flushing once at the end of each logical operation (a tick, the non-terminal label entry, the exit cleanup) is sufficient, and the exact number of `write` and `flush` calls is not checked. Only the concatenated text written to the stream is specified: a line or the cleanup may be written with one write call or several.
4. The stream that output goes to (the given `file`, or standard output as resolved when the block is entered) counts as a terminal if its `isatty()` returns True, checked once when the block is entered. What happens if `isatty()` raises an exception is not checked.
5. Terminal, `hidden=False`: entering the block writes nothing. Each `tick()` writes `'\r'` + the current frame + `' '` + the current `label`, then moves to the next frame. The first tick uses `frames[0]` and frames wrap around after the last one. The label is used as the text of the current `label` attribute; it is expected to be a string, and assigning a non-string value (such as an int or `None`) is not checked. Only the concatenated text is specified, not how many write calls produce it.
6. Terminal exit, `hidden=False`: when the block exits, normally or by an exception, the spinner writes `'\r'`, then N spaces, then `'\r'`. N is the `len()` of the Python string of the most recently written spinner line (that is, the number of code points), counting the frame, the separating space and the label but not the `'\r'`. Display width of wide or combining characters is not taken into account. N is 0 if no line was written. Exceptions from the block propagate unchanged. Only the concatenated text is specified, not how many write calls produce it.
7. Non-terminal stream, `hidden=False`: entering the block writes exactly the label followed by `'\n'`, which is just `'\n'` for an empty label. Nothing else is ever written, including by `tick()` and on exit.
8. `hidden=True` writes nothing at all, on any stream, including from `tick()` and on exit. The `ValueError` for empty `frames` from requirement 2 is still raised when `hidden=True`.
9. `auto=False`: only calls to `tick()` advance the spinner and no background thread is used.
10. `auto=True`: a background thread calls the tick behaviour every 0.1 seconds while the block runs, with the first automatic tick 0.1 seconds after entering (so a block shorter than that gets no automatic tick); manual `tick()` calls are still allowed and advance the frame in the same way; the thread has stopped before the exit cleanup is written, and nothing is written after the block exits. The exact timing of automatic ticks (including drift) is not checked beyond the 0.1 second interval and the first-tick rule above. Consistency of the frame sequence when a manual `tick()` is called at the same moment as an automatic tick is not checked; tests do not call `tick()` manually while the background thread could tick at the same time.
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
