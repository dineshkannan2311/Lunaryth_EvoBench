import pytest
import click
from click.testing import CliRunner


def test_help_groups_parameter_stored_and_default():
    """R1, R9: help_groups parameter is stored and defaults to None."""
    from click import Group
    g = Group(name='cli')
    assert g.help_groups is None
    g = Group(name='cli', help_groups={'A': ['x']})
    assert g.help_groups == {'A': ['x']}
    # modify after instantiation
    g.help_groups = {'B': ['y']}
    assert g.help_groups == {'B': ['y']}


def test_help_groups_none_flat_listing():
    """R2: When help_groups is None, flat listing is preserved."""
    from click import Group, Command
    runner = CliRunner()
    @click.group(help_groups=None)
    def cli():
        pass
    @cli.command()
    def init():
        'Initialize the database.'
    @cli.command()
    def migrate():
        'Run database migrations.'
    result = runner.invoke(cli, ['--help'])
    assert result.exit_code == 0
    assert 'Commands:' in result.output
    assert 'init' in result.output
    assert 'migrate' in result.output
    assert 'Initialize the database.' in result.output
    assert 'Run database migrations.' in result.output
    # No category headings
    assert 'Other commands' not in result.output


def test_help_groups_categorized_output():
    """R3, R4, R5, R11: Subcommands are grouped by category, uncategorized under 'Other commands'."""
    from click import Group, Command
    runner = CliRunner()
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
    result = runner.invoke(cli, ['--help'])
    assert result.exit_code == 0
    # Check order: Database, User, Other commands
    lines = result.output.splitlines()
    # Find indices
    db_idx = lines.index('Database:')
    user_idx = lines.index('User:')
    other_idx = lines.index('Other commands:')
    assert db_idx < user_idx < other_idx
    # Check entries
    assert 'init' in result.output
    assert 'migrate' in result.output
    assert 'create' in result.output
    assert 'delete' in result.output
    assert 'status' in result.output
    # Check that 'Commands:' heading is not present
    assert 'Commands:' not in result.output


def test_help_groups_empty_dict_all_other():
    """R10: Empty help_groups puts all commands under 'Other commands'."""
    from click import Group, Command
    runner = CliRunner()
    @click.group(help_groups={})
    def cli():
        pass
    @cli.command()
    def cmd1():
        'First command.'
    @cli.command()
    def cmd2():
        'Second command.'
    result = runner.invoke(cli, ['--help'])
    assert result.exit_code == 0
    assert 'Other commands:' in result.output
    assert 'cmd1' in result.output
    assert 'cmd2' in result.output
    # No other category headings
    assert 'Commands:' not in result.output


def test_help_groups_duplicate_command_in_multiple_categories():
    """R6: Command in multiple categories appears under each."""
    from click import Group, Command
    runner = CliRunner()
    @click.group(help_groups={'A': ['x'], 'B': ['x']})
    def cli():
        pass
    @cli.command()
    def x():
        'Command x.'
    result = runner.invoke(cli, ['--help'])
    assert result.exit_code == 0
    # Check that x appears under both A and B
    lines = result.output.splitlines()
    a_idx = lines.index('A:')
    b_idx = lines.index('B:')
    # After A:, next line should be x
    assert 'x' in lines[a_idx + 1]
    # After B:, next line should be x
    assert 'x' in lines[b_idx + 1]


def test_help_groups_unknown_command_ignored():
    """R7: Unknown command names in category lists are silently ignored."""
    from click import Group, Command
    runner = CliRunner()
    @click.group(help_groups={'A': ['known', 'unknown']})
    def cli():
        pass
    @cli.command()
    def known():
        'Known command.'
    result = runner.invoke(cli, ['--help'])
    assert result.exit_code == 0
    assert 'known' in result.output
    assert 'unknown' not in result.output
    # No error message


def test_help_groups_preserves_usage_and_options():
    """R8: Standard usage, description, options sections are unchanged."""
    from click import Group, Command
    runner = CliRunner()
    @click.group(help_groups={'A': ['cmd']})
    @click.option('--verbose', is_flag=True, help='Enable verbose mode.')
    def cli(verbose):
        'My CLI tool.'
    @cli.command()
    def cmd():
        'A command.'
    result = runner.invoke(cli, ['--help'])
    assert result.exit_code == 0
    assert 'Usage:' in result.output
    assert 'My CLI tool.' in result.output
    assert '--verbose' in result.output
    assert 'Enable verbose mode.' in result.output
    assert 'A:' in result.output
    assert 'cmd' in result.output


def test_help_groups_no_subcommands():
    """R13: Group with no subcommands has no subcommand section."""
    from click import Group, Command
    runner = CliRunner()
    @click.group(help_groups={'A': []})
    def cli():
        pass
    result = runner.invoke(cli, ['--help'])
    assert result.exit_code == 0
    assert 'Commands:' not in result.output
    assert 'Other commands:' not in result.output
    assert 'A:' not in result.output


