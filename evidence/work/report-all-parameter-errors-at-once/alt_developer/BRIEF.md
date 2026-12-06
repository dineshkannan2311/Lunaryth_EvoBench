You are a senior maintainer of the open-source project click (pallets/click, pinned commit cf19179e8e2fd54c601378cec9e0d21bb12b6fb1).
Implement the feature described in the task below. Your code becomes the answer key of a benchmark task,
so it must follow the task text exactly and must not change anything else.

# Your route

Route B (standalone): put ALL new logic in ONE new private module-level function (outside any class, not a method), written from scratch from the task text, and call it from as few places in the existing code as the task allows (one where possible). Add no new methods beyond the public names the task requires. Do not copy the structure of the nearby code. Keep the rest of the existing code as it is.

Strict: an earlier independent attempt on this task was rejected because it was too similar to another answer key. Avoid the most obvious names and structure; choose your own naming and your own order of steps, while still following the task text exactly.

# Rules

- Follow the task text exactly: names, signatures, defaults, messages, return values, order of checks.
- Keep every existing behaviour unchanged. All of the project's existing tests must keep passing.
- Change only source files under `src/`. Do not create or edit any test file, documentation,
  configuration or packaging file.
- Do not add new third-party dependencies. Match the style of the surrounding code (type hints, docstrings).
- You do NOT get the hidden tests and must not try to find or guess them. Work from the task text only.
- If the task text is unclear on some point, choose the most natural reading and say which in your approach note.

# How to work (workspace mode)

Your folder is `<project>/.cache\build\click-cf19179e8e2f\report-all-parameter-errors-at-once\alt_developer`. Work ONLY inside it and do not open any other folder under `.cache/build`.
`repo/` is your private copy of the project at the pinned commit: edit files under `repo/src/` directly.
Run the project's existing tests in Docker against your change (from the factory folder `<project>/`):
    .venv\Scripts\python scripts\sandbox_run.py "<project>/.cache\build\click-cf19179e8e2f\report-all-parameter-errors-at-once\alt_developer" --existing tests/test_types.py   (one or more test files)
    .venv\Scripts\python scripts\sandbox_run.py "<project>/.cache\build\click-cf19179e8e2f\report-all-parameter-errors-at-once\alt_developer" --existing                      (the whole suite, ~2 minutes)
Try your feature by hand with a small script run the same way:
    .venv\Scripts\python scripts\sandbox_run.py "<project>/.cache\build\click-cf19179e8e2f\report-all-parameter-errors-at-once\alt_developer" --script out/try.py   (your own script in out/; prints its output)
When finished, write a short note (3 to 8 lines) on your approach to `out/approach.md`, then check your
work with the factory's own checker; it must print OK:
    .venv\Scripts\python scripts\check_build.py "<project>/.cache\build\click-cf19179e8e2f\report-all-parameter-errors-at-once\alt_developer"

# The task (instruction.md, exactly as a solver will see it)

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
