"""Hidden tests for: Report all parameter errors at once with Context.collect_errors."""

from __future__ import annotations

import pytest

import click
from click.testing import CliRunner

COUNT_MSG = "Invalid value for '--count': 'x' is not a valid integer."
NAME_MSG = "Missing option '--name'."


def _make_cli(settings=None, record=None):
    """The command from the task examples; ``record`` collects 'ran'."""

    @click.command(context_settings=settings or {})
    @click.option("--count", type=int)
    @click.option("--name", required=True)
    def cli(count, name):
        if record is not None:
            record.append("ran")
        click.echo("ran")

    return cli


# ---------------------------------------------------------------- R1: setting


def test_context_default_is_false():
    """R1: a context without parent and without the argument has collect_errors False."""
    ctx = click.Context(click.Command("cli"))
    assert ctx.collect_errors is False


def test_context_explicit_true():
    """R1: the keyword argument sets the bool attribute."""
    ctx = click.Context(click.Command("cli"), collect_errors=True)
    assert ctx.collect_errors is True


def test_context_none_inherits_parent():
    """R1: None (or not given) inherits the parent's value."""
    parent = click.Context(click.Command("grp"), collect_errors=True)
    child = click.Context(click.Command("sub"), parent=parent)
    child_none = click.Context(click.Command("sub"), parent=parent, collect_errors=None)
    assert child.collect_errors is True
    assert child_none.collect_errors is True


def test_context_none_without_parent_is_false():
    """R1: explicit None with no parent gives False."""
    ctx = click.Context(click.Command("cli"), collect_errors=None)
    assert ctx.collect_errors is False


def test_context_explicit_wins_over_parent():
    """R1: an explicit True or False wins over the parent's value."""
    parent_true = click.Context(click.Command("grp"), collect_errors=True)
    parent_false = click.Context(click.Command("grp"), collect_errors=False)
    assert click.Context(click.Command("s"), parent=parent_true, collect_errors=False).collect_errors is False
    assert click.Context(click.Command("s"), parent=parent_false, collect_errors=True).collect_errors is True


def test_context_settings_sets_value():
    """R1: context_settings={"collect_errors": True} reaches the context."""
    cli = _make_cli({"collect_errors": True})
    ctx = cli.make_context("cli", ["--name", "a"])
    assert ctx.collect_errors is True


def test_make_context_extra_keyword():
    """R1: collect_errors can be passed as an extra keyword to make_context."""
    cli = _make_cli()
    ctx = cli.make_context("cli", ["--name", "a"], collect_errors=True)
    assert ctx.collect_errors is True
    ctx2 = cli.make_context("cli", ["--name", "a"])
    assert ctx2.collect_errors is False


def test_main_extra_keyword():
    """R1, R5, R6: collect_errors passed as an extra keyword to Command.main."""
    cli = _make_cli()
    with pytest.raises(click.MultipleParameterErrors):
        cli.main(["--count", "x"], standalone_mode=False, collect_errors=True)


# ---------------------------------------------------------------- R2: off


def test_explicit_false_same_output_as_today():
    """R2: with collect_errors False the output and exit code are exactly as before."""
    runner = CliRunner()
    base = runner.invoke(_make_cli(), ["--count", "x"])
    off = runner.invoke(_make_cli({"collect_errors": False}), ["--count", "x"])
    assert off.exit_code == base.exit_code == 2
    assert off.stderr == base.stderr
    assert off.output == base.output
    assert off.stderr == (
        "Usage: cli [OPTIONS]\nTry 'cli --help' for help.\n\n"
        f"Error: {COUNT_MSG}\n"
    )


def test_explicit_false_first_error_raised_immediately():
    """R2: with collect_errors False the first failing parameter raises at once."""
    seen = []

    def later(ctx, param, value):
        seen.append(value)
        return value

    @click.command()
    @click.option("--count", type=int)
    @click.option("--other", callback=later)
    @click.option("--name", required=True)
    def cli(count, other, name):
        pass

    with pytest.raises(click.BadParameter) as excinfo:
        cli.main(["--count", "x", "--other", "o"], standalone_mode=False, collect_errors=False)
    assert type(excinfo.value) is click.BadParameter
    assert excinfo.value.format_message() == COUNT_MSG
    assert seen == []


