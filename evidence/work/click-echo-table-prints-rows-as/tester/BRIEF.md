You are a senior test engineer for the open-source project click (pallets/click, pinned commit cf19179e8e2fd54c601378cec9e0d21bb12b6fb1).
Write the hidden tests of a benchmark task. A solver will implement the feature from the task text alone;
your tests decide whether the solver got it right. Nobody has implemented the feature yet: you do NOT get
an answer key and must not write one.

# Rules for the tests (file `test_task_feature.py`, pytest)

- Test only what the task text states. Every assertion must follow from a numbered requirement or an example.
  Never test an implementation detail (private helpers, internal structure, exact repr of internals).
- Traceability: the docstring of EVERY test function starts with the numbers of the requirements it checks,
  e.g. `"""R3, R5: a relative value is resolved against the base."""`. The task has requirements R1 to R11.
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

# How to work (workspace mode)

Your folder is `<project>/.cache\build\click-cf19179e8e2f\click-echo-table-prints-rows-as\tester`. Work ONLY inside it and do not open any other folder under `.cache/build`.
`repo/` holds the UNCHANGED project at the pinned commit: read it for the public API and the style of the
existing tests, but do not edit it. Write your three files into `out/`:
`out/test_task_feature.py`, `out/probes.py`, `out/ambiguities.json`.

Run your tests against the unchanged project in Docker (from the factory folder `<project>/`):
    .venv\Scripts\python scripts\sandbox_run.py "<project>/.cache\build\click-cf19179e8e2f\click-echo-table-prints-rows-as\tester" --feature
Every test must FAIL there (the feature does not exist yet) and none may ERROR for another reason
(a typo, a bad fixture). Then check your work with the factory's own checker; it must print OK:
    .venv\Scripts\python scripts\check_build.py "<project>/.cache\build\click-cf19179e8e2f\click-echo-table-prints-rows-as\tester"

# The task (instruction.md, exactly as a solver will see it)

# click.echo_table prints rows as an aligned plain-text table

Add a public helper `click.echo_table` that prints rows of data as an aligned plain-text table, with optional headers, per-column left/right alignment and a configurable column separator. Commands that list things (jobs, users, files) no longer need hand-written column padding, and column widths are based on the visible width of each cell, so ANSI-styled cells created with `click.style` line up correctly. Output is written through `click.echo`, so `file`, `err` and colour stripping behave exactly as they do for `click.echo`.

## What to build

1. A new public function `click.echo_table(rows, headers=None, align=None, sep='  ', file=None, err=False)` is available as `click.echo_table` and returns `None`. `rows` is any iterable (a list, tuple or generator) of sequences of cells; `headers` is `None` or a sequence of header cells; `sep` defaults to two spaces. Every cell and every header is converted to text with `str()` before measuring and printing (for example `3` becomes "3", `None` becomes "None").
2. The number of columns is `len(headers)` when `headers` is not `None`, otherwise the length of the first row. Each column's width is the largest visible width among that column's cells and its header (if any). Visible width is the number of characters after removing ANSI escape sequences, so the escape codes added by `click.style` do not count toward the width.
3. Each output line is built by padding every cell with spaces to its column width and joining the padded cells with `sep`; then all trailing space characters (" ") are removed from the end of the line.
4. Every line is printed with `click.echo` (one line per table row, each followed by a newline), passing on `file` and `err`, so `err=True` writes to stderr, `file` writes to the given stream, and ANSI styles are stripped or kept exactly as `click.echo` would do for that stream. Widths are always computed from visible width, so the table stays aligned whether or not styles are stripped.
5. When `headers` is not `None`, the first printed line is the header line (formatted like a row, using the same widths and alignment), followed by a separator line made of one run of '-' characters per column, each exactly as wide as its column, joined with `sep` (for widths 8, 7 and 4 with the default `sep` the line is "--------  -------  ----"). The data rows follow in their original order. When `headers` is `None`, no header line and no '-' line are printed.
6. `align` is `None` (every column left-aligned) or a sequence with one entry per column, each entry being exactly 'left' or 'right'. A 'left' column puts the padding after the cell text; a 'right' column puts the padding before the cell text. Any other entry raises `ValueError` with the message "align must be 'left' or 'right', got 'center'." where the value is shown with `repr()` (for example "align must be 'left' or 'right', got 'middle'." for 'middle'); the first invalid entry is reported.
7. If `align` is not `None` and its length differs from the number of columns (and there is at least one column), `ValueError` is raised with the message "align has 1 values, expected 2." (actual length, then the number of columns).
8. If any row has a different number of cells than the number of columns (taken from `headers` when given, otherwise from the first row), `ValueError` is raised with the message "Row 2 has 3 cells, expected 2." where the row index is 0-based within `rows` (headers are not counted) and is the first mismatching row. When `headers` is given, the header length wins over the first row's length, so a first row that disagrees with the headers is reported as "Row 0 has ... cells, expected ...".
9. Validation order is: `align` entries first, then the `align` length, then row lengths. When any `ValueError` is raised, nothing at all is printed (no partial table, no header line).
10. If `rows` is empty and `headers` is `None`, nothing is printed (not even an empty line) and no error is raised. If `rows` is empty and `headers` is given, the header line and the '-' line are printed, with each column as wide as its header.
11. Existing behaviour is unchanged: `click.echo`, `click.secho`, `click.style`, `click.HelpFormatter`, `click.wrap_text`, `click.measure_table`, `click.iter_rows` and all help output behave exactly as before; the new function only has an effect when it is called.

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
