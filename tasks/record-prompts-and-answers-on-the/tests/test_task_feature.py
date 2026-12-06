import sys

import pytest

import click
from click.testing import CliRunner
from click.testing import Result


# ---------------------------------------------------------------- examples


def test_example_prompts_recorded_in_order():
    """R1, R2, R6: example 1, prompts and answers recorded in order, nothing left."""

    @click.command()
    def cli():
        name = click.prompt("Name", default="bob")
        if click.confirm("Continue?"):
            click.echo(f"Hi {name}")

    result = CliRunner().invoke(cli, input="alice\ny\n")
    assert result.prompts == [("Name [bob]: ", "alice"), ("Continue? [y/N]: ", "y")]
    assert result.unread_input == ""
    assert result.exit_code == 0


def test_example_hidden_password_with_confirmation():
    """R4, R5: example 2, hidden answers masked, including the confirmation read."""

    @click.command()
    @click.option("--password", prompt=True, hide_input=True, confirmation_prompt=True)
    def cli(password):
        click.echo(len(password))

    result = CliRunner().invoke(cli, input="s3cret\ns3cret\n")
    assert result.prompts == [("Password: ", "***"), ("Repeat for confirmation: ", "***")]
    assert result.output.splitlines()[-1] == "6"
    assert "s3cret" not in repr(result.prompts)


def test_example_leftover_and_strict():
    """R6, R9, R10, R11: example 3, leftover reported, strict_input turns it into an error."""
    from click.testing import UnreadInputError

    @click.command()
    def cli():
        click.prompt("A")

    runner = CliRunner()
    result = runner.invoke(cli, input="a\nb\nc\n")
    assert result.exit_code == 0
    assert result.unread_input == "b\nc\n"

    result = runner.invoke(cli, input="a\nb\nc\n", strict_input=True)
    assert result.exit_code == 1
    assert type(result.exception).__name__ == "UnreadInputError"
    assert isinstance(result.exception, UnreadInputError)
    assert str(result.exception) == "Input not consumed: 2 line(s) left."

    with pytest.raises(UnreadInputError) as excinfo:
        runner.invoke(cli, input="a\nb\nc\n", strict_input=True, catch_exceptions=False)
    assert str(excinfo.value) == "Input not consumed: 2 line(s) left."


# ---------------------------------------------------------------- R1


def test_prompts_is_list_of_str_tuples():
    """R1: prompts is a list of 2-tuples of str."""

    @click.command()
    def cli():
        click.prompt("Age", type=int)

    result = CliRunner().invoke(cli, input="42\n")
    assert type(result.prompts) is list
    assert result.prompts == [("Age: ", "42")]
    for item in result.prompts:
        assert type(item) is tuple
        assert len(item) == 2
        assert all(type(x) is str for x in item)


def test_prompts_empty_when_no_prompt():
    """R1, R6: empty list when no prompt read a line."""

    @click.command()
    def cli():
        click.echo("hello")

    result = CliRunner().invoke(cli)
    assert result.prompts == []
    assert type(result.prompts) is list
    assert result.unread_input == ""


def test_option_prompts_recorded():
    """R1, R2: prompts of options declared with prompt=... are recorded."""

    @click.command()
    @click.option("--name", prompt=True)
    @click.option("--count", prompt=True, default=3, type=int)
    def cli(name, count):
        click.echo(f"{name}:{count}")

    result = CliRunner().invoke(cli, input="joe\n\n")
    assert result.prompts == [("Name: ", "joe"), ("Count [3]: ", "")]
    assert result.output.splitlines()[-1] == "joe:3"


def test_each_invocation_gets_new_list():
    """R1: each invocation gets a new list."""

    @click.command()
    def cli():
        click.prompt("Q")

    runner = CliRunner()
    first = runner.invoke(cli, input="one\n")
    second = runner.invoke(cli, input="two\n")
    assert first.prompts == [("Q: ", "one")]
    assert second.prompts == [("Q: ", "two")]
    assert first.prompts is not second.prompts


def test_prompts_from_group_subcommand():
    """R1: prompts in a subcommand of a group are recorded in read order."""

    @click.group()
    def grp():
        pass

    @grp.command()
    def sub():
        click.prompt("First")
        click.prompt("Second")

    result = CliRunner().invoke(grp, ["sub"], input="1\n2\n")
    assert result.prompts == [("First: ", "1"), ("Second: ", "2")]


