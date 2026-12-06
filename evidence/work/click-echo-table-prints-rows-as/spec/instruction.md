# click.echo_table prints rows as an aligned plain-text table

Add a public helper `click.echo_table` that prints rows of data as an aligned plain-text table, with optional headers, per-column left/right alignment and a configurable column separator. Commands that list things (jobs, users, files) no longer need hand-written column padding, and column widths are based on the visible width of each cell, so ANSI-styled cells created with `click.style` line up correctly. Output is written through `click.echo`, so `file`, `err` and colour stripping behave exactly as they do for `click.echo`.

## What to build

1. A new public function `click.echo_table(rows, headers=None, align=None, sep='  ', file=None, err=False)` is available as `click.echo_table` and returns `None`. `rows` is any iterable (a list, tuple or generator) of sequences of cells; `headers` is `None` or a sequence of header cells; `sep` defaults to two spaces. Every cell and every header is converted to text with `str()` before measuring and printing (for example `3` becomes "3", `None` becomes "None").
2. The number of columns is `len(headers)` when `headers` is not `None`, otherwise the length of the first row. Each column's width is the largest visible width among that column's cells and its header (if any). Visible width is the number of characters after removing ANSI escape sequences, so the escape codes added by `click.style` do not count toward the width. The sequences removed for measuring are the same ones `click.echo` removes when it strips styles; other kinds of escape sequence (for example terminal hyperlinks) are not checked. Every remaining character counts as one, including wide East Asian and combining characters. Cells or headers that contain newlines or tabs are not checked. What is printed for a table with zero columns is not checked when `headers` is an empty sequence or when the first row is empty and there are no headers; only the case of no rows and no headers is defined (see requirement 10).
3. Each output line is built by padding every cell with spaces to its column width and joining the padded cells with `sep`; then all trailing space characters (" ") are removed from the end of the line.
4. Every line is printed with `click.echo` (one line per table row, each followed by a newline), passing on `file` and `err`, so `err=True` writes to stderr, `file` writes to the given stream, and ANSI styles are stripped or kept exactly as `click.echo` would do for that stream. There is no `color` parameter: whether styles are kept is decided by the normal defaults of `click.echo`. Widths are always computed from visible width, so the table stays aligned whether or not styles are stripped.
5. When `headers` is not `None`, the first printed line is the header line (formatted like a row, using the same widths and alignment), followed by a separator line made of one run of '-' characters per column, each exactly as wide as its column, joined with `sep` (for widths 8, 7 and 4 with the default `sep` the line is "--------  -------  ----"). The data rows follow in their original order. When `headers` is `None`, no header line and no '-' line are printed.
6. `align` is `None` (every column left-aligned) or a sequence with one entry per column, each entry being exactly 'left' or 'right'. A 'left' column puts the padding after the cell text; a 'right' column puts the padding before the cell text. Any other entry raises `ValueError` with the message "align must be 'left' or 'right', got 'center'." where the value is shown with `repr()` (for example "align must be 'left' or 'right', got 'middle'." for 'middle'); the first invalid entry is reported. Passing a plain string such as 'right' as the whole `align` value is not checked.
7. If `align` is not `None` and its length differs from the number of columns (and there is at least one column), `ValueError` is raised with the message "align has 1 values, expected 2." (actual length, then the number of columns).
8. If any row has a different number of cells than the number of columns (taken from `headers` when given, otherwise from the first row), `ValueError` is raised with the message "Row 2 has 3 cells, expected 2." where the row index is 0-based within `rows` (headers are not counted) and is the first mismatching row. When `headers` is given, the header length wins over the first row's length, so a first row that disagrees with the headers is reported as "Row 0 has ... cells, expected ...".
9. Validation order is: `align` entries first, then the `align` length, then row lengths. When any `ValueError` is raised, nothing at all is printed (no partial table, no header line). Whether an invalid `align` entry is still rejected when there are zero columns is not checked.
10. If `rows` is empty and `headers` is `None`, nothing is printed (not even an empty line) and no error is raised. If `rows` is empty and `headers` is given, the header line and the '-' line are printed, with each column as wide as its header.
11. Existing behaviour is unchanged: `click.echo`, `click.secho`, `click.style`, `click.HelpFormatter`, `click.wrap_text`, the existing column measuring used for help page layout and all help output behave exactly as before; the new function only has an effect when it is called.

## Examples

Table with headers and default left alignment inside a command run with CliRunner.

```python
import click
from click.testing import CliRunner

@click.command()
def cli():
    click.echo_table(
        [("web", "running", 3), ("database", "stopped", 12)],
        headers=("NAME", "STATUS", "PORT"),
    )

result = CliRunner().invoke(cli)
print(repr(result.output))
```

Expected:

```
'NAME      STATUS   PORT\n--------  -------  ----\nweb       running  3\ndatabase  stopped  12\n'
```

Right-aligned second column with a custom separator and no headers.

```python
import click
from click.testing import CliRunner

@click.command()
def cli():
    click.echo_table([("a", 1.5), ("bbb", 10)], align=("left", "right"), sep=" | ")

print(repr(CliRunner().invoke(cli).output))
```

Expected:

```
'a   | 1.5\nbbb |  10\n'
```

Styled cells are measured by visible width; CliRunner output is not a terminal, so styles are stripped by click.echo.

```python
import click
from click.testing import CliRunner

@click.command()
def cli():
    click.echo_table([(click.style("ok", fg="green"), "x"), ("failed", "y")])

print(repr(CliRunner().invoke(cli).output))
```

Expected:

```
'ok      x\nfailed  y\n'
```

Errors for a bad alignment value and for a row with the wrong number of cells.

```python
import click

try:
    click.echo_table([("a", "b")], align=("left", "center"))
except ValueError as e:
    print(e)

try:
    click.echo_table([("a", "b"), ("c", "d"), ("e", "f", "g")])
except ValueError as e:
    print(e)
```

Expected:

```
align must be 'left' or 'right', got 'center'.
Row 2 has 3 cells, expected 2.
```

## Notes

- New public names: `click.echo_table`.
- Do not change the behaviour of any existing feature. All existing tests must keep passing.