def _two_missing(seen, settings=None):
    """Two missing required options with a callback option processed between them."""

    def track(ctx, param, value):
        seen.append(param.name)
        return value

    @click.command(context_settings=settings or {})
    @click.option("--first", required=True)
    @click.option("--other", callback=track)
    @click.option("--second", required=True)
    def cli(first, other, second):
        seen.append("ran")

    return cli


@pytest.mark.parametrize("extra", [{}, {"collect_errors": False}], ids=["default", "explicit-false"])
def test_off_missing_parameter_raised_immediately(extra):
    """R2: without collect_errors the first missing parameter raises at once; later ones are not processed."""
    seen = []
    cli = _two_missing(seen)
    with pytest.raises(click.MissingParameter) as excinfo:
        cli.main([], standalone_mode=False, **extra)
    assert type(excinfo.value) is click.MissingParameter
    assert excinfo.value.format_message() == "Missing option '--first'."
    assert excinfo.value.ctx.collect_errors is False
    assert seen == []


def test_off_two_missing_parameters_same_output():
    """R2: with collect_errors False, two missing options still print only the first error."""
    seen = []
    res = CliRunner().invoke(_two_missing(seen, {"collect_errors": False}), [])
    assert res.exit_code == 2
    assert res.stderr == (
        "Usage: cli [OPTIONS]\nTry 'cli --help' for help.\n\n"
        "Error: Missing option '--first'.\n"
    )
    assert seen == []


# ---------------------------------------------------------------- R3 / R4


def test_original_exception_objects_recorded():
    """R3, R6: the recorded exceptions are the original objects, in processing order."""
    raised = []

    def bad(ctx, param, value):
        err = click.BadParameter(f"bad {param.name}")
        raised.append(err)
        raise err

    @click.command()
    @click.option("--a", callback=bad)
    @click.option("--b", callback=bad)
    def cli(a, b):
        pass

    with pytest.raises(click.MultipleParameterErrors) as excinfo:
        cli.main(["--a", "1", "--b", "2"], standalone_mode=False, collect_errors=True)
    errors = excinfo.value.errors
    assert isinstance(errors, list)
    assert len(errors) == 2
    assert errors[0] is raised[0]
    assert errors[1] is raised[1]
    assert errors[0].format_message() == "Invalid value for '--a': bad a"
    assert errors[1].format_message() == "Invalid value for '--b': bad b"


def test_errors_follow_processing_order():
    """R3, R6: errors are in the order parameters are processed (command-line order first)."""

    @click.command()
    @click.option("--first", type=int)
    @click.option("--second", type=int)
    @click.option("--third", required=True)
    def cli(first, second, third):
        pass

    with pytest.raises(click.MultipleParameterErrors) as excinfo:
        cli.main(["--second", "s", "--first", "f"], standalone_mode=False, collect_errors=True)
    msgs = [e.format_message() for e in excinfo.value.errors]
    assert msgs == [
        "Invalid value for '--second': 's' is not a valid integer.",
        "Invalid value for '--first': 'f' is not a valid integer.",
        "Missing option '--third'.",
    ]


def test_missing_and_type_errors_collected_types():
    """R3, R6: MissingParameter and type-conversion BadParameter are both collected."""
    cli = _make_cli()
    with pytest.raises(click.MultipleParameterErrors) as excinfo:
        cli.main(["--count", "x"], standalone_mode=False, collect_errors=True)
    errors = excinfo.value.errors
    assert [type(e) for e in errors] == [click.BadParameter, click.MissingParameter]


def test_callback_bad_parameter_subclass_collected():
    """R3: a BadParameter subclass raised by a callback is collected."""

    class MyError(click.BadParameter):
        pass

    def cb(ctx, param, value):
        raise MyError("nope")

    @click.command()
    @click.option("--a", callback=cb)
    @click.option("--count", type=int)
    def cli(a, count):
        pass

    with pytest.raises(click.MultipleParameterErrors) as excinfo:
        cli.main(["--a", "1", "--count", "x"], standalone_mode=False, collect_errors=True)
    assert [type(e) for e in excinfo.value.errors] == [MyError, click.BadParameter]


