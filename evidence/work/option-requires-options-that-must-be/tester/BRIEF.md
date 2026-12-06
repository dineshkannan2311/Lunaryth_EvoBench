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

Your folder is `<project>/.cache\build\click-cf19179e8e2f\option-requires-options-that-must-be\tester`. Work ONLY inside it and do not open any other folder under `.cache/build`.
`repo/` holds the UNCHANGED project at the pinned commit: read it for the public API and the style of the
existing tests, but do not edit it. Write your three files into `out/`:
`out/test_task_feature.py`, `out/probes.py`, `out/ambiguities.json`.

Run your tests against the unchanged project in Docker (from the factory folder `<project>/`):
    .venv\Scripts\python scripts\sandbox_run.py "<project>/.cache\build\click-cf19179e8e2f\option-requires-options-that-must-be\tester" --feature
Every test must FAIL there (the feature does not exist yet) and none may ERROR for another reason
(a typo, a bad fixture). Then check your work with the factory's own checker; it must print OK:
    .venv\Scripts\python scripts\check_build.py "<project>/.cache\build\click-cf19179e8e2f\option-requires-options-that-must-be\tester"

# The task (instruction.md, exactly as a solver will see it)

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
