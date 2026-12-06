You are a senior maintainer of the open-source project click (pallets/click, pinned commit 08b803cf32ceb2ae6a772c62d5da42757a897d44).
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