def test_failed_param_not_in_ctx_params_for_later_callback():
    """R4: a failed parameter stores nothing in ctx.params; a later callback does not see it."""
    seen = []

    def check(ctx, param, value):
        seen.append(("count" in ctx.params, value))
        return value

    @click.command()
    @click.option("--count", type=int)
    @click.option("--check", callback=check)
    @click.option("--name", required=True)
    def cli(count, check, name):
        pass

    with pytest.raises(click.MultipleParameterErrors) as excinfo:
        cli.main(["--count", "x", "--check", "c"], standalone_mode=False, collect_errors=True)
    assert seen == [(False, "c")]
    assert len(excinfo.value.errors) == 2
    assert "count" not in excinfo.value.ctx.params


def test_failed_param_callback_not_run():
    """R4: the callback of a parameter whose conversion failed is not run."""
    calls = []

    def cb(ctx, param, value):
        calls.append(value)
        return value

    @click.command()
    @click.option("--count", type=int, callback=cb)
    @click.option("--name", required=True, callback=cb)
    def cli(count, name):
        pass

    with pytest.raises(click.MultipleParameterErrors):
        cli.main(["--count", "x"], standalone_mode=False, collect_errors=True)
    assert calls == []


def test_good_params_processed_normally():
    """R4: parameters that did not fail are processed normally, including callbacks."""
    calls = []

    def cb(ctx, param, value):
        calls.append((param.name, value))
        return value

    @click.command()
    @click.option("--a", type=int, callback=cb)
    @click.option("--count", type=int)
    @click.option("--b", default="dflt", callback=cb)
    @click.option("--name", required=True)
    def cli(a, count, b, name):
        pass

    with pytest.raises(click.MultipleParameterErrors) as excinfo:
        cli.main(["--a", "5", "--count", "x"], standalone_mode=False, collect_errors=True)
    assert calls == [("a", 5), ("b", "dflt")]
    assert len(excinfo.value.errors) == 2


# ---------------------------------------------------------------- R5


def test_no_error_runs_command():
    """R5: with no recorded error the command runs normally."""
    record = []
    result = CliRunner().invoke(_make_cli({"collect_errors": True}, record), ["--count", "3", "--name", "n"])
    assert result.exit_code == 0
    assert result.output == "ran\n"
    assert record == ["ran"]


def test_no_error_extra_argument_check_still_applies():
    """R5: with no recorded error the unexpected-extra-argument check runs as before."""
    runner = CliRunner()
    args = ["--count", "3", "--name", "n", "extra"]
    base = runner.invoke(_make_cli(), args)
    res = runner.invoke(_make_cli({"collect_errors": True}), args)
    assert res.exit_code == 2
    assert res.stderr == base.stderr
    assert "Error: Got unexpected extra argument (extra)" in res.stderr


def test_single_error_raised_unchanged_same_object():
    """R3, R5: exactly one error raises that same exception object."""
    raised = []

    def cb(ctx, param, value):
        err = click.BadParameter("odd")
        raised.append(err)
        raise err

    @click.command()
    @click.option("--a", callback=cb)
    @click.option("--b", type=int)
    def cli(a, b):
        pass

    with pytest.raises(click.BadParameter) as excinfo:
        cli.main(["--a", "1", "--b", "2"], standalone_mode=False, collect_errors=True)
    assert excinfo.value is raised[0]
    assert not isinstance(excinfo.value, click.MultipleParameterErrors)


def test_single_error_example_output():
    """R5, R8: example 3, one problem gives exactly today's output."""
    runner = CliRunner()
    args = ["--count", "x", "--name", "bob"]
    res = runner.invoke(_make_cli({"collect_errors": True}), args)
    base = runner.invoke(_make_cli(), args)
    assert res.exit_code == 2
    assert res.stderr == (
        "Usage: cli [OPTIONS]\nTry 'cli --help' for help.\n\n"
        f"Error: {COUNT_MSG}\n"
    )
    assert res.stderr == base.stderr


def test_single_missing_error_type_unchanged():
    """R5: one missing required option raises MissingParameter, not the new error."""
    cli = _make_cli()
    with pytest.raises(click.MissingParameter) as excinfo:
        cli.main(["--count", "3"], standalone_mode=False, collect_errors=True)
    assert type(excinfo.value) is click.MissingParameter
    assert excinfo.value.format_message() == NAME_MSG


def test_single_error_wins_over_extra_argument():
    """R5: with exactly one error, that error is raised, not the extra-argument error."""
    cli = _make_cli()
    with pytest.raises(click.BadParameter) as excinfo:
        cli.main(["--count", "x", "--name", "n", "extra"], standalone_mode=False, collect_errors=True)
    assert type(excinfo.value) is click.BadParameter
    assert excinfo.value.format_message() == COUNT_MSG


