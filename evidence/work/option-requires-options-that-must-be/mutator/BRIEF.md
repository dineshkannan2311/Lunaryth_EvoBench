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

Your folder is `<project>/.cache\build\click-cf19179e8e2f\option-requires-options-that-must-be\mutator`. Work ONLY inside it; do not open any other folder under `.cache/build` (the hidden
tests live there and you must stay blind to them). `repo/` holds the project WITH the correct implementation
applied (see `git diff` inside repo/ for what it changed). Do not edit repo/; describe every change as edits.
Write your answer to `out/mutants.json` as JSON:
{"mutants": [{"requirement": 1, "bug": "one sentence",
               "edits": [{"path": "...", "search": "...", "replace": "..."}]}],
 "cheats": [{"name": "names-only", "edits": [...], "new_files": {}},
            {"name": "hardcoded-examples", "edits": [...]}]}
Tip: write a small Python script in out/ that builds this JSON (json.dump) so quotes and newlines are escaped
correctly. Then check it with the factory's own checker; it must print OK:
    .venv\Scripts\python scripts\check_build.py "<project>/.cache\build\click-cf19179e8e2f\option-requires-options-that-must-be\mutator"

# The task (instruction.md, exactly as a solver sees it)

# Option.requires: options that must be given together

Some options only make sense together with another parameter, for example `--key` needs `--cert`. Today every command has to write its own callback to check this, and each one words the error differently. This feature adds a `requires` keyword argument to `click.Option` (and therefore to `click.option`). It names other parameters of the same command that must also be supplied whenever the option is explicitly given. If one is missing, Click reports a standard usage error. When `requires` is not used, behaviour is exactly the same as today.

## What to build

1. `click.Option` and `click.option` accept a new keyword argument `requires` (default `None`): a string or sequence of strings naming other parameters (options or arguments) of the same command by `Parameter.name`. It is stored as the tuple `Option.requires`: "cert" gives `("cert",)`, `["cert", "ca"]` gives `("cert", "ca")`, `None` or empty gives `()`. `click.Argument` does not accept it.
2. When an option is declared with its own name in `requires`, for example `click.Option(["--key"], requires="key")`, the constructor raises `ValueError` with exactly the message "An option cannot require itself." This happens when the option is created, before any command line is parsed.
3. When a command is parsed (`Command.make_context`, `Command.main`, `CliRunner.invoke`), each name in an option's `requires` must match a parameter `name` of that command, else `TypeError` "Option '<opt>' requires unknown parameter '<name>'." is raised (e.g. "Option '--key' requires unknown parameter 'nope'."), on every parse, even if the option is not given or `ctx.resilient_parsing` is true; it is not turned into a usage error.
4. In the messages, an option is named by its first declared option string (the first entry of `Option.opts`, e.g. '--key' for `click.option("--key", "-k")`, and '--verbose' for a boolean flag declared as "--verbose/--quiet"). An argument is named by `Parameter.human_readable_name` (its metavar, e.g. 'CERT' for `click.argument("cert")`). The names are always wrapped in single quotes.
5. The check only applies to an option that was explicitly supplied, meaning `Context.get_parameter_source` returns `ParameterSource.COMMANDLINE`, `ParameterSource.ENVIRONMENT` or `ParameterSource.PROMPT` for it. This includes a boolean flag given by its secondary (off) switch, such as `--quiet` for "--verbose/--quiet". If the option's source is `ParameterSource.DEFAULT_MAP`, `ParameterSource.DEFAULT` or `None`, nothing is checked, even if its default value is not `None`.
6. A required parameter counts as present when its source is `ParameterSource.COMMANDLINE`, `ParameterSource.ENVIRONMENT`, `ParameterSource.PROMPT` or `ParameterSource.DEFAULT_MAP`. It counts as missing when its source is `ParameterSource.DEFAULT` or `None`. Only the source matters, not the value: `--cert ''` on the command line satisfies the requirement, and a `--cert` whose value comes only from its `default=` does not.
7. If an explicitly supplied option has a missing required parameter, Click raises `click.UsageError` (exit code 2 in standalone mode) with exactly the message "Option '<opt>' requires '<other>'.", for example "Option '--key' requires '--cert'." The error is attached to the current context, so the usual usage line and help hint are printed before "Error: ...".
8. Only one error is reported. Options are checked in the order of the command's `Command.params` (declaration order). For the first option that fails, the reported name is its first missing required parameter, also in `Command.params` order and not in the order the names are written in `requires`. For example, with `--a` declared before `--b` and `click.option("--x", requires=["b", "a"])`, giving only `--x` reports "Option '--x' requires '--a'."
9. The requires check runs after all parameters are processed (conversion, callbacks, prompts, existing missing-parameter checks) and before the callback, so `click.MissingParameter`/`click.BadParameter` errors win and eager `--help`/`--version` exit first. A `click.Group` checks its own options when its context is made, before resolving any subcommand.
10. When `ctx.resilient_parsing` is true (for example during shell completion), the `UsageError` check is skipped and no error is raised for missing required parameters.
11. `Option.to_info_dict()` (and so `Command.to_info_dict` and `Context.to_info_dict`) adds a key "requires" holding a list of the names in `Option.requires`, in order, ONLY when `requires` is non-empty. An option with `requires` of `None` or empty returns exactly the same dict as today, with no "requires" key. `click.Argument.to_info_dict()` never gets this key.
12. When `requires` is not given (or is empty) on every option of a command, all existing behaviour is byte-for-byte unchanged: help and usage output, error messages and exit codes, `to_info_dict` output, parsing results, processing order, parameter sources and return values. `requires` never changes any help text, and it never makes a parameter required on its own.

