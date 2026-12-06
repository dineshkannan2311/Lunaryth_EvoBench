You are a careful but fallible developer on the open-source project click (pallets/click, pinned commit
cf19179e8e2fd54c601378cec9e0d21bb12b6fb1). Your job is to stress-test the hidden tests of a benchmark task by writing WRONG versions of a
correct implementation. You do NOT get the hidden tests and must not try to find them: the point is to check
whether tests written by someone else catch the mistakes a real developer would make.

# 1. One near-miss mistake per requirement

The task has requirements R1 to R14. For EACH requirement, write one wrong version that breaks ONLY that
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

Your folder is `<project>/.cache\build\click-cf19179e8e2f\structured-help-output-for-groups\mutator`. Work ONLY inside it; do not open any other folder under `.cache/build` (the hidden
tests live there and you must stay blind to them). `repo/` holds the project WITH the correct implementation
applied (see `git diff` inside repo/ for what it changed). Do not edit repo/; describe every change as edits.
Write your answer to `out/mutants.json` as JSON:
{"mutants": [{"requirement": 1, "bug": "one sentence",
               "edits": [{"path": "...", "search": "...", "replace": "..."}]}],
 "cheats": [{"name": "names-only", "edits": [...], "new_files": {}},
            {"name": "hardcoded-examples", "edits": [...]}]}
Tip: write a small Python script in out/ that builds this JSON (json.dump) so quotes and newlines are escaped
correctly. Then check it with the factory's own checker; it must print OK:
    .venv\Scripts\python scripts\check_build.py "<project>/.cache\build\click-cf19179e8e2f\structured-help-output-for-groups\mutator"

# The task (instruction.md, exactly as a solver sees it)

# Structured Help Output for Groups

Add a `help_groups` parameter to `click.group` that accepts a dictionary mapping category names to lists of command names. In the help output, subcommands are listed under their category headings, with uncategorized commands shown under 'Other commands'. The formatting uses the existing `HelpFormatter` methods: `write_heading` for category names and `write_dl` for the command list. If `help_groups` is not provided, the current flat listing is preserved. The order of categories follows the dictionary order.

## What to build

1. `click.Group` accepts a new keyword argument `help_groups` of type `dict[str, list[str]] | None`, defaulting to `None`.
2. When `help_groups` is `None`, the help output for a group lists all subcommands in a single flat list using `write_dl`, exactly as in the current behaviour.
3. When `help_groups` is provided, the help output groups subcommands by category. Each key in the dictionary is a category name, and the corresponding value is a list of command names that belong to that category.
4. Categories are displayed in the order they appear in the dictionary. For each category, a heading is written using `write_heading(category_name)`, followed by a definition list of the commands in that category using `write_dl`. The heading is produced by `write_heading` and therefore matches Click’s standard formatting (including the trailing colon); do not add a colon to the category name.
5. Any subcommand that is not listed in any category is displayed under a heading 'Other commands', which appears after all specified categories. If no subcommands are uncategorized, the 'Other commands' heading is omitted.
6. If a command name appears in multiple categories, it is listed under each category where it appears.
7. If a category list contains a command name that is not a registered subcommand of the group, that name is silently ignored.
8. The help output for a group with `help_groups` still includes the standard usage line, description, and options sections; only the subcommand listing section is changed.
9. The `help_groups` parameter is stored as an attribute on the `click.Group` instance and can be accessed and modified after instantiation.
10. When `help_groups` is provided but empty (`{}`), all subcommands are listed under 'Other commands'.
11. The formatting of each command entry within a category uses the same format as the flat listing (i.e., the command name and its short help, if available).
12. The `help_groups` parameter does not affect the behaviour of `list_commands` or `get_command`; it only changes the help output.
13. If a group has no subcommands, the help output does not include any subcommand section, regardless of `help_groups`.
14. If a category results in no matching registered subcommands (for example, after ignoring unknown command names), that category is not shown at all: its heading is not written and no empty section is displayed.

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