def test_multiple_errors_before_extra_argument_check():
    """R5: two or more errors raise MultipleParameterErrors before the extra-arguments check."""
    cli = _make_cli()
    with pytest.raises(click.MultipleParameterErrors) as excinfo:
        cli.main(["--count", "x", "extra"], standalone_mode=False, collect_errors=True)
    assert len(excinfo.value.errors) == 2


def test_multiple_errors_ctx_is_command_context():
    """R5, R6: example 2, ctx is the command's context; errors are BadParameter then MissingParameter."""

    @click.command()
    @click.option("--count", type=int)
    @click.option("--name", required=True)
    def cli(count, name):
        pass

    with pytest.raises(click.MultipleParameterErrors) as excinfo:
        cli.main(["--count", "x"], standalone_mode=False, collect_errors=True)
    e = excinfo.value
    assert isinstance(e, click.UsageError)
    assert e.exit_code == 2
    assert [type(err).__name__ for err in e.errors] == ["BadParameter", "MissingParameter"]
    assert isinstance(e.ctx, click.Context)
    assert e.ctx.command is cli


# ---------------------------------------------------------------- R6 / R7


def test_class_is_public_usage_error():
    """R6: MultipleParameterErrors is a public UsageError subclass with exit_code 2."""
    cls = click.MultipleParameterErrors
    assert issubclass(cls, click.UsageError)
    assert cls.exit_code == 2


def test_direct_construction_attributes():
    """R6: errors list in given order; ctx defaults to None; ctx can be given."""
    e1 = click.BadParameter("too big", param_hint="'--size'")
    e2 = click.MissingParameter(param_hint="'--name'", param_type="option")
    err = click.MultipleParameterErrors([e1, e2])
    assert isinstance(err.errors, list)
    assert len(err.errors) == 2
    assert err.errors[0] is e1
    assert err.errors[1] is e2
    assert err.ctx is None
    assert err.exit_code == 2

    ctx = click.Context(click.Command("cli"))
    err2 = click.MultipleParameterErrors([e1, e2], ctx=ctx)
    assert err2.ctx is ctx
    err3 = click.MultipleParameterErrors([e2, e1], ctx)
    assert err3.ctx is ctx
    assert err3.errors[0] is e2


def test_direct_construction_message_example():
    """R7: example 4, message format of a directly built error."""
    err = click.MultipleParameterErrors([
        click.BadParameter("too big", param_hint="'--size'"),
        click.MissingParameter(param_hint="'--name'", param_type="option"),
    ])
    expected = (
        "Found 2 problems:\n"
        "  - Invalid value for '--size': too big\n"
        "  - Missing option '--name'."
    )
    assert err.format_message() == expected
    assert err.message == expected
    assert str(err) == expected


def test_message_three_errors():
    """R7: N equals the number of errors; one line per error, no trailing newline."""
    errs = [
        click.BadParameter("a"),
        click.BadParameter("b", param_hint="'X'"),
        click.MissingParameter(param_hint="'--y'", param_type="option"),
    ]
    err = click.MultipleParameterErrors(errs)
    expected = (
        "Found 3 problems:\n"
        "  - Invalid value: a\n"
        "  - Invalid value for 'X': b\n"
        "  - Missing option '--y'."
    )
    assert str(err) == expected
    assert not err.format_message().endswith("\n")


def test_raised_message_matches_errors():
    """R7: the raised error's message is built from each collected error's format_message()."""
    cli = _make_cli()
    with pytest.raises(click.MultipleParameterErrors) as excinfo:
        cli.main(["--count", "x"], standalone_mode=False, collect_errors=True)
    e = excinfo.value
    expected = f"Found 2 problems:\n  - {COUNT_MSG}\n  - {NAME_MSG}"
    assert e.format_message() == expected
    assert e.message == expected
    assert str(e) == expected
    assert expected == "Found 2 problems:\n" + "\n".join(
        "  - " + x.format_message() for x in e.errors
    )


# ---------------------------------------------------------------- R8