# ---------------------------------------------------------------- R2


def test_prompt_text_with_choices_and_suffix():
    """R2: prompt text includes choices, default and suffix."""

    @click.command()
    def cli():
        click.prompt("Pick", type=click.Choice(["a", "b"]), default="a")
        click.prompt("Path", prompt_suffix="> ")
        click.prompt("Quiet", default="x", show_default=False)

    result = CliRunner().invoke(cli, input="b\n/tmp\n\n")
    assert result.prompts == [
        ("Pick (a, b) [a]: ", "b"),
        ("Path> ", "/tmp"),
        ("Quiet: ", ""),
    ]


def test_confirm_prompt_text_variants():
    """R2: confirm prompt text shows the default marker."""

    @click.command()
    def cli():
        click.confirm("One?", default=True)
        click.confirm("Two?", default=None)
        click.confirm("Three?")

    result = CliRunner().invoke(cli, input="y\nn\n\n")
    assert result.prompts == [
        ("One? [Y/n]: ", "y"),
        ("Two? [y/n]: ", "n"),
        ("Three? [y/N]: ", ""),
    ]


def test_prompt_text_matches_output():
    """R2: prompt text is exactly what was written to the output."""

    @click.command()
    def cli():
        click.prompt("Name", default="bob")

    result = CliRunner().invoke(cli, input="alice\n")
    assert result.prompts[0][0] == "Name [bob]: "
    assert result.output.startswith(result.prompts[0][0])


def test_prompt_text_ansi_only_with_color():
    """R2: ANSI codes in the prompt text only when the output has them."""

    @click.command()
    def cli():
        click.prompt(click.style("Name", fg="red"))

    plain = CliRunner().invoke(cli, input="x\n")
    assert plain.prompts == [("Name: ", "x")]

    colored = CliRunner().invoke(cli, input="x\n", color=True)
    styled = click.style("Name", fg="red") + ": "
    assert colored.prompts == [(styled, "x")]
    assert styled in colored.output


def test_err_prompts_recorded():
    """R2: prompts with err=True are recorded the same way."""

    @click.command()
    def cli():
        click.prompt("Token", err=True)
        click.confirm("Sure?", err=True)

    result = CliRunner().invoke(cli, input="abc\nyes\n")
    assert result.prompts == [("Token: ", "abc"), ("Sure? [y/N]: ", "yes")]
    assert "Token: " in result.stderr


@pytest.mark.parametrize("err", [False, True])
def test_hidden_prompt_text_has_no_runner_line_break(err):
    """R2, R5: a hidden prompt is recorded without the runner's line break."""

    @click.command()
    def cli():
        click.prompt("Password", hide_input=True, err=err)

    result = CliRunner().invoke(cli, input="pw\n")
    assert result.prompts == [("Password: ", "***")]
    assert not result.prompts[0][0].endswith("\n")


def test_hidden_option_prompt_with_err_confirmation():
    """R2, R4, R5: hidden confirmation reads with err=True have no trailing line break."""

    @click.command()
    def cli():
        click.prompt("Password", hide_input=True, confirmation_prompt=True, err=True)

    result = CliRunner().invoke(cli, input="a\na\n")
    assert result.prompts == [("Password: ", "***"), ("Repeat for confirmation: ", "***")]
    assert all(not text.endswith("\n") for text, _ in result.prompts)


# ---------------------------------------------------------------- R3


def test_answer_not_stripped_or_lowercased():
    """R3: answers are recorded unchanged apart from the line ending."""

    @click.command()
    def cli():
        click.prompt("Name")
        click.confirm("Go?")

    result = CliRunner().invoke(cli, input="  Bob  \n Y \n")
    assert result.prompts == [("Name: ", "  Bob  "), ("Go? [y/N]: ", " Y ")]
    assert result.exit_code == 0


def test_answer_no_type_conversion():
    """R3: no type conversion of the recorded answer."""

    @click.command()
    def cli():
        n = click.prompt("N", type=int)
        click.echo(n + 1)

    result = CliRunner().invoke(cli, input="007\n")
    assert result.prompts == [("N: ", "007")]
    assert result.output.splitlines()[-1] == "8"


