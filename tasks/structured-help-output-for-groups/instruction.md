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
