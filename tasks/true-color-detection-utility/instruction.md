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