def test_answer_crlf_removed():
    """R3: a trailing CRLF line ending is removed."""

    @click.command()
    def cli():
        click.prompt("A")
        click.prompt("B")

    result = CliRunner().invoke(cli, input="x\r\ny\r\n")
    assert result.prompts == [("A: ", "x"), ("B: ", "y")]


def test_empty_line_default_recorded_as_empty():
    """R3: an empty line that makes the default apply is recorded as ''."""

    @click.command()
    def cli():
        click.echo(click.prompt("Name", default="bob"))

    result = CliRunner().invoke(cli, input="\n")
    assert result.prompts == [("Name [bob]: ", "")]
    assert result.output.splitlines()[-1] == "bob"


def test_last_line_without_newline():
    """R3, R6: a last line without a newline is recorded as is."""

    @click.command()
    def cli():
        click.prompt("A")

    result = CliRunner().invoke(cli, input="end")
    assert result.prompts == [("A: ", "end")]
    assert result.unread_input == ""


# ---------------------------------------------------------------- R4


def test_rejected_value_recorded_per_read():
    """R4: a rejected value and the re-prompt are recorded separately."""

    @click.command()
    def cli():
        click.prompt("N", type=int)

    result = CliRunner().invoke(cli, input="x\n5\n")
    assert result.prompts == [("N: ", "x"), ("N: ", "5")]
    assert result.exit_code == 0


def test_confirm_invalid_then_valid():
    """R4: confirm re-asked after invalid input, each read recorded."""

    @click.command()
    def cli():
        click.confirm("Go?")

    result = CliRunner().invoke(cli, input="maybe\nn\n")
    assert result.prompts == [("Go? [y/N]: ", "maybe"), ("Go? [y/N]: ", "n")]


def test_empty_line_without_default_reprompts():
    """R1, R4: an empty line with no default is a read and is recorded."""

    @click.command()
    def cli():
        click.prompt("Name")

    result = CliRunner().invoke(cli, input="\nfoo\n")
    assert result.prompts == [("Name: ", ""), ("Name: ", "foo")]


def test_confirmation_prompt_mismatch_records_all_reads():
    """R4: confirmation reads are recorded with the confirmation text."""

    @click.command()
    def cli():
        click.prompt("P", confirmation_prompt=True)

    result = CliRunner().invoke(cli, input="a\nb\na\na\n")
    assert result.prompts == [
        ("P: ", "a"),
        ("Repeat for confirmation: ", "b"),
        ("P: ", "a"),
        ("Repeat for confirmation: ", "a"),
    ]
    assert result.exit_code == 0


def test_custom_confirmation_text():
    """R4: a custom confirmation string is recorded as its prompt text."""

    @click.command()
    def cli():
        click.prompt("P", confirmation_prompt="Again")

    result = CliRunner().invoke(cli, input="z\nz\n")
    assert result.prompts == [("P: ", "z"), ("Again: ", "z")]


def test_exhausted_input_adds_no_tuple():
    """R4, R6: a prompt that gets no line adds no tuple."""

    @click.command()
    def cli():
        click.prompt("A")
        click.prompt("B")

    result = CliRunner().invoke(cli, input="x\n")
    assert result.exit_code == 1
    assert result.prompts == [("A: ", "x")]
    assert result.unread_input == ""


def test_exhausted_input_no_reads_at_all():
    """R1, R4: aborted prompt with no input gives an empty list."""

    @click.command()
    def cli():
        click.confirm("Go?")

    result = CliRunner().invoke(cli, input="")
    assert result.exit_code == 1
    assert result.prompts == []


def test_getchar_adds_no_tuple():
    """R4, R6: input read by click.getchar adds no tuple."""

    @click.command()
    def cli():
        click.getchar()

    result = CliRunner().invoke(cli, input="ab\n")
    assert result.prompts == []
    assert result.unread_input == "b\n"


def test_direct_stdin_read_adds_no_tuple():
    """R4, R6: reading sys.stdin directly adds no tuple."""

    @click.command()
    def cli():
        sys.stdin.readline()
        click.prompt("Q")

    result = CliRunner().invoke(cli, input="raw\nans\nrest\n")
    assert result.prompts == [("Q: ", "ans")]
    assert result.unread_input == "rest\n"


# ---------------------------------------------------------------- R5


def test_hidden_prompt_masks_empty_line():
    """R5: hidden answers are '***' even for an empty line."""

    @click.command()
    def cli():
        click.echo(click.prompt("Secret", hide_input=True, default="dflt"))

    result = CliRunner().invoke(cli, input="\n")
    assert result.prompts == [("Secret [dflt]: ", "***")]
    assert result.output.splitlines()[-1] == "dflt"


