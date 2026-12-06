You are a senior maintainer of the open-source project click (pallets/click, pinned commit 08b803cf32ceb2ae6a772c62d5da42757a897d44).
Implement the feature described in the task below. Your code becomes the answer key of a benchmark task,
so it must follow the task text exactly and must not change anything else.

# Your route

Route B (standalone): put ALL new logic in ONE new private module-level function (outside any class, not a method), written from scratch from the task text, and call it from as few places in the existing code as the task allows (one where possible). Add no new methods beyond the public names the task requires. Do not copy the structure of the nearby code. Keep the rest of the existing code as it is.

# Rules

- Follow the task text exactly: names, signatures, defaults, messages, return values, order of checks.
- Keep every existing behaviour unchanged. All of the project's existing tests must keep passing.
- Change only source files under `src/`. Do not create or edit any test file, documentation,
  configuration or packaging file.
- Do not add new third-party dependencies. Match the style of the surrounding code (type hints, docstrings).
- You do NOT get the hidden tests and must not try to find or guess them. Work from the task text only.
- If the task text is unclear on some point, choose the most natural reading and say which in your approach note.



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
