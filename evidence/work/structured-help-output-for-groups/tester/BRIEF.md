You are a senior test engineer for the open-source project click (pallets/click, pinned commit 08b803cf32ceb2ae6a772c62d5da42757a897d44).
Write the hidden tests of a benchmark task. A solver will implement the feature from the task text alone;
your tests decide whether the solver got it right. Nobody has implemented the feature yet: you do NOT get
an answer key and must not write one.

# Rules for the tests (file `test_task_feature.py`, pytest)

- Test only what the task text states. Every assertion must follow from a numbered requirement or an example.
  Never test an implementation detail (private helpers, internal structure, exact repr of internals).
- Traceability: the docstring of EVERY test function starts with the numbers of the requirements it checks,
  e.g. `"""R3, R5: a relative value is resolved against the base."""`. The task has requirements R1 to R13.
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



# The task (instruction.md, exactly as a solver will see it)

# Structured Help Output for Groups

Add a `help_groups` parameter to `click.group` that accepts a dictionary mapping category names to lists of command names. In the help output, subcommands are listed under their category headings, with uncategorized commands shown under 'Other commands'. The formatting uses the existing `HelpFormatter` methods: `write_heading` for category names and `write_dl` for the command list. If `help_groups` is not provided, the current flat listing is preserved. The order of categories follows the dictionary order.

## What to build

1. `click.Group` accepts a new keyword argument `help_groups` of type `dict[str, list[str]] | None`, defaulting to `None`.
2. When `help_groups` is `None`, the help output for a group lists all subcommands in a single flat list using `write_dl`, exactly as in the current behaviour.
3. When `help_groups` is provided, the help output groups subcommands by category. Each key in the dictionary is a category name, and the corresponding value is a list of command names that belong to that category.
4. Categories are displayed in the order they appear in the dictionary. For each category, a heading is written using `write_heading(category_name)`, followed by a definition list of the commands in that category using `write_dl`.
5. Any subcommand that is not listed in any category is displayed under a heading 'Other commands', which appears after all specified categories. If no subcommands are uncategorized, the 'Other commands' heading is omitted.
6. If a command name appears in multiple categories, it is listed under each category where it appears.
7. If a category list contains a command name that is not a registered subcommand of the group, that name is silently ignored.
8. The help output for a group with `help_groups` still includes the standard usage line, description, and options sections; only the subcommand listing section is changed.
9. The `help_groups` parameter is stored as an attribute on the `click.Group` instance and can be accessed and modified after instantiation.
10. When `help_groups` is provided but empty (`{}`), all subcommands are listed under 'Other commands'.
11. The formatting of each command entry within a category uses the same format as the flat listing (i.e., the command name and its short help, if available).
12. The `help_groups` parameter does not affect the behaviour of `list_commands` or `get_command`; it only changes the help output.
13. If a group has no subcommands, the help output does not include any subcommand section, regardless of `help_groups`.

## Examples

Group with help_groups specified

```python
import click
from click.testing import CliRunner

@click.group(help_groups={'Database': ['init', 'migrate'], 'User': ['create', 'delete']})
def cli():
    pass

@cli.command()
def init():
    'Initialize the database.'

@cli.command()
def migrate():
    'Run database migrations.'

@cli.command()
def create():
    'Create a new user.'

@cli.command()
def delete():
    'Delete a user.'

@cli.command()
def status():
    'Show status.'

runner = CliRunner()
result = runner.invoke(cli, ['--help'])
print(result.output)
```

Expected:

```
Usage: cli [OPTIONS] COMMAND [ARGS]...

Options:
  --help  Show this message and exit.

Database:
  init     Initialize the database.
  migrate  Run database migrations.

User:
  create  Create a new user.
  delete  Delete a user.

Other commands:
  status  Show status.
```

Group without help_groups (default flat listing)

```python
import click
from click.testing import CliRunner

@click.group()
def cli():
    pass

@cli.command()
def init():
    'Initialize the database.'

@cli.command()
def migrate():
    'Run database migrations.'

runner = CliRunner()
result = runner.invoke(cli, ['--help'])
print(result.output)
```

Expected:

```
Usage: cli [OPTIONS] COMMAND [ARGS]...

Options:
  --help  Show this message and exit.

Commands:
  init     Initialize the database.
  migrate  Run database migrations.
```

## Notes

- New public names: `click.Group.help_groups`.
- Do not change the behaviour of any existing feature. All existing tests must keep passing.