def test_hidden_prompt_value_unchanged_and_not_recorded():
    """R5: the real hidden value reaches the command but never prompts."""

    @click.command()
    def cli():
        click.echo("got=" + click.prompt("Pin", hide_input=True))

    result = CliRunner().invoke(cli, input="9876\n")
    assert result.prompts == [("Pin: ", "***")]
    assert "got=9876" in result.output
    assert all("9876" not in a for _, a in result.prompts)


def test_hidden_rejected_values_masked():
    """R4, R5: each hidden read, also rejected ones, is masked."""

    @click.command()
    def cli():
        click.prompt("Pin", hide_input=True, type=int)

    result = CliRunner().invoke(cli, input="abc\n12\n")
    assert result.prompts == [("Pin: ", "***"), ("Pin: ", "***")]


def test_hidden_and_visible_mixed():
    """R5: only hidden reads are masked."""

    @click.command()
    def cli():
        click.prompt("User")
        click.prompt("Pass", hide_input=True)

    result = CliRunner().invoke(cli, input="ann\npw\n")
    assert result.prompts == [("User: ", "ann"), ("Pass: ", "***")]


# ---------------------------------------------------------------- R6


def test_unread_input_none_input():
    """R6: unread_input is '' with input=None."""

    @click.command()
    def cli():
        pass

    result = CliRunner().invoke(cli, input=None)
    assert result.unread_input == ""
    assert type(result.unread_input) is str


def test_unread_input_no_reads():
    """R6: untouched input is reported in full."""

    @click.command()
    def cli():
        pass

    result = CliRunner().invoke(cli, input="x\ny")
    assert result.unread_input == "x\ny"


def test_unread_input_bytes_decoded_with_charset():
    """R6: bytes input decoded with the runner's charset."""

    @click.command()
    def cli():
        click.prompt("A")

    result = CliRunner(charset="latin-1").invoke(cli, input=b"a\n\xe9t\xe9\n")
    assert result.unread_input == "été\n"
    assert type(result.unread_input) is str


def test_unread_input_utf8_text():
    """R6: non-ASCII leftover is returned as text."""

    @click.command()
    def cli():
        click.prompt("A")

    result = CliRunner().invoke(cli, input="ü\néè\n")
    assert result.prompts == [("A: ", "ü")]
    assert result.unread_input == "éè\n"


def test_unread_input_echo_stdin_writes_nothing():
    """R6: computing unread_input writes nothing to the output with echo_stdin."""

    @click.command()
    def cli():
        click.prompt("A")

    runner = CliRunner(echo_stdin=True)
    result = runner.invoke(cli, input="a\nleft over\n")
    assert result.unread_input == "left over\n"
    assert "left over" not in result.output
    assert result.output == "A: a\n"


# ---------------------------------------------------------------- R7


def test_result_constructor_defaults():
    """R7: Result built without the new arguments has [] and ''."""
    runner = CliRunner()
    r1 = Result(runner, b"", b"", b"", None, 0, None)
    r2 = Result(runner, b"", b"", b"", None, 0, None)
    assert r1.prompts == []
    assert type(r1.prompts) is list
    assert r1.unread_input == ""
    assert r1.prompts is not r2.prompts


def test_result_constructor_explicit_none():
    """R7: prompts=None is stored as a new empty list."""
    result = Result(
        CliRunner(), b"", b"", b"", None, 0, None, prompts=None, unread_input=""
    )
    assert result.prompts == []
    assert result.unread_input == ""


def test_result_constructor_new_keywords():
    """R7: the new keyword arguments are accepted and stored."""
    result = Result(
        runner=CliRunner(),
        stdout_bytes=b"",
        stderr_bytes=b"",
        output_bytes=b"",
        return_value=None,
        exit_code=0,
        exception=None,
        exc_info=None,
        prompts=[("Q: ", "a")],
        unread_input="z\n",
    )
    assert result.prompts == [("Q: ", "a")]
    assert result.unread_input == "z\n"


# ---------------------------------------------------------------- R8


