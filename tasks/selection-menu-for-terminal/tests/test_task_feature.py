import pytest
import click
from click.testing import CliRunner


def test_selection_example_enter_selects_default():
    """R2, R3, R4, R5, R6: Example: Enter selects the default."""
    from click import selection

    @click.command()
    def cli():
        fruit = selection(['apple', 'banana', 'cherry'], prompt='Pick a fruit', default=2)
        click.echo(f'You selected: {fruit}')

    result = CliRunner().invoke(cli, input='\n')
    assert result.exit_code == 0
    assert result.output == (
        '1. apple\n'
        '2. banana\n'
        '3. cherry\n'
        'Pick a fruit [2]: \n'
        'You selected: banana\n'
    )


def test_selection_example_out_of_range_then_valid():
    """R3, R5, R7: Example: A number out of range, then a valid number."""
    from click import selection

    @click.command()
    def cli():
        color = selection(['red', 'green', 'blue'], prompt='Choose a color')
        click.echo(f'You selected: {color}')

    result = CliRunner().invoke(cli, input='4\n2\n')
    assert result.exit_code == 0
    assert result.output == (
        '1. red\n'
        '2. green\n'
        '3. blue\n'
        'Choose a color: 4\n'
        'Error: Please enter a number between 1 and 3.\n'
        'Choose a color: 2\n'
        'You selected: green\n'
    )


def test_selection_example_string_default_choices_hidden():
    """R2, R4, R5, R6, R7: Example: A string default, choices hidden."""
    from click import selection

    @click.command()
    def cli():
        pet = selection(['dog', 'cat'], prompt='Pet', default='cat', show_choices=False)
        click.echo(f'You selected: {pet}')

    result = CliRunner().invoke(cli, input='x\n\n')
    assert result.exit_code == 0
    assert result.output == (
        'Pet [cat]: x\n'
        'Error: Please enter a number between 1 and 2.\n'
        'Pet [cat]: \n'
        'You selected: cat\n'
    )


def test_selection_empty_choices_raises_valueerror():
    """R1: Empty choices raises ValueError."""
    from click import selection

    with pytest.raises(ValueError):
        selection([])


def test_selection_invalid_default_int_raises_valueerror():
    """R1: Default not an int from 1 to len(choices) raises ValueError."""
    from click import selection

    with pytest.raises(ValueError):
        selection(['a', 'b'], default=0)
    with pytest.raises(ValueError):
        selection(['a', 'b'], default=3)


def test_selection_invalid_default_str_raises_valueerror():
    """R1: Default not one of the choices raises ValueError."""
    from click import selection

    with pytest.raises(ValueError):
        selection(['a', 'b'], default='c')


def test_selection_show_choices_true():
    """R3: When show_choices is true, each choice is printed once, numbered from 1."""
    from click import selection

    @click.command()
    def cli():
        selection(['x', 'y'], prompt='Pick', show_choices=True)

    result = CliRunner().invoke(cli, input='1\n')
    assert '1. x\n2. y\n' in result.output


def test_selection_show_choices_false():
    """R3: When show_choices is false, choices are not printed."""
    from click import selection

    @click.command()
    def cli():
        selection(['x', 'y'], prompt='Pick', show_choices=False)

    result = CliRunner().invoke(cli, input='1\n')
    assert '1. x' not in result.output
    assert '2. y' not in result.output


def test_selection_prompt_format_with_default():
    """R4: Prompt line includes default in brackets."""
    from click import selection

    @click.command()
    def cli():
        selection(['a', 'b'], prompt='Choose', default=1)

    result = CliRunner().invoke(cli, input='\n')
    assert 'Choose [1]: ' in result.output


def test_selection_prompt_format_without_default():
    """R4: Prompt line without default."""
    from click import selection

    @click.command()
    def cli():
        selection(['a', 'b'], prompt='Choose')

    result = CliRunner().invoke(cli, input='1\n')
    assert 'Choose: ' in result.output


def test_selection_input_visible():
    """R5: Input is read visibly, appears after prompt in captured output."""
    from click import selection

    @click.command()
    def cli():
        selection(['a', 'b'], prompt='Pick')

    result = CliRunner().invoke(cli, input='1\n')
    assert 'Pick: 1\n' in result.output


def test_selection_number_selects_choice():
    """R6: A number from 1 to len(choices) selects that choice."""
    from click import selection

    @click.command()
    def cli():
        val = selection(['apple', 'banana'], prompt='Pick')
        click.echo(val)

    result = CliRunner().invoke(cli, input='2\n')
    assert 'banana\n' in result.output