def test_standalone_example_output():
    """R8, R3: example 1, two problems reported together in standalone mode."""
    record = []
    result = CliRunner().invoke(_make_cli({"collect_errors": True}, record), ["--count", "x"])
    assert result.exit_code == 2
    assert result.stderr == (
        "Usage: cli [OPTIONS]\n"
        "Try 'cli --help' for help.\n"
        "\n"
        "Error: Found 2 problems:\n"
        f"  - {COUNT_MSG}\n"
        f"  - {NAME_MSG}\n"
    )
    assert result.stdout == ""
    assert "ran" not in result.output
    assert record == []


def test_standalone_main_exits_2():
    """R8: standalone main with the extra keyword exits with code 2 via SystemExit."""
    cli = _make_cli()
    with pytest.raises(SystemExit) as excinfo:
        cli.main(["--count", "x"], prog_name="cli", collect_errors=True)
    assert excinfo.value.code == 2


# ---------------------------------------------------------------- R9


def test_no_such_option_not_collected():
    """R9: an unknown option is raised immediately, exactly as today."""
    runner = CliRunner()
    args = ["--count", "x", "--bogus"]
    base = runner.invoke(_make_cli(), args)
    res = runner.invoke(_make_cli({"collect_errors": True}), args)
    assert res.exit_code == base.exit_code == 2
    assert res.stderr == base.stderr
    assert "No such option" in res.stderr
    assert "--bogus" in res.stderr
    assert "Found" not in res.stderr

    with pytest.raises(click.NoSuchOption):
        _make_cli().main(args, standalone_mode=False, collect_errors=True)


def test_bad_option_usage_not_collected():
    """R9: an option missing its value raises BadOptionUsage immediately, as today."""
    runner = CliRunner()
    args = ["--count", "x", "--name"]
    base = runner.invoke(_make_cli(), args)
    res = runner.invoke(_make_cli({"collect_errors": True}), args)
    assert res.exit_code == base.exit_code == 2
    assert res.stderr == base.stderr
    assert "Found" not in res.stderr

    with pytest.raises(click.BadOptionUsage) as excinfo:
        _make_cli().main(args, standalone_mode=False, collect_errors=True)
    assert not isinstance(excinfo.value, click.MultipleParameterErrors)


# ---------------------------------------------------------------- R10


def _cli_with_callback(cb):
    @click.command()
    @click.option("--count", type=int)
    @click.option("--b", callback=cb)
    @click.option("--name", required=True)
    def cli(count, b, name):
        pass

    return cli


def test_plain_usage_error_propagates():
    """R10: a plain UsageError from a callback propagates; earlier recorded errors are discarded."""

    def cb(ctx, param, value):
        raise click.UsageError("plain problem")

    cli = _cli_with_callback(cb)
    with pytest.raises(click.UsageError) as excinfo:
        cli.main(["--count", "x", "--b", "1"], standalone_mode=False, collect_errors=True)
    assert type(excinfo.value) is click.UsageError
    assert excinfo.value.format_message() == "plain problem"


def test_abort_propagates():
    """R10: click.Abort from a callback propagates immediately."""

    def cb(ctx, param, value):
        raise click.Abort()

    cli = _cli_with_callback(cb)
    with pytest.raises(click.Abort):
        cli.main(["--count", "x", "--b", "1"], standalone_mode=False, collect_errors=True)


def test_non_click_exception_propagates():
    """R10: a non-click exception from a callback propagates immediately."""

    def cb(ctx, param, value):
        raise ValueError("boom")

    cli = _cli_with_callback(cb)
    with pytest.raises(ValueError, match="boom"):
        cli.main(["--count", "x", "--b", "1"], standalone_mode=False, collect_errors=True)


def test_exit_propagates():
    """R10: the exception click uses to exit (raised by ctx.exit) is not collected; main returns its exit code."""

    def cb(ctx, param, value):
        ctx.exit(3)

    cli = _cli_with_callback(cb)
    rv = cli.main(["--count", "x", "--b", "1"], standalone_mode=False, collect_errors=True)
    assert rv == 3


def test_help_wins_over_errors():
    """R10: --count x --help shows help and exits with code 0."""
    runner = CliRunner()
    base = runner.invoke(_make_cli(), ["--help"])
    res = runner.invoke(_make_cli({"collect_errors": True}), ["--count", "x", "--help"])
    assert res.exit_code == 0
    assert res.output == base.output
    assert res.output.startswith("Usage: cli [OPTIONS]")
    assert "Error" not in res.output