def test_strict_false_leftover_does_not_change_outcome():
    """R8: with strict_input=False leftover input changes nothing."""

    @click.command()
    def cli():
        click.prompt("A")
        click.echo("done")

    result = CliRunner().invoke(cli, input="a\nb\n", strict_input=False)
    assert result.exit_code == 0
    assert result.exception is None
    assert result.output == "A: a\ndone\n"
    assert result.unread_input == "b\n"
    assert result.prompts == [("A: ", "a")]


def test_strict_input_not_forwarded_to_main():
    """R8: strict_input is not forwarded to main; other extras still are."""

    @click.command()
    def cli():
        return 5

    result = CliRunner().invoke(cli, strict_input=False, standalone_mode=False)
    assert result.exception is None
    assert result.exit_code == 0
    assert result.return_value == 5


def test_strict_false_with_catch_exceptions_false():
    """R8: no error is raised for leftover input with strict_input=False."""

    @click.command()
    def cli():
        pass

    result = CliRunner().invoke(
        cli, input="unused\n", strict_input=False, catch_exceptions=False
    )
    assert result.exit_code == 0
    assert result.unread_input == "unused\n"


# ---------------------------------------------------------------- R9


def test_unread_input_error_class():
    """R9: UnreadInputError subclasses Exception, not ClickException."""
    from click.testing import UnreadInputError

    assert isinstance(UnreadInputError, type)
    assert issubclass(UnreadInputError, Exception)
    assert not issubclass(UnreadInputError, click.ClickException)


@pytest.mark.parametrize(
    ("data", "lines"),
    [
        ("c\nd\n", 2),
        ("c\nd", 2),
        ("\n", 1),
        ("c", 1),
        ("a\n\n\nb", 4),
    ],
)
def test_unread_input_error_message_line_count(data, lines):
    """R9, R10: str() counts newline-terminated lines plus trailing text."""
    from click.testing import UnreadInputError

    @click.command()
    def cli():
        pass

    result = CliRunner().invoke(cli, input=data, strict_input=True)
    assert result.unread_input == data
    assert isinstance(result.exception, UnreadInputError)
    assert str(result.exception) == f"Input not consumed: {lines} line(s) left."


# ---------------------------------------------------------------- R10


def test_strict_error_result_fields():
    """R10: exception, exit_code 1 and exc_info set; captured values kept."""
    from click.testing import UnreadInputError

    @click.command()
    def cli():
        click.prompt("A")
        click.echo("out")
        click.echo("err", err=True)

    runner = CliRunner()
    plain = runner.invoke(cli, input="a\nb\n")
    result = runner.invoke(cli, input="a\nb\n", strict_input=True)
    assert result.exit_code == 1
    assert isinstance(result.exception, UnreadInputError)
    assert result.exc_info[0] is UnreadInputError
    assert result.exc_info[1] is result.exception
    assert result.output == plain.output
    assert result.stdout == plain.stdout
    assert result.stderr == plain.stderr
    assert result.prompts == [("A: ", "a")]
    assert result.unread_input == "b\n"


def test_strict_error_keeps_return_value():
    """R10: return_value is kept when the error is set."""
    from click.testing import UnreadInputError

    @click.command()
    def cli():
        return 42

    result = CliRunner().invoke(
        cli, input="x\n", strict_input=True, standalone_mode=False
    )
    assert result.return_value == 42
    assert result.exit_code == 1
    assert isinstance(result.exception, UnreadInputError)
    assert str(result.exception) == "Input not consumed: 1 line(s) left."


def test_strict_effective_catch_exceptions_from_invoke():
    """R10: invoke(catch_exceptions=True) overrides a runner set to False."""
    from click.testing import UnreadInputError

    @click.command()
    def cli():
        pass

    runner = CliRunner(catch_exceptions=False)
    result = runner.invoke(cli, input="x\n", strict_input=True, catch_exceptions=True)
    assert result.exit_code == 1
    assert isinstance(result.exception, UnreadInputError)


def test_strict_explicit_exit_zero_counts_as_success():
    """R10: a command that exits with code 0 and leaves input gets the error."""
    from click.testing import UnreadInputError

    @click.command()
    @click.pass_context
    def cli(ctx):
        ctx.exit(0)

    result = CliRunner().invoke(cli, input="x\n", strict_input=True)
    assert result.exit_code == 1
    assert isinstance(result.exception, UnreadInputError)


# ---------------------------------------------------------------- R11