def test_selection_empty_input_selects_default():
    """R6: Empty input selects the default when one is given."""
    from click import selection

    @click.command()
    def cli():
        val = selection(['apple', 'banana'], prompt='Pick', default='banana')
        click.echo(val)

    result = CliRunner().invoke(cli, input='\n')
    assert 'banana\n' in result.output


def test_selection_invalid_input_error_message():
    """R7: Invalid input prints error message and asks again."""
    from click import selection

    @click.command()
    def cli():
        selection(['a', 'b'], prompt='Pick')

    result = CliRunner().invoke(cli, input='x\n1\n')
    assert 'Error: Please enter a number between 1 and 2.' in result.output
    assert result.output.count('Pick: ') == 2


def test_selection_out_of_range_error_message():
    """R7: Out of range number prints error message."""
    from click import selection

    @click.command()
    def cli():
        selection(['a', 'b'], prompt='Pick')

    result = CliRunner().invoke(cli, input='3\n1\n')
    assert 'Error: Please enter a number between 1 and 2.' in result.output


def test_selection_empty_input_without_default_error():
    """R7: Empty input without default prints error and asks again."""
    from click import selection

    @click.command()
    def cli():
        selection(['a', 'b'], prompt='Pick')

    result = CliRunner().invoke(cli, input='\n1\n')
    assert 'Error: Please enter a number between 1 and 2.' in result.output


def test_selection_err_true_writes_to_stderr():
    """R8: With err=True, the list, the prompt and the error lines go to stderr."""
    from click import selection

    @click.command()
    def cli():
        selection(['a', 'b'], prompt='Pick', err=True)

    result = CliRunner().invoke(cli, input='x\n1\n')
    assert result.exit_code == 0
    assert '1. a\n2. b\n' in result.stderr
    assert 'Pick' in result.stderr
    assert 'Error: Please enter a number between 1 and 2.' in result.stderr
    assert '1. a' not in result.stdout
    assert 'Error:' not in result.stdout


def test_selection_ctrl_c_raises_abort():
    """R9: Input that ends after an invalid answer aborts the command like click.prompt does."""
    from click import selection

    @click.command()
    def cli():
        selection(['a', 'b'], prompt='Pick')

    result = CliRunner().invoke(cli, input='x\n')
    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert 'Aborted!' in result.output


def test_selection_eof_raises_abort():
    """R9: End of input aborts the command like click.prompt does."""
    from click import selection

    @click.command()
    def cli():
        selection(['a', 'b'], prompt='Pick')

    result = CliRunner().invoke(cli, input='')
    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert 'Aborted!' in result.output


def test_selection_whitespace_input_trimmed():
    """R5: Spaces around input are ignored."""
    from click import selection

    @click.command()
    def cli():
        val = selection(['a', 'b'], prompt='Pick')
        click.echo(val)

    result = CliRunner().invoke(cli, input=' 2 \n')
    assert 'b\n' in result.output


def test_selection_default_none_no_default():
    """R4: When default is None, no default shown."""
    from click import selection

    @click.command()
    def cli():
        selection(['a', 'b'], prompt='Pick', default=None)

    result = CliRunner().invoke(cli, input='1\n')
    assert '[' not in result.output


def test_selection_show_choices_default_true():
    """R3: show_choices defaults to True."""
    from click import selection

    @click.command()
    def cli():
        selection(['x', 'y'], prompt='Pick')

    result = CliRunner().invoke(cli, input='1\n')
    assert '1. x' in result.output


def test_selection_err_default_false():
    """R8: Without err=True the list, the prompt and the error lines go to stdout."""
    from click import selection

    @click.command()
    def cli():
        selection(['a', 'b'], prompt='Pick')

    result = CliRunner().invoke(cli, input='x\n1\n')
    assert result.exit_code == 0
    assert '1. a\n2. b\n' in result.stdout
    assert 'Pick' in result.stdout
    assert 'Error: Please enter a number between 1 and 2.' in result.stdout
    assert result.stderr == ''


def test_selection_default_as_string_shown():
    """R4: Default string shown in prompt."""
    from click import selection

    @click.command()
    def cli():
        selection(['a', 'b'], prompt='Pick', default='a')

    result = CliRunner().invoke(cli, input='\n')
    assert 'Pick [a]: ' in result.output


