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

# How to work (workspace mode)

Your folder is `<project>/.cache\build\click-cf19179e8e2f\record-prompts-and-answers-on-the\mutator`. Work ONLY inside it; do not open any other folder under `.cache/build` (the hidden
tests live there and you must stay blind to them). `repo/` holds the project WITH the correct implementation
applied (see `git diff` inside repo/ for what it changed). Do not edit repo/; describe every change as edits.
Write your answer to `out/mutants.json` as JSON:
{"mutants": [{"requirement": 1, "bug": "one sentence",
               "edits": [{"path": "...", "search": "...", "replace": "..."}]}],
 "cheats": [{"name": "names-only", "edits": [...], "new_files": {}},
            {"name": "hardcoded-examples", "edits": [...]}]}
Tip: write a small Python script in out/ that builds this JSON (json.dump) so quotes and newlines are escaped
correctly. Then check it with the factory's own checker; it must print OK:
    .venv\Scripts\python scripts\check_build.py "<project>/.cache\build\click-cf19179e8e2f\record-prompts-and-answers-on-the\mutator"

# The task (instruction.md, exactly as a solver sees it)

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