def test_strict_raises_with_catch_exceptions_false_and_restores_streams():
    """R11: the error is raised after isolation is fully restored."""
    from click.testing import UnreadInputError

    @click.command()
    def cli():
        click.prompt("A")

    old = (sys.stdin, sys.stdout, sys.stderr)
    with pytest.raises(UnreadInputError) as excinfo:
        CliRunner().invoke(cli, input="a\nb\n", strict_input=True, catch_exceptions=False)
    assert (sys.stdin, sys.stdout, sys.stderr) == old
    assert sys.stdin is old[0]
    assert sys.stdout is old[1]
    assert sys.stderr is old[2]
    assert str(excinfo.value) == "Input not consumed: 1 line(s) left."


def test_strict_raises_when_runner_catch_exceptions_false():
    """R11: the runner's catch_exceptions=False is the effective value."""
    from click.testing import UnreadInputError

    @click.command()
    def cli():
        pass

    runner = CliRunner(catch_exceptions=False)
    with pytest.raises(UnreadInputError):
        runner.invoke(cli, input="x\ny\n", strict_input=True)


# ---------------------------------------------------------------- R12


def test_strict_command_exception_wins():
    """R12: a command exception is kept, no UnreadInputError."""

    @click.command()
    def cli():
        click.prompt("A")
        raise ValueError("boom")

    result = CliRunner().invoke(cli, input="a\nb\n", strict_input=True)
    assert isinstance(result.exception, ValueError)
    assert str(result.exception) == "boom"
    assert result.exit_code == 1
    assert result.unread_input == "b\n"


def test_strict_command_exception_wins_not_caught():
    """R12: with catch_exceptions=False the command's own exception propagates."""

    @click.command()
    def cli():
        raise KeyError("k")

    with pytest.raises(KeyError):
        CliRunner().invoke(cli, input="a\n", strict_input=True, catch_exceptions=False)


def test_strict_nonzero_exit_wins():
    """R12: a non-zero exit code is kept, no UnreadInputError."""
    from click.testing import UnreadInputError

    @click.command()
    @click.pass_context
    def cli(ctx):
        ctx.exit(3)

    result = CliRunner().invoke(cli, input="x\n", strict_input=True)
    assert result.exit_code == 3
    assert isinstance(result.exception, SystemExit)
    assert not isinstance(result.exception, UnreadInputError)
    assert result.unread_input == "x\n"


def test_strict_nonzero_exit_wins_not_caught():
    """R12: non-zero exit with catch_exceptions=False returns normally."""

    @click.command()
    @click.pass_context
    def cli(ctx):
        ctx.exit(2)

    result = CliRunner().invoke(
        cli, input="x\n", strict_input=True, catch_exceptions=False
    )
    assert result.exit_code == 2
    assert result.unread_input == "x\n"


def test_strict_usage_error_wins():
    """R12: a usage error (exit code 2) is kept."""

    @click.command()
    @click.option("--n", type=int)
    def cli(n):
        pass

    result = CliRunner().invoke(cli, ["--n", "x"], input="left\n", strict_input=True)
    assert result.exit_code == 2
    assert isinstance(result.exception, SystemExit)


def test_strict_abort_wins():
    """R12: an abort from confirm(abort=True) keeps its outcome."""

    @click.command()
    def cli():
        click.confirm("Go?", abort=True)

    result = CliRunner().invoke(cli, input="n\nmore\n", strict_input=True)
    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert "Aborted!" in result.output
    assert result.prompts == [("Go? [y/N]: ", "n")]


def test_strict_all_consumed_same_as_not_strict():
    """R12: with nothing left over, strict_input=True changes nothing."""

    @click.command()
    def cli():
        click.echo(click.prompt("A"))

    runner = CliRunner()
    plain = runner.invoke(cli, input="a\n", strict_input=False)
    strict = runner.invoke(cli, input="a\n", strict_input=True)
    assert strict.exit_code == plain.exit_code == 0
    assert strict.exception is None
    assert strict.output == plain.output
    assert strict.prompts == plain.prompts == [("A: ", "a")]
    assert strict.unread_input == ""


def test_strict_all_consumed_not_caught_returns():
    """R12: no leftover and catch_exceptions=False returns normally."""

    @click.command()
    def cli():
        pass

    result = CliRunner().invoke(cli, strict_input=True, catch_exceptions=False)
    assert result.exit_code == 0
    assert result.exception is None
    assert result.unread_input == ""