def test_selection_default_as_int_shown():
    """R4: Default int shown in prompt."""
    from click import selection

    @click.command()
    def cli():
        selection(['a', 'b'], prompt='Pick', default=2)

    result = CliRunner().invoke(cli, input='\n')
    assert 'Pick [2]: ' in result.output


def test_selection_choices_not_printed_after_first_prompt():
    """R3: Choices printed only once, not on repeat."""
    from click import selection

    @click.command()
    def cli():
        selection(['a', 'b'], prompt='Pick')

    result = CliRunner().invoke(cli, input='x\n1\n')
    assert result.output.count('1. a') == 1
    assert result.output.count('2. b') == 1


def test_selection_error_message_exact():
    """R7: Exact error message format."""
    from click import selection

    @click.command()
    def cli():
        selection(['a', 'b', 'c'], prompt='Pick')

    result = CliRunner().invoke(cli, input='x\n1\n')
    assert 'Error: Please enter a number between 1 and 3.' in result.output


def test_selection_returns_chosen_string():
    """R6: Returns the chosen item."""
    from click import selection

    @click.command()
    def cli():
        val = selection(['apple', 'banana'], prompt='Pick')
        click.echo(val)

    result = CliRunner().invoke(cli, input='1\n')
    assert 'apple\n' in result.output


def test_selection_default_validation_before_output():
    """R1: Validation happens before anything is shown."""
    from click import selection

    with pytest.raises(ValueError):
        # This should raise before any output
        selection([], prompt='Pick')


def test_selection_existing_functions_unchanged():
    """R10: Existing functions behave exactly as before."""
    # Test that click.prompt still works
    @click.command()
    def cli():
        val = click.prompt('Name', default='World')
        click.echo(f'Hello {val}!')

    result = CliRunner().invoke(cli, input='\n')
    assert result.output == 'Name [World]: \nHello World!\n'


def test_selection_default_prompt_text():
    """R1, R4: Without a prompt argument the prompt text is 'Select an option'."""
    from click import selection

    @click.command()
    def cli():
        click.echo(f"first={selection(['a', 'b'])}")
        click.echo(f"second={selection(['a', 'b'], default=2, show_choices=False)}")

    result = CliRunner().invoke(cli, input='1\n\n')
    assert result.exit_code == 0
    assert result.output == (
        '1. a\n'
        '2. b\n'
        'Select an option: 1\n'
        'first=a\n'
        'Select an option [2]: \n'
        'second=b\n'
    )


def test_selection_spaces_around_number_accepted_first_time():
    """R5, R6: A number with spaces around it selects the choice without an error."""
    from click import selection

    @click.command()
    def cli():
        click.echo(f"got={selection(['a', 'b'], prompt='Pick')}")

    result = CliRunner().invoke(cli, input=' 2 \n')
    assert result.exit_code == 0
    assert 'Error:' not in result.output
    assert result.output.count('Pick: ') == 1
    assert result.output.endswith('got=b\n')


def test_selection_err_true_every_error_line_on_stderr():
    """R7, R8: With err=True the error line of every kind of wrong input goes to stderr."""
    from click import selection

    @click.command()
    def cli():
        selection(['a', 'b'], prompt='Pick', err=True)

    # Out of range (too high, too low), not a number, and empty without a default.
    for wrong in ('3', '0', 'x', ''):
        result = CliRunner().invoke(cli, input=f'{wrong}\n1\n')
        assert result.exit_code == 0
        assert 'Error: Please enter a number between 1 and 2.\n' in result.stderr
        assert 'Error:' not in result.stdout


def test_selection_end_of_input_raises_click_abort():
    """R9: The exception raised by selection itself at end of input is click.Abort."""
    from click import selection

    raised = []

    @click.command()
    def cli():
        try:
            selection(['a', 'b'], prompt='Pick')
        except BaseException as e:
            raised.append(type(e))

    # Nothing to read at all, and input that ends after a wrong answer.
    CliRunner().invoke(cli, input='')
    CliRunner().invoke(cli, input='x\n')
    assert raised == [click.Abort, click.Abort]


def test_selection_leaves_prompt_spaces_unchanged():
    """R10: selection ignores spaces, but click.prompt still returns them as typed."""
    from click import selection

    values = []

    @click.command()
    def cli():
        values.append(selection(['a', 'b'], prompt='Pick'))
        values.append(click.prompt('Name'))

    result = CliRunner().invoke(cli, input=' 2 \n  Ann  \n')
    assert result.exit_code == 0
    assert values == ['b', '  Ann  ']