def test_version_wins_over_errors():
    """R10: an eager --version still prints and exits first."""

    @click.command(context_settings={"collect_errors": True})
    @click.option("--count", type=int)
    @click.option("--name", required=True)
    @click.version_option("1.0", prog_name="cli")
    def cli(count, name):
        pass

    res = CliRunner().invoke(cli, ["--count", "x", "--version"])
    assert res.exit_code == 0
    assert res.output == "cli, version 1.0\n"


# ---------------------------------------------------------------- R11


def test_resilient_parsing_unchanged():
    """R11: with resilient_parsing no error is collected or raised."""
    cli = _make_cli()
    base = cli.make_context("cli", ["--count", "x"], resilient_parsing=True)
    ctx = cli.make_context("cli", ["--count", "x"], resilient_parsing=True, collect_errors=True)
    assert ctx.collect_errors is True
    assert ctx.params == base.params


# ---------------------------------------------------------------- R12


def _group(group_settings=None, sub_settings=None, ran=None):
    @click.group(context_settings=group_settings or {})
    @click.option("--gcount", type=int)
    @click.option("--gname", required=True)
    def grp(gcount, gname):
        if ran is not None:
            ran.append("grp")

    @grp.command(context_settings=sub_settings or {})
    @click.option("--count", type=int)
    @click.option("--name", required=True)
    def sub(count, name):
        if ran is not None:
            ran.append("sub")

    return grp, sub


def test_group_errors_raised_before_subcommand():
    """R12: the group's own errors are collected and raised before the subcommand is parsed."""
    ran = []
    grp, sub = _group({"collect_errors": True}, ran=ran)
    with pytest.raises(click.MultipleParameterErrors) as excinfo:
        grp.main(["--gcount", "x", "sub", "--count", "y"], standalone_mode=False)
    e = excinfo.value
    assert e.ctx.command is grp
    assert [x.format_message() for x in e.errors] == [
        "Invalid value for '--gcount': 'x' is not a valid integer.",
        "Missing option '--gname'.",
    ]
    assert ran == []


def test_subcommand_errors_collected_in_sub_context():
    """R12, R1: a subcommand inherits collect_errors and collects in its own context."""
    ran = []
    grp, sub = _group({"collect_errors": True}, ran=ran)
    with pytest.raises(click.MultipleParameterErrors) as excinfo:
        grp.main(["--gname", "g", "sub", "--count", "y"], standalone_mode=False)
    e = excinfo.value
    assert e.ctx.command is sub
    assert e.ctx.collect_errors is True
    assert e.ctx.parent.command is grp
    assert [x.format_message() for x in e.errors] == [
        "Invalid value for '--count': 'y' is not a valid integer.",
        "Missing option '--name'.",
    ]


def test_group_and_sub_errors_not_merged():
    """R12, R5: one group error and one subcommand error are never merged."""
    grp, sub = _group({"collect_errors": True})
    with pytest.raises(click.BadParameter) as excinfo:
        grp.main(["--gcount", "x", "--gname", "g", "sub", "--count", "y", "--name", "n"],
                 standalone_mode=False)
    assert not isinstance(excinfo.value, click.MultipleParameterErrors)
    assert excinfo.value.format_message() == "Invalid value for '--gcount': 'x' is not a valid integer."


def test_subcommand_single_error_after_valid_group():
    """R12, R5: a single subcommand error is raised unchanged in the sub context."""
    grp, sub = _group({"collect_errors": True})
    with pytest.raises(click.BadParameter) as excinfo:
        grp.main(["--gname", "g", "sub", "--count", "y", "--name", "n"], standalone_mode=False)
    assert not isinstance(excinfo.value, click.MultipleParameterErrors)
    assert excinfo.value.ctx.command is sub


def test_subcommand_explicit_false_overrides_group():
    """R12, R1, R2: a subcommand with explicit collect_errors False stops at its first error."""
    grp, sub = _group({"collect_errors": True}, {"collect_errors": False})
    with pytest.raises(click.BadParameter) as excinfo:
        grp.main(["--gname", "g", "sub", "--count", "y"], standalone_mode=False)
    assert type(excinfo.value) is click.BadParameter
    assert excinfo.value.format_message() == "Invalid value for '--count': 'y' is not a valid integer."
    assert excinfo.value.ctx.collect_errors is False


