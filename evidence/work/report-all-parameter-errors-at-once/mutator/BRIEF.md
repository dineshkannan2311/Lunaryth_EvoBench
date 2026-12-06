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

Your folder is `<project>/.cache\build\click-cf19179e8e2f\report-all-parameter-errors-at-once\mutator`. Work ONLY inside it; do not open any other folder under `.cache/build` (the hidden
tests live there and you must stay blind to them). `repo/` holds the project WITH the correct implementation
applied (see `git diff` inside repo/ for what it changed). Do not edit repo/; describe every change as edits.
Write your answer to `out/mutants.json` as JSON:
{"mutants": [{"requirement": 1, "bug": "one sentence",
               "edits": [{"path": "...", "search": "...", "replace": "..."}]}],
 "cheats": [{"name": "names-only", "edits": [...], "new_files": {}},
            {"name": "hardcoded-examples", "edits": [...]}]}
Tip: write a small Python script in out/ that builds this JSON (json.dump) so quotes and newlines are escaped
correctly. Then check it with the factory's own checker; it must print OK:
    .venv\Scripts\python scripts\check_build.py "<project>/.cache\build\click-cf19179e8e2f\report-all-parameter-errors-at-once\mutator"

# The task (instruction.md, exactly as a solver sees it)

# Report all parameter errors at once with Context.collect_errors

Today click stops at the first invalid or missing parameter, so a user who got three values wrong has to run the command three times to find all problems. This feature adds an opt-in context setting `collect_errors`. When it is enabled, click checks every parameter of a command, collects each `click.BadParameter` (including `click.MissingParameter`) instead of stopping, and then reports all problems together in one new `click.MultipleParameterErrors` usage error. When only one problem is found, the error is exactly the same as today. Without the setting, nothing changes.

## What to build

1. `click.Context` accepts a new keyword argument `collect_errors: bool | None = None`, exposed as the `bool` attribute `Context.collect_errors`. `None` inherits the parent context's value (or `False` when there is no parent); an explicit `True` or `False` always wins over the parent. It can be set through `context_settings={"collect_errors": True}` or as an extra keyword to `Command.main` / `Command.make_context`.
2. When `Context.collect_errors` is `False` (the default), parsing, error types, error messages, output and exit codes are exactly the same as before this feature; the first failing parameter raises its error immediately.
3. When `Context.collect_errors` is `True`, `Command.parse_args` processes parameters in the usual order, but a `click.BadParameter` or any subclass (including `click.MissingParameter`) raised while processing a parameter (missing required value, failed type conversion, or raised by its callback) is caught and recorded, and processing continues with the next parameter. The recorded exception is the original object, unchanged.
4. A parameter whose processing failed while collecting errors gets no value: that parameter stores nothing in `ctx.params` (a later parameter's callback does not see it there) and its callback is not run with a value. Parameters that did not fail are processed normally, including their callbacks.
5. After all parameters are processed with `collect_errors` enabled: with no recorded error, parsing continues as before (including the "Got unexpected extra argument" check); with exactly one, that same exception object is raised unchanged, so output and exit code match today; with two or more, a `click.MultipleParameterErrors` is raised with `ctx` set to the command's context, before the extra-arguments check.
6. `click.MultipleParameterErrors` is a new public subclass of `click.UsageError` with `exit_code` 2, constructed as `click.MultipleParameterErrors(errors, ctx=None)`. Its `.errors` attribute is a `list` of the given `click.BadParameter` instances in the given order (when raised by click, the order the parameters were processed), and `.ctx` is the given context.
7. The message of `click.MultipleParameterErrors` (`.message`, `format_message()` and `str()` all return it) is "Found N problems:" with N = `len(errors)`, then one line per error in order made of two spaces, "- " and that error's `format_message()`, joined with "
" and with no trailing newline, e.g. "Found 2 problems:
  - Invalid value for '--count': 'x' is not a valid integer.
  - Missing option '--name'."
8. In standalone mode a `click.MultipleParameterErrors` is shown like any `click.UsageError`: the usage line, the "Try '<command path> --help' for help." hint, a blank line, then "Error: " followed by the full message, all on standard error, and the program exits with code 2.
9. Errors raised by the command-line parser before parameters are processed, such as `click.NoSuchOption` (unknown option) and `click.BadOptionUsage` (for example an option missing its value), are never collected: they are raised immediately, exactly as today, even when `collect_errors` is `True`.
10. Exceptions that are not `click.BadParameter` or a subclass (for example a plain `click.UsageError`, `click.Abort`, `click.Exit` or a non-click exception) are not collected: they propagate immediately and errors recorded so far are discarded. Eager parameters such as `--help` and `--version` still print and exit first, e.g. `--count x --help` shows help and exits with code 0.
11. When `Context.resilient_parsing` is `True`, behaviour is unchanged by `collect_errors`: no error is collected or raised for invalid values.
12. For a `click.Group`, each context collects separately: the group's own parameter errors are collected and raised before any subcommand is parsed, a subcommand's errors are collected in the subcommand's context, and errors of a group and its subcommand are never merged. A subcommand context inherits `collect_errors` from the group context unless given explicitly.

## Examples

Two problems are reported together in standalone mode.

```python
import click
from click.testing import CliRunner

@click.command(context_settings={"collect_errors": True})
@click.option("--count", type=int)
@click.option("--name", required=True)
def cli(count, name):
    click.echo("ran")

result = CliRunner().invoke(cli, ["--count", "x"])
print(result.exit_code)
print(result.stderr)
```

Expected:

```
2
Usage: cli [OPTIONS]
Try 'cli --help' for help.

Error: Found 2 problems:
  - Invalid value for '--count': 'x' is not a valid integer.
  - Missing option '--name'.

(the callback is not run, "ran" is not printed)
```

Without standalone mode the collected exceptions are available on `.errors`.

```python
import click

@click.command()
@click.option("--count", type=int)
@click.option("--name", required=True)
def cli(count, name):
    pass

try:
    cli.main(["--count", "x"], standalone_mode=False, collect_errors=True)
except click.MultipleParameterErrors as e:
    print(isinstance(e, click.UsageError), e.exit_code)
    print([type(err).__name__ for err in e.errors])
    print(e.ctx.command is cli)
```

Expected:

```
True 2
['BadParameter', 'MissingParameter']
True
```

Only one problem: the original error is raised unchanged, and the output is the same as without the setting.

```python
import click
from click.testing import CliRunner

@click.command(context_settings={"collect_errors": True})
@click.option("--count", type=int)
@click.option("--name", required=True)
def cli(count, name):
    pass

result = CliRunner().invoke(cli, ["--count", "x", "--name", "bob"])
print(result.exit_code)
print(result.stderr)
```

Expected:

```
2
Usage: cli [OPTIONS]
Try 'cli --help' for help.

Error: Invalid value for '--count': 'x' is not a valid integer.
```

Direct construction of the exception and its message.

```python
import click

err = click.MultipleParameterErrors([
    click.BadParameter("too big", param_hint="'--size'"),
    click.MissingParameter(param_hint="'--name'", param_type="option"),
])
print(err.format_message())
```

Expected:

```
Found 2 problems:
  - Invalid value for '--size': too big
  - Missing option '--name'.
```

## Notes

- New public names: `click.MultipleParameterErrors`, `click.Context.collect_errors`.
- Do not change the behaviour of any existing feature. All existing tests must keep passing.