## Examples

An option given on the command line without the parameter it requires produces a usage error.

```python
import click
from click.testing import CliRunner

@click.command()
@click.option("--key", requires="cert")
@click.option("--cert")
def cli(key, cert):
    click.echo(f"{key} {cert}")

result = CliRunner().invoke(cli, ["--key", "k"])
print(result.exit_code)
print(result.output)
```

Expected:

```
2
Usage: cli [OPTIONS]
Try 'cli --help' for help.

Error: Option '--key' requires '--cert'.
```

Giving both options, giving neither, or relying only on the default of --key all run the command normally.

```python
import click
from click.testing import CliRunner

@click.command()
@click.option("--key", default="dk", requires="cert")
@click.option("--cert")
def cli(key, cert):
    click.echo(f"{key} {cert}")

runner = CliRunner()
print(runner.invoke(cli, ["--key", "k", "--cert", "c"]).output, end="")
print(runner.invoke(cli, []).output, end="")
print(runner.invoke(cli, ["--cert", "c"]).output, end="")
```

Expected:

```
k c
dk None
dk c
```

Requiring a name that is not a parameter of the command raises TypeError when the command is parsed, and requiring itself raises ValueError at declaration.

```python
import click

@click.command()
@click.option("--key", requires="nope")
def cli(key):
    pass

try:
    cli.make_context("cli", [])
except TypeError as e:
    print(e)

try:
    click.Option(["--key"], requires="key")
except ValueError as e:
    print(e)
```

Expected:

```
Option '--key' requires unknown parameter 'nope'.
An option cannot require itself.
```

The attribute is normalised to a tuple. The info dict gets a "requires" key only when requires is non-empty.

```python
import click

opt = click.Option(["--key"], requires="cert")
print(opt.requires)
print(opt.to_info_dict()["requires"])
plain = click.Option(["--plain"])
print(plain.requires)
print("requires" in plain.to_info_dict())
```

Expected:

```
('cert',)
['cert']
()
False
```

## Notes

- New public names: `click.Option.requires`.
- Do not change the behaviour of any existing feature. All existing tests must keep passing.