def test_group_standalone_output():
    """R12, R8: standalone output for a subcommand's collected errors."""
    grp, sub = _group({"collect_errors": True})
    res = CliRunner().invoke(grp, ["--gname", "g", "sub", "--count", "y"])
    assert res.exit_code == 2
    assert res.stderr == (
        "Usage: grp sub [OPTIONS]\n"
        "Try 'grp sub --help' for help.\n"
        "\n"
        "Error: Found 2 problems:\n"
        "  - Invalid value for '--count': 'y' is not a valid integer.\n"
        "  - Missing option '--name'.\n"
    )


# ---------------------------------------------------------------- clarified wording (repair round)


def test_message_lines_joined_by_line_feed():
    """R7: header and error lines are joined by one line-feed character, no trailing newline."""
    err = click.MultipleParameterErrors([
        click.BadParameter("too big", param_hint="'--size'"),
        click.MissingParameter(param_hint="'--name'", param_type="option"),
    ])
    msg = err.format_message()
    assert "\r" not in msg
    assert msg.count("\n") == 2
    assert msg.split("\n") == [
        "Found 2 problems:",
        "  - Invalid value for '--size': too big",
        "  - Missing option '--name'.",
    ]


def test_message_one_error_header_literal():
    """R7, R6: one error gives the literal header 'Found 1 problems:'."""
    e1 = click.BadParameter("too big", param_hint="'--size'")
    err = click.MultipleParameterErrors([e1])
    expected = "Found 1 problems:\n  - Invalid value for '--size': too big"
    assert err.format_message() == expected
    assert err.message == expected
    assert str(err) == expected
    assert err.errors == [e1]


def test_empty_errors_allowed():
    """R6, R7: an empty iterable gives an empty .errors list and the message 'Found 0 problems:'."""
    err = click.MultipleParameterErrors([])
    assert err.errors == []
    assert isinstance(err.errors, list)
    assert err.format_message() == "Found 0 problems:"
    assert err.message == "Found 0 problems:"
    assert str(err) == "Found 0 problems:"

    err2 = click.MultipleParameterErrors(iter(()))
    assert err2.errors == []
    assert str(err2) == "Found 0 problems:"


def test_errors_from_tuple_and_generator():
    """R6: errors may be a tuple or any iterable; .errors is a list in the given order."""
    e1 = click.BadParameter("a", param_hint="'--a'")
    e2 = click.BadParameter("b", param_hint="'--b'")

    from_tuple = click.MultipleParameterErrors((e1, e2))
    assert isinstance(from_tuple.errors, list)
    assert len(from_tuple.errors) == 2
    assert from_tuple.errors[0] is e1 and from_tuple.errors[1] is e2

    from_gen = click.MultipleParameterErrors(x for x in [e2, e1])
    assert isinstance(from_gen.errors, list)
    assert len(from_gen.errors) == 2
    assert from_gen.errors[0] is e2 and from_gen.errors[1] is e1
    assert str(from_gen) == (
        "Found 2 problems:\n  - Invalid value for '--b': b\n  - Invalid value for '--a': a"
    )


def test_errors_is_a_new_list_copy():
    """R6: .errors is a new list, never the given object; later changes to the given list do not affect it."""
    e1 = click.BadParameter("a", param_hint="'--a'")
    e2 = click.BadParameter("b", param_hint="'--b'")
    given = [e1, e2]
    err = click.MultipleParameterErrors(given)
    assert err.errors is not given
    given.append(click.BadParameter("c"))
    given.pop(0)
    assert len(err.errors) == 2
    assert err.errors[0] is e1 and err.errors[1] is e2


def test_cmd_attribute():
    """R6: .cmd is ctx.command when a context is given and None otherwise."""
    e1 = click.BadParameter("a", param_hint="'--a'")
    assert click.MultipleParameterErrors([e1]).cmd is None
    command = click.Command("cli")
    ctx = click.Context(command)
    assert click.MultipleParameterErrors([e1], ctx=ctx).cmd is command


def test_raised_error_cmd_is_command():
    """R6, R5: when raised by click, .cmd is the command whose parameters failed."""
    cli = _make_cli()
    with pytest.raises(click.MultipleParameterErrors) as excinfo:
        cli.main(["--count", "x"], standalone_mode=False, collect_errors=True)
    assert excinfo.value.cmd is cli


