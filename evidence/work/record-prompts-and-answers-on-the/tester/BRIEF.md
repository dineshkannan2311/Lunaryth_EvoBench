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

# How to work (workspace mode)

Your folder is `<project>/.cache\build\click-cf19179e8e2f\record-prompts-and-answers-on-the\tester`. Work ONLY inside it and do not open any other folder under `.cache/build`.
`repo/` holds the UNCHANGED project at the pinned commit: read it for the public API and the style of the
existing tests, but do not edit it. Write your three files into `out/`:
`out/test_task_feature.py`, `out/probes.py`, `out/ambiguities.json`.

Run your tests against the unchanged project in Docker (from the factory folder `<project>/`):
    .venv\Scripts\python scripts\sandbox_run.py "<project>/.cache\build\click-cf19179e8e2f\record-prompts-and-answers-on-the\tester" --feature
Every test must FAIL there (the feature does not exist yet) and none may ERROR for another reason
(a typo, a bad fixture). Then check your work with the factory's own checker; it must print OK:
    .venv\Scripts\python scripts\check_build.py "<project>/.cache\build\click-cf19179e8e2f\record-prompts-and-answers-on-the\tester"

# The task (instruction.md, exactly as a solver will see it)

# Record prompts and unread input on the CliRunner result

Tests of interactive commands today can only search `click.testing.Result.output` to find out which questions were asked, which is fragile, and they cannot tell when part of the given input was never read. `click.testing.Result` gains a `prompts` list of (prompt text, answer) pairs recorded for every line read by `click.prompt` or `click.confirm` during `click.testing.CliRunner.invoke`, with hidden answers masked as '***', and an `unread_input` string holding the input the command never consumed. A new `strict_input` argument of `click.testing.CliRunner.invoke` turns leftover input into a `click.testing.UnreadInputError`, so a test fails when a command asked fewer questions than expected.

## What to build