def test_help_groups_does_not_affect_list_commands():
    """R12: help_groups does not affect list_commands."""
    from click import Group, Command, Context
    g = Group(name='cli', help_groups={'A': ['cmd1']})
    c1 = Command(name='cmd1')
    c2 = Command(name='cmd2')
    g.add_command(c1)
    g.add_command(c2)
    ctx = Context(g)
    cmds = g.list_commands(ctx)
    assert cmds == ['cmd1', 'cmd2']


def test_help_groups_does_not_affect_get_command():
    """R12: help_groups does not affect get_command."""
    from click import Group, Command, Context
    g = Group(name='cli', help_groups={'A': ['cmd1']})
    c1 = Command(name='cmd1')
    g.add_command(c1)
    ctx = Context(g)
    assert g.get_command(ctx, 'cmd1') is c1
    assert g.get_command(ctx, 'cmd2') is None


def test_help_groups_example_from_task():
    """R4, R5, R8, R11: Example from task: Group with help_groups specified."""
    from click import Group, Command
    runner = CliRunner()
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
    result = runner.invoke(cli, ['--help'])
    assert result.exit_code == 0
    expected = (
        "Usage: cli [OPTIONS] COMMAND [ARGS]...\n"
        "\n"
        "Options:\n"
        "  --help  Show this message and exit.\n"
        "\n"
        "Database:\n"
        "  init     Initialize the database.\n"
        "  migrate  Run database migrations.\n"
        "\n"
        "User:\n"
        "  create  Create a new user.\n"
        "  delete  Delete a user.\n"
        "\n"
        "Other commands:\n"
        "  status  Show status.\n"
    )
    assert result.output == expected


def test_help_groups_example_flat_listing():
    """R2: Example from task: Group without help_groups (explicit None, flat listing)."""
    from click import Group, Command
    runner = CliRunner()
    @click.group(help_groups=None)
    def cli():
        pass
    @cli.command()
    def init():
        'Initialize the database.'
    @cli.command()
    def migrate():
        'Run database migrations.'
    result = runner.invoke(cli, ['--help'])
    assert result.exit_code == 0
    expected = (
        "Usage: cli [OPTIONS] COMMAND [ARGS]...\n"
        "\n"
        "Options:\n"
        "  --help  Show this message and exit.\n"
        "\n"
        "Commands:\n"
        "  init     Initialize the database.\n"
        "  migrate  Run database migrations.\n"
    )
    assert result.output == expected


def test_help_groups_heading_has_trailing_colon_not_double():
    """R4: write_heading produces standard heading with trailing colon; do not add a colon to category names."""
    from click import Group, Command
    runner = CliRunner()
    @click.group(help_groups={'Alpha': ['a']})
    def cli():
        pass
    @cli.command()
    def a():
        'Command a.'
    result = runner.invoke(cli, ['--help'])
    assert result.exit_code == 0
    # Heading should include one trailing colon as produced by write_heading
    assert 'Alpha:' in result.output
    # Ensure no double colon appears
    assert 'Alpha::' not in result.output
    # Command entry present under heading
    assert 'a' in result.output


def test_help_groups_omits_empty_category():
    """R14: If a category has no matching subcommands, omit the category entirely (no heading, no empty section)."""
    from click import Group, Command
    runner = CliRunner()
    @click.group(help_groups={'Empty': ['ghost'], 'Real': ['cmd']})
    def cli():
        pass
    @cli.command()
    def cmd():
        'A real command.'
    result = runner.invoke(cli, ['--help'])
    assert result.exit_code == 0
    assert 'Real:' in result.output
    assert 'cmd' in result.output
    # Category with no matches should be omitted
    assert 'Empty:' not in result.output


def test_help_groups_default_single_subcommand_flat_listing():
    """R1, R2: Without help_groups, even a single subcommand is listed under the flat 'Commands' heading."""
    runner = CliRunner()

    @click.group()
    def cli():
        pass

    @cli.command()
    def cmd():
        'A command.'

    assert cli.help_groups is None
    result = runner.invoke(cli, ['--help'])
    assert result.exit_code == 0
    expected = (
        "Usage: cli [OPTIONS] COMMAND [ARGS]...\n"
        "\n"
        "Options:\n"
        "  --help  Show this message and exit.\n"
        "\n"
        "Commands:\n"
        "  cmd  A command.\n"
    )
    assert result.output == expected
    assert 'Other commands' not in result.output


def test_help_groups_default_differs_from_empty_dict():
    """R2, R10: Default (None) gives the flat 'Commands' list; {} gives 'Other commands'."""
    runner = CliRunner()

    @click.group()
    def cli1():
        pass

    @cli1.command()
    def cmd():
        'A command.'

    @click.group(help_groups={})
    def cli2():
        pass

    @cli2.command(name='cmd')
    def cmd2():
        'A command.'

    res1 = runner.invoke(cli1, ['--help'])
    res2 = runner.invoke(cli2, ['--help'])
    assert res1.exit_code == 0 and res2.exit_code == 0
    lines1 = res1.output.splitlines()
    lines2 = res2.output.splitlines()
    assert 'Commands:' in lines1
    assert 'Other commands:' not in lines1
    assert 'Other commands:' in lines2
    assert 'Commands:' not in lines2