def test_eager_invalid_param_collected_first():
    """R3: an eager parameter with an invalid value is collected in its first place and processing continues."""
    seen = []

    def track(ctx, param, value):
        seen.append(value)
        return value

    @click.command()
    @click.option("--count", type=int)
    @click.option("--level", type=int, is_eager=True)
    @click.option("--other", callback=track)
    @click.option("--name", required=True)
    def cli(count, level, other, name):
        pass

    with pytest.raises(click.MultipleParameterErrors) as excinfo:
        cli.main(["--count", "x", "--other", "o", "--level", "y"],
                 standalone_mode=False, collect_errors=True)
    assert [x.format_message() for x in excinfo.value.errors] == [
        "Invalid value for '--level': 'y' is not a valid integer.",
        "Invalid value for '--count': 'x' is not a valid integer.",
        "Missing option '--name'.",
    ]
    assert seen == ["o"]


def test_deprecation_warning_still_printed_when_collected():
    """R3, R8: the deprecation warning is printed as today, before the collected errors are reported."""

    def make(settings):
        @click.command(context_settings=settings)
        @click.option("--old", type=int, deprecated=True)
        @click.option("--name", required=True)
        def cli(old, name):
            pass

        return cli

    runner = CliRunner()
    base = runner.invoke(make({}), ["--old", "x", "--name", "n"])
    warning = base.stderr.split("Usage:")[0]
    assert warning.startswith("DeprecationWarning")

    res = runner.invoke(make({"collect_errors": True}), ["--old", "x"])
    assert res.exit_code == 2
    assert res.stderr == (
        warning
        + "Usage: cli [OPTIONS]\n"
        "Try 'cli --help' for help.\n"
        "\n"
        "Error: Found 2 problems:\n"
        "  - Invalid value for '--old': 'x' is not a valid integer.\n"
        "  - Missing option '--name'.\n"
    )


def _chain(ran):
    @click.group(chain=True, context_settings={"collect_errors": True})
    def grp():
        pass

    def mark(ctx, param, value):
        ran.append((ctx.command.name, value))
        return value

    @grp.command("a")
    @click.option("--count", type=int)
    @click.option("--name", required=True)
    def a(count, name):
        ran.append("run-a")

    @grp.command("b")
    @click.option("--mark", callback=mark)
    @click.option("--size", type=int)
    @click.option("--label", required=True)
    def b(mark, size, label):
        ran.append("run-b")

    return grp, a, b


def test_chain_first_subcommand_errors_raised_later_not_parsed():
    """R12, R5: in a chained group the first failing subcommand's errors are raised; later ones are never parsed."""
    ran = []
    grp, a, b = _chain(ran)
    with pytest.raises(click.MultipleParameterErrors) as excinfo:
        grp.main(["a", "--count", "x", "b", "--mark", "m", "--size", "z"], standalone_mode=False)
    e = excinfo.value
    assert e.ctx.command is a
    assert [x.format_message() for x in e.errors] == [
        "Invalid value for '--count': 'x' is not a valid integer.",
        "Missing option '--name'.",
    ]
    assert ran == []


def test_chain_errors_not_merged_across_subcommands():
    """R12, R5: one error in each chained subcommand is not merged; the first one is raised unchanged."""
    ran = []
    grp, a, b = _chain(ran)
    with pytest.raises(click.BadParameter) as excinfo:
        grp.main(["a", "--count", "x", "--name", "n", "b", "--mark", "m", "--size", "z", "--label", "l"],
                 standalone_mode=False)
    assert not isinstance(excinfo.value, click.MultipleParameterErrors)
    assert excinfo.value.format_message() == "Invalid value for '--count': 'x' is not a valid integer."
    assert excinfo.value.ctx.command is a
    assert ran == []


def test_chain_second_subcommand_errors_in_own_context():
    """R12: a later chained subcommand's errors are collected in its own context."""
    ran = []
    grp, a, b = _chain(ran)
    with pytest.raises(click.MultipleParameterErrors) as excinfo:
        grp.main(["a", "--count", "1", "--name", "n", "b", "--mark", "m", "--size", "z"],
                 standalone_mode=False)
    e = excinfo.value
    assert e.ctx.command is b
    assert [x.format_message() for x in e.errors] == [
        "Invalid value for '--size': 'z' is not a valid integer.",
        "Missing option '--label'.",
    ]
    assert ("b", "m") in ran
    assert "run-a" not in ran and "run-b" not in ran