1. `click.testing.Result` returned by `click.testing.CliRunner.invoke` has an attribute `prompts`: a `list` of 2-tuples `(prompt_text, answer)` of `str`, one tuple for each line read by `click.prompt` or `click.confirm` during that invocation (this includes prompts of options declared with `prompt=...`), in the order the lines were read. Each invocation gets a new list; it is an empty list `[]` when no prompt read a line.
2. `prompt_text` is the full prompt exactly as written to the output for that read, including choices, the default in square brackets and the suffix, e.g. `'Name [bob]: '` for `click.prompt('Name', default='bob')` and `'Continue? [y/N]: '` for `click.confirm('Continue?')`. It contains ANSI codes only when the output does (`invoke(..., color=True)`). Prompts with `err=True` are recorded the same way.
3. `answer` is the line read from the input with its trailing line ending (`"\n"` or `"\r\n"`) removed and otherwise unchanged: no stripping, no lower-casing and no type conversion (a `click.confirm` answer typed as `' Y '` is recorded as `' Y '`; an empty line that makes the default apply is recorded as `''`).
4. Every read is recorded separately: when a value is rejected and the prompt is shown again, and when `confirmation_prompt` asks a second time (recorded with the confirmation text, e.g. `'Repeat for confirmation: '`), each read adds its own tuple. When the input is exhausted and a prompt gets no line (the prompt aborts), no tuple is added for that attempt. Input read in any other way (for example `click.getchar` or reading `sys.stdin` directly) adds no tuple.
5. For a `click.prompt` call with `hide_input=True` (both the first read and the confirmation read), the recorded `answer` is always the literal string `'***'`, whatever was typed (including an empty line); the real value never appears in `prompts`. The value returned to the command is unchanged.
6. `click.testing.Result` has an attribute `unread_input`: the `str` a further `sys.stdin.read()` would have returned at the end of the invocation, i.e. the part of `input` the command never consumed (bytes input decoded with the runner's `charset`). It is `''` when all input was consumed or `input=None`. Computing it writes nothing to the output, also with `echo_stdin=True`.
7. The `click.testing.Result` constructor accepts two new optional keyword arguments, `prompts` (default `None`, stored as a new empty list) and `unread_input` (default `''`), so existing code that builds a `Result` without them keeps working.
8. `click.testing.CliRunner.invoke` accepts a new keyword argument `strict_input: bool = False`. With the default `False`, leftover input never changes `exit_code`, `exception` or `exc_info`, and invoke behaves exactly as before apart from filling the two new attributes. `strict_input` is not forwarded to the command's `main`.
9. `click.testing.UnreadInputError` is a new public exception class in `click.testing`, a subclass of `Exception` (not of `click.ClickException`). Its `str()` is `'Input not consumed: N line(s) left.'` where N is the number of lines in `unread_input`: every newline-terminated line counts as one, and trailing text without a final newline counts as one more line (`'c\nd\n'` and `'c\nd'` both give `'Input not consumed: 2 line(s) left.'`, `'\n'` gives `'Input not consumed: 1 line(s) left.'`).
10. With `strict_input=True`, when the invocation otherwise succeeded (`exit_code` 0, no exception) and `unread_input` is not empty, and the effective `catch_exceptions` is true, the result has `exception` set to a `click.testing.UnreadInputError`, `exit_code` `1`, and `exc_info` whose first two items are `click.testing.UnreadInputError` and that instance; `output`, `stdout`, `stderr`, `return_value`, `prompts` and `unread_input` keep their captured values.
11. With `strict_input=True`, leftover input and an effective `catch_exceptions` of false, `click.testing.CliRunner.invoke` raises the `click.testing.UnreadInputError` instead of returning, after the runner's isolation has been fully restored (the real `sys.stdin`, `sys.stdout` and `sys.stderr` are back in place).
12. On conflict the original outcome wins: with `strict_input=True`, when the command raised an exception or exited with a non-zero exit code, that exception and exit code are kept and no `click.testing.UnreadInputError` is created, even if input is left over. With `strict_input=True` and `unread_input == ''`, the result is the same as with `strict_input=False`.

## Examples

Prompts and answers are recorded in order, with the full prompt text.

```python
import click
from click.testing import CliRunner

@click.command()
def cli():
    name = click.prompt('Name', default='bob')
    if click.confirm('Continue?'):
        click.echo(f'Hi {name}')

result = CliRunner().invoke(cli, input='alice\ny\n')
print(result.prompts)
print(repr(result.unread_input))
```

Expected:

```
[('Name [bob]: ', 'alice'), ('Continue? [y/N]: ', 'y')]
''
```

Hidden answers are masked, including the confirmation read.

```python
@click.command()
@click.option('--password', prompt=True, hide_input=True, confirmation_prompt=True)
def cli(password):
    click.echo(len(password))

result = CliRunner().invoke(cli, input='s3cret\ns3cret\n')
print(result.prompts)
print(result.output.splitlines()[-1])
```

Expected:

```
[('Password: ', '***'), ('Repeat for confirmation: ', '***')]
6
```

Leftover input is reported, and strict_input turns it into an error.

```python
@click.command()
def cli():
    click.prompt('A')

runner = CliRunner()
result = runner.invoke(cli, input='a\nb\nc\n')
print(result.exit_code, repr(result.unread_input))
result = runner.invoke(cli, input='a\nb\nc\n', strict_input=True)
print(result.exit_code, type(result.exception).__name__, str(result.exception))
runner.invoke(cli, input='a\nb\nc\n', strict_input=True, catch_exceptions=False)
```

Expected:

```
0 'b\nc\n'
1 UnreadInputError Input not consumed: 2 line(s) left.
the last call raises click.testing.UnreadInputError('Input not consumed: 2 line(s) left.')
```

## Notes

- New public names: `click.testing.Result.prompts`, `click.testing.Result.unread_input`, `click.testing.UnreadInputError`.
- Do not change the behaviour of any existing feature. All existing tests must keep passing.