def test_help_groups_categories_follow_dict_order_not_alphabetical():
    """R4: Categories appear in dictionary order, not sorted alphabetically."""
    runner = CliRunner()

    @click.group(help_groups={'Zeta': ['zebra'], 'Alpha': ['alpha']})
    def cli():
        pass

    @cli.command()
    def zebra():
        'Zebra command.'

    @cli.command()
    def alpha():
        'Alpha command.'

    result = runner.invoke(cli, ['--help'])
    assert result.exit_code == 0
    lines = result.output.splitlines()
    z_idx = lines.index('Zeta:')
    a_idx = lines.index('Alpha:')
    assert z_idx < a_idx
    assert lines[z_idx + 1].split() == ['zebra', 'Zebra', 'command.']
    assert lines[a_idx + 1].split() == ['alpha', 'Alpha', 'command.']


def test_help_groups_category_order_preserved_three_categories():
    """R4: Insertion order of three categories is kept in the help output."""
    runner = CliRunner()
    groups = {}
    groups['Second'] = ['b']
    groups['First'] = ['a']
    groups['Middle'] = ['c']

    @click.group(help_groups=groups)
    def cli():
        pass

    @cli.command()
    def a():
        'A.'

    @cli.command()
    def b():
        'B.'

    @cli.command()
    def c():
        'C.'

    result = runner.invoke(cli, ['--help'])
    assert result.exit_code == 0
    headings = [
        line for line in result.output.splitlines()
        if line in ('Second:', 'First:', 'Middle:')
    ]
    assert headings == ['Second:', 'First:', 'Middle:']


def test_help_groups_modified_after_instantiation_changes_help():
    """R9: Changing the help_groups attribute after instantiation changes the help output."""
    runner = CliRunner()

    @click.group(help_groups={'Old': ['x']})
    def cli():
        pass

    @cli.command()
    def x():
        'Command x.'

    @cli.command()
    def y():
        'Command y.'

    cli.help_groups = {'New': ['y']}
    result = runner.invoke(cli, ['--help'])
    assert result.exit_code == 0
    lines = result.output.splitlines()
    assert 'Old:' not in lines
    new_idx = lines.index('New:')
    other_idx = lines.index('Other commands:')
    assert new_idx < other_idx
    assert lines[new_idx + 1].split() == ['y', 'Command', 'y.']
    assert lines[other_idx + 1].split() == ['x', 'Command', 'x.']


def test_help_groups_set_after_instantiation_from_none():
    """R9: Setting help_groups on a group created without it switches to the categorized output."""
    runner = CliRunner()

    @click.group()
    def cli():
        pass

    @cli.command()
    def x():
        'Command x.'

    cli.help_groups = {'Cat': ['x']}
    result = runner.invoke(cli, ['--help'])
    assert result.exit_code == 0
    lines = result.output.splitlines()
    assert 'Commands:' not in lines
    cat_idx = lines.index('Cat:')
    assert lines[cat_idx + 1].split() == ['x', 'Command', 'x.']


def test_help_groups_entry_format_matches_flat_listing_for_long_help():
    """R11: Category entries use the same format as the flat listing, including how long help is shortened."""
    runner = CliRunner()
    medium = (
        "Synchronise every configured remote mirror with local state now"
    )
    long = (
        "Rebuild the complete search index for every registered project "
        "and then compact the underlying storage files to reclaim space "
        "on the disk drive."
    )

    def make(group):
        @group.command(name='sync', help=medium)
        def sync():
            pass

        @group.command(name='reindex', help=long)
        def reindex():
            pass

    @click.group(context_settings={'terminal_width': 80})
    def flat():
        pass

    make(flat)

    @click.group(
        help_groups={'Maintenance': ['sync', 'reindex']},
        context_settings={'terminal_width': 80},
    )
    def grouped():
        pass

    make(grouped)

    flat_res = runner.invoke(flat, ['--help'])
    grouped_res = runner.invoke(grouped, ['--help'])
    assert flat_res.exit_code == 0 and grouped_res.exit_code == 0
    flat_lines = flat_res.output.splitlines()
    grouped_lines = grouped_res.output.splitlines()
    f_idx = flat_lines.index('Commands:')
    g_idx = grouped_lines.index('Maintenance:')
    flat_entries = flat_lines[f_idx + 1:f_idx + 3]
    grouped_entries = grouped_lines[g_idx + 1:g_idx + 3]
    # sanity: the flat listing shows the medium help in full
    assert any(medium in line for line in flat_entries)
    assert sorted(grouped_entries) == sorted(flat_entries)


def test_help_groups_does_not_reorder_list_commands():
    """R12: list_commands stays sorted and ignores the category order of help_groups."""
    from click import Group, Command, Context

    g = Group(name='cli', help_groups={'Last': ['zeta'], 'First': ['alpha']})
    for name in ('zeta', 'mid', 'alpha'):
        g.add_command(Command(name=name))
    ctx = Context(g)
    assert g.list_commands(ctx) == ['alpha', 'mid', 'zeta']
    assert g.help_groups == {'Last': ['zeta'], 'First': ['alpha']}
