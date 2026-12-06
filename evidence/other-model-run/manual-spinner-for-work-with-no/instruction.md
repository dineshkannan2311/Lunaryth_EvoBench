# Manual spinner for work with no known total

Use `click.spinner` to show that work is ongoing when there is no meaningful total. The caller advances the spinner explicitly, and output goes to stderr by default so stdout remains available for command results.

## What to build

1. Each call to `click.spinner(label, *, file=None)` returns a single-use context manager that yields a zero-argument callable named `advance`. Reject repeated entry, including an attempt to enter the same manager while it is active. A rejected re-entry leaves the active context unchanged. The exception type and message for repeated entry are not checked.
2. Use the supplied writable text stream when `file` is not `None`; otherwise use the current stderr at context entry. Do not prevalidate the stream; propagate errors from required stream operations. For each frame or line below, the specified text may be sent in one write call or split across multiple write calls in order, followed by the specified flush. Ignore write return values: do not retry a short write that returns without raising.
3. At context entry, choose TTY behavior if the selected stream's `isatty()` returns a truthy value and non-TTY behavior if the attribute is absent or the call returns a falsey value. If the attribute exists but is not callable, attempting to call it raises `TypeError`; do not treat it as absent. Propagate errors from the call and keep the choice throughout the context.
4. On TTY entry, write a carriage return, `|`, one space, and `label`, then flush without adding a newline.
5. Each active TTY call to `advance` consumes the next frame before writing a carriage return, that frame, one space, and `label`, then flushing without a newline. Propagate write and flush errors without rolling back the frame. Cycle through `|`, `/`, `-`, and backslash, with `/` first.
6. After successful TTY entry, on exit write a carriage return, `label`, two spaces, and a newline, then flush, even if the body raises. If exit output also fails, propagate its exception with the body exception as context.
7. On non-TTY entry, write `label` followed by a newline and flush. Active calls to `advance` and context exit produce no writes or flushes.
8. At context entry, before selecting or interacting with the stream, reject a non-string label with `TypeError`. Use every string label verbatim, including the empty string.
9. While the context is active, `advance` returns `None` on both TTY and non-TTY streams.
10. Mark `advance` inactive before exit output, including on exceptional exit. An inactive zero-argument call raises `RuntimeError` with the message "Spinner is not active." before any stream interaction, regardless of stream mode. Calls with arguments raise `TypeError`.
11. Do not suppress exceptions raised by the context body.
12. Never close the selected stream.
13. Do not advance frames automatically or use a background thread or timer.

## Examples

Advance twice on a terminal.

```python
import io
import click

class Terminal(io.StringIO):
    def isatty(self):
        return True

stream = Terminal()
with click.spinner('Working', file=stream) as advance:
    advance()
    advance()
stream.getvalue()
```

Expected:

```
'\r| Working\r/ Working\r- Working\rWorking  \n'
```

An empty label still produces one line on a non-terminal stream.

```python
import io
import click

stream = io.StringIO()
with click.spinner('', file=stream) as advance:
    advance()
stream.getvalue()
```

Expected:

```
'\n'
```

A saved callable cannot advance a finished spinner.

```python
import io
import click

with click.spinner('Working', file=io.StringIO()) as advance:
    pass
advance()
```

Expected:

```
RuntimeError: Spinner is not active.
```

## Notes

- New public names: `click.spinner`.
- The behaviour of existing features stays exactly as before.
- Direct invocation of the context manager's exit protocol without a successful entry, or more than once, is not checked.
