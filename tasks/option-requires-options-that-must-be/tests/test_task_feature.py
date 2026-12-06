import click
import pytest
from click.testing import CliRunner


def _echo_all(**kwargs):
    click.echo(" ".join(f"{k}={kwargs[k]}" for k in sorted(kwargs)))


def _key_cert_cli(**key_attrs):
    @click.command()
    @click.option("--key", **key_attrs)
    @click.option("--cert")
    def cli(key, cert):
        click.echo(f"{key} {cert}")

    return cli


USAGE_ERR = "Usage: cli [OPTIONS]\nTry 'cli --help' for help.\n\nError: {}\n"


# ---------------------------------------------------------------- R1


def test_requires_string_normalised_to_tuple():
    """R1: a single string is stored as a one-item tuple."""
    opt = click.Option(["--key"], requires="cert")
    assert opt.requires == ("cert",)
    assert isinstance(opt.requires, tuple)


def test_requires_list_normalised_to_tuple_in_order():
    """R1: a list of names is stored as a tuple in the same order."""
    opt = click.Option(["--key"], requires=["cert", "ca"])
    assert opt.requires == ("cert", "ca")
    assert isinstance(opt.requires, tuple)


def test_requires_tuple_input():
    """R1: a tuple of names is stored as the same tuple."""
    opt = click.Option(["--key"], requires=("cert", "ca"))
    assert opt.requires == ("cert", "ca")


def test_requires_none_and_empty_give_empty_tuple():
    """R1: None, an empty list and the default all give an empty tuple."""
    assert click.Option(["--a"], requires=None).requires == ()
    assert click.Option(["--b"], requires=[]).requires == ()
    assert click.Option(["--c"]).requires == ()


def test_click_option_decorator_accepts_requires():
    """R1: the click.option decorator passes requires through to the Option."""

    @click.command()
    @click.option("--key", requires=["cert"])
    @click.option("--cert")
    def cli(key, cert):
        pass

    key = next(p for p in cli.params if p.name == "key")
    cert = next(p for p in cli.params if p.name == "cert")
    assert key.requires == ("cert",)
    assert cert.requires == ()


def test_argument_does_not_accept_requires():
    """R1: click.Option accepts requires, click.Argument does not."""
    assert click.Option(["--key"], requires="cert").requires == ("cert",)
    with pytest.raises(TypeError):
        click.Argument(["name"], requires="cert")


def test_argument_decorator_rejects_requires_at_creation():
    """R1: click.argument with requires raises TypeError when the argument is created."""

    @click.command()
    @click.option("--key", requires="name")
    @click.argument("name")
    def ok(key, name):
        pass

    assert next(p for p in ok.params if p.name == "key").requires == ("name",)

    with pytest.raises(TypeError):

        @click.command()
        @click.argument("name", requires="cert")
        @click.option("--cert")
        def cli(name, cert):
            pass


def test_requires_keeps_duplicates_and_order():
    """R1: names are kept exactly as given, in order, duplicates not removed."""
    assert click.Option(["--key"], requires=["cert", "cert"]).requires == (
        "cert",
        "cert",
    )
    assert click.Option(["--key"], requires=["ca", "cert", "ca"]).requires == (
        "ca",
        "cert",
        "ca",
    )
    assert click.Option(["--key"], requires=["Cert"]).requires == ("Cert",)


# ---------------------------------------------------------------- R2


def test_option_requiring_itself_raises_value_error():
    """R2: requiring its own name raises ValueError with the exact message."""
    with pytest.raises(ValueError) as exc:
        click.Option(["--key"], requires="key")
    assert str(exc.value) == "An option cannot require itself."


def test_option_requiring_itself_in_list_raises_value_error():
    """R2: its own name inside a list of names is also rejected."""
    with pytest.raises(ValueError) as exc:
        click.Option(["--key"], requires=["cert", "key"])
    assert str(exc.value) == "An option cannot require itself."


def test_self_requirement_uses_parameter_name():
    """R1, R2: names are parameter names, so '--key-file' requiring 'key_file' is itself."""
    with pytest.raises(ValueError) as exc:
        click.Option(["--key-file"], requires="key_file")
    assert str(exc.value) == "An option cannot require itself."


def test_self_requirement_raised_at_declaration_with_decorator():
    """R2: the error happens when the decorator creates the option, before parsing."""
    with pytest.raises(ValueError) as exc:

        @click.command()
        @click.option("--key", requires="key")
        def cli(key):
            pass

    assert str(exc.value) == "An option cannot require itself."


# ---------------------------------------------------------------- R3


def test_example_unknown_and_self():
    """R2, R3: the third example of the task."""

    @click.command()
    @click.option("--key", requires="nope")
    def cli(key):
        pass

    with pytest.raises(TypeError) as exc:
        cli.make_context("cli", [])
    assert str(exc.value) == "Option '--key' requires unknown parameter 'nope'."

    with pytest.raises(ValueError) as exc2:
        click.Option(["--key"], requires="key")
    assert str(exc2.value) == "An option cannot require itself."


def test_unknown_parameter_when_option_given():
    """R3: unknown name raises TypeError also when the option is given."""

    @click.command()
    @click.option("--key", requires="nope")
    def cli(key):
        pass

    with pytest.raises(TypeError) as exc:
        cli.make_context("cli", ["--key", "k"])
    assert str(exc.value) == "Option '--key' requires unknown parameter 'nope'."


def test_unknown_parameter_with_resilient_parsing():
    """R3, R10: the unknown-name TypeError is raised even with resilient parsing."""

    @click.command()
    @click.option("--key", requires="nope")
    def cli(key):
        pass

    with pytest.raises(TypeError) as exc:
        cli.make_context("cli", [], resilient_parsing=True)
    assert str(exc.value) == "Option '--key' requires unknown parameter 'nope'."


def test_unknown_parameter_through_main_not_usage_error():
    """R3: through Command.main the error stays a TypeError, not a usage error."""

    @click.command()
    @click.option("--key", requires="nope")
    def cli(key):
        pass

    with pytest.raises(TypeError) as exc:
        cli.main([], prog_name="cli", standalone_mode=False)
    assert not isinstance(exc.value, click.UsageError)
    assert str(exc.value) == "Option '--key' requires unknown parameter 'nope'."


def test_unknown_parameter_through_cli_runner():
    """R3: CliRunner.invoke reports the TypeError as the exception, not exit code 2."""

    @click.command()
    @click.option("--key", requires="nope")
    def cli(key):
        click.echo("ran")

    result = CliRunner().invoke(cli, [])
    assert isinstance(result.exception, TypeError)
    assert str(result.exception) == "Option '--key' requires unknown parameter 'nope'."
    assert result.exit_code != 2
    assert "ran" not in result.output


def test_unknown_parameter_reports_unknown_name_among_known():
    """R3: one unknown name among known ones is reported by its name."""

    @click.command()
    @click.option("--key", requires=["cert", "missing_one"])
    @click.option("--cert")
    def cli(key, cert):
        pass

    with pytest.raises(TypeError) as exc:
        cli.make_context("cli", ["--key", "k", "--cert", "c"])
    assert str(exc.value) == "Option '--key' requires unknown parameter 'missing_one'."


def test_unknown_parameter_named_by_first_opt():
    """R3, R4: the option in the TypeError message is its first declared option string."""

    @click.command()
    @click.option("-k", "--key", requires="nope")
    def cli(key):
        pass

    with pytest.raises(TypeError) as exc:
        cli.make_context("cli", [])
    assert str(exc.value) == "Option '-k' requires unknown parameter 'nope'."


def test_parameter_of_parent_group_is_unknown():
    """R3: names must be parameters of the same command, not of a parent group."""

    @click.group()
    @click.option("--cert")
    def cli(cert):
        pass

    @cli.command()
    @click.option("--key", requires="cert")
    def sub(key):
        pass

    with pytest.raises(TypeError) as exc:
        cli.main(["sub"], prog_name="cli", standalone_mode=False)
    assert str(exc.value) == "Option '--key' requires unknown parameter 'cert'."


def test_subcommand_unknown_name_only_when_subcommand_parsed():
    """R3, R9: a subcommand's unknown name is not reported while the group is parsed."""

    @click.group()
    @click.option("--key", requires="cert")
    @click.option("--cert")
    def cli(key, cert):
        pass

    @cli.command()
    @click.option("--opt", requires="nope")
    def sub(opt):
        pass

    # The group's own parse completes (its own requirement is met).
    ctx = cli.make_context("cli", ["--key", "k", "--cert", "c", "sub"])
    assert ctx.params == {"key": "k", "cert": "c"}

    # Making the subcommand's own context reports the unknown name.
    with pytest.raises(TypeError) as exc:
        sub.make_context("sub", [], parent=ctx)
    assert str(exc.value) == "Option '--opt' requires unknown parameter 'nope'."

    # Through the whole group the TypeError is raised when 'sub' is parsed.
    with pytest.raises(TypeError) as exc2:
        cli.main(["--cert", "c", "sub"], prog_name="cli", standalone_mode=False)
    assert str(exc2.value) == "Option '--opt' requires unknown parameter 'nope'."


def test_group_parse_without_subcommand_ignores_subcommand_options():
    """R3, R9: a group checks only its own options, so the group alone parses."""

    @click.group(invoke_without_command=True)
    @click.option("--key", requires="cert")
    @click.option("--cert")
    def cli(key, cert):
        click.echo(f"group {key} {cert}")

    @cli.command()
    @click.option("--opt", requires="nope")
    def sub(opt):
        pass

    result = CliRunner().invoke(cli, ["--key", "k", "--cert", "c"])
    assert result.exception is None
    assert result.exit_code == 0
    assert result.output == "group k c\n"

    result2 = CliRunner().invoke(cli, ["--key", "k"])
    assert result2.exit_code == 2
    assert result2.output.endswith("Error: Option '--key' requires '--cert'.\n")


def test_argument_name_is_a_known_parameter():
    """R1, R3: requires may name an argument of the same command."""

    @click.command()
    @click.option("--key", requires="cert")
    @click.argument("cert")
    def cli(key, cert):
        click.echo(f"{key} {cert}")

    result = CliRunner().invoke(cli, ["--key", "k", "c"])
    assert result.exception is None
    assert result.exit_code == 0
    assert result.output == "k c\n"


# ---------------------------------------------------------------- R7 / examples


def test_example_missing_required_option():
    """R7: the first example of the task, exact output and exit code 2."""
    cli = _key_cert_cli(requires="cert")
    result = CliRunner().invoke(cli, ["--key", "k"])
    assert result.exit_code == 2
    assert result.output == USAGE_ERR.format("Option '--key' requires '--cert'.")


def test_example_both_neither_and_default():
    """R5, R6, R12: the second example of the task."""
    cli = _key_cert_cli(default="dk", requires="cert")
    runner = CliRunner()
    r1 = runner.invoke(cli, ["--key", "k", "--cert", "c"])
    r2 = runner.invoke(cli, [])
    r3 = runner.invoke(cli, ["--cert", "c"])
    assert (r1.exit_code, r1.output) == (0, "k c\n")
    assert (r2.exit_code, r2.output) == (0, "dk None\n")
    assert (r3.exit_code, r3.output) == (0, "dk c\n")


def test_example_attribute_and_info_dict():
    """R1, R11: the fourth example of the task."""
    opt = click.Option(["--key"], requires="cert")
    assert opt.requires == ("cert",)
    assert opt.to_info_dict()["requires"] == ["cert"]
    plain = click.Option(["--plain"])
    assert plain.requires == ()
    assert "requires" not in plain.to_info_dict()


def test_usage_error_standalone_false_attached_to_context():
    """R7: outside standalone mode a click.UsageError with the exact message is raised."""
    cli = _key_cert_cli(requires="cert")
    with pytest.raises(click.UsageError) as exc:
        cli.main(["--key", "k"], prog_name="cli", standalone_mode=False)
    assert exc.value.format_message() == "Option '--key' requires '--cert'."
    assert exc.value.ctx is not None
    assert exc.value.ctx.command is cli
    assert exc.value.exit_code == 2


def test_usage_error_from_make_context():
    """R7: Command.make_context raises the UsageError."""
    cli = _key_cert_cli(requires="cert")
    with pytest.raises(click.UsageError) as exc:
        cli.make_context("cli", ["--key", "k"])
    assert exc.value.format_message() == "Option '--key' requires '--cert'."


def test_callback_not_run_on_error():
    """R7, R9: the command callback does not run when the requirement fails."""
    calls = []

    @click.command()
    @click.option("--key", requires="cert")
    @click.option("--cert")
    def cli(key, cert):
        calls.append((key, cert))

    result = CliRunner().invoke(cli, ["--key", "k"])
    assert result.exit_code == 2
    assert calls == []


def test_usage_error_in_subcommand_shows_subcommand_usage():
    """R7: the error is attached to the subcommand's context."""

    @click.group()
    def cli():
        pass

    @cli.command()
    @click.option("--key", requires="cert")
    @click.option("--cert")
    def sub(key, cert):
        click.echo("ran")

    result = CliRunner().invoke(cli, ["sub", "--key", "k"])
    assert result.exit_code == 2
    assert result.output == (
        "Usage: cli sub [OPTIONS]\n"
        "Try 'cli sub --help' for help.\n"
        "\n"
        "Error: Option '--key' requires '--cert'.\n"
    )


def test_multiple_names_all_given_runs():
    """R6, R7: all required names supplied runs the command normally."""

    @click.command()
    @click.option("--key", requires=["cert", "ca"])
    @click.option("--cert")
    @click.option("--ca")
    def cli(key, cert, ca):
        click.echo(f"{key} {cert} {ca}")

    result = CliRunner().invoke(cli, ["--key", "k", "--cert", "c", "--ca", "a"])
    assert result.exit_code == 0
    assert result.output == "k c a\n"


def test_second_required_name_missing():
    """R7, R8: when one of two names is given, the other one is reported."""

    @click.command()
    @click.option("--key", requires=["cert", "ca"])
    @click.option("--cert")
    @click.option("--ca")
    def cli(key, cert, ca):
        pass

    result = CliRunner().invoke(cli, ["--key", "k", "--cert", "c"])
    assert result.exit_code == 2
    assert result.output == USAGE_ERR.format("Option '--key' requires '--ca'.")


# ---------------------------------------------------------------- R4


def test_option_named_by_first_declared_string_when_short_given():
    """R4: the option is named by its first declared string even if '-k' is used."""

    @click.command()
    @click.option("--key", "-k", requires="cert")
    @click.option("--cert")
    def cli(key, cert):
        pass

    result = CliRunner().invoke(cli, ["-k", "x"])
    assert result.exit_code == 2
    assert result.output == USAGE_ERR.format("Option '--key' requires '--cert'.")


def test_option_named_by_short_when_declared_first():
    """R4: the first entry of Option.opts is used, even a short one."""

    @click.command()
    @click.option("-k", "--key", requires="cert")
    @click.option("-c", "--cert")
    def cli(key, cert):
        pass

    result = CliRunner().invoke(cli, ["--key", "x"])
    assert result.exit_code == 2
    assert result.output == USAGE_ERR.format("Option '-k' requires '-c'.")


def test_required_argument_named_by_metavar():
    """R4, R6, R7: a missing optional argument is named by its upper-case name."""

    @click.command()
    @click.option("--key", requires="cert")
    @click.argument("cert", required=False)
    def cli(key, cert):
        pass

    result = CliRunner().invoke(cli, ["--key", "k"])
    assert result.exit_code == 2
    assert result.output.endswith("Error: Option '--key' requires 'CERT'.\n")
    assert result.output.startswith("Usage: cli [OPTIONS] [CERT]\n")


def test_required_argument_named_by_custom_metavar():
    """R4: an argument with a metavar is named by that metavar."""

    @click.command()
    @click.option("--key", requires="cert")
    @click.argument("cert", required=False, metavar="CERTFILE")
    def cli(key, cert):
        pass

    result = CliRunner().invoke(cli, ["--key", "k"])
    assert result.exit_code == 2
    assert result.output.endswith("Error: Option '--key' requires 'CERTFILE'.\n")


def test_bool_flag_named_by_primary_when_secondary_given():
    """R4, R5: '--quiet' of '--verbose/--quiet' is explicit and named '--verbose'."""

    @click.command()
    @click.option("--verbose/--quiet", requires="cert")
    @click.option("--cert")
    def cli(verbose, cert):
        click.echo(f"{verbose} {cert}")

    result = CliRunner().invoke(cli, ["--quiet"])
    assert result.exit_code == 2
    assert result.output == USAGE_ERR.format("Option '--verbose' requires '--cert'.")


def test_bool_flag_primary_given():
    """R4, R5: '--verbose' given without its requirement fails."""

    @click.command()
    @click.option("--verbose/--quiet", requires="cert")
    @click.option("--cert")
    def cli(verbose, cert):
        pass

    result = CliRunner().invoke(cli, ["--verbose"])
    assert result.exit_code == 2
    assert result.output == USAGE_ERR.format("Option '--verbose' requires '--cert'.")


def test_required_bool_flag_named_by_first_opt():
    """R4, R7: a required boolean flag is named by its first option string."""

    @click.command()
    @click.option("--key", requires="force")
    @click.option("--force/--no-force")
    def cli(key, force):
        pass

    result = CliRunner().invoke(cli, ["--key", "k"])
    assert result.exit_code == 2
    assert result.output == USAGE_ERR.format("Option '--key' requires '--force'.")


# ---------------------------------------------------------------- R5


def test_bool_flag_not_given_is_not_checked():
    """R5: a flag that only has its default is not checked."""

    @click.command()
    @click.option("--verbose/--quiet", default=True, requires="cert")
    @click.option("--cert")
    def cli(verbose, cert):
        click.echo(f"{verbose} {cert}")

    result = CliRunner().invoke(cli, [])
    assert result.exit_code == 0
    assert result.output == "True None\n"


def test_option_from_environment_is_checked():
    """R5, R7: an option supplied through its environment variable is checked."""
    cli = _key_cert_cli(envvar="TEST_REQ_KEY", requires="cert")
    result = CliRunner().invoke(cli, [], env={"TEST_REQ_KEY": "k"})
    assert result.exit_code == 2
    assert result.output == USAGE_ERR.format("Option '--key' requires '--cert'.")


def test_option_from_auto_envvar_is_checked():
    """R5: an option supplied through auto_envvar_prefix is checked."""
    cli = _key_cert_cli(requires="cert")
    result = CliRunner().invoke(
        cli, [], env={"REQT_KEY": "k"}, auto_envvar_prefix="REQT"
    )
    assert result.exit_code == 2
    assert "Error: Option '--key' requires '--cert'.\n" in result.output


def test_option_from_prompt_is_checked():
    """R5, R7: an option whose value comes from a prompt is checked."""
    cli = _key_cert_cli(prompt=True, requires="cert")
    result = CliRunner().invoke(cli, [], input="k\n")
    assert result.exit_code == 2
    assert result.output.endswith(
        "Usage: cli [OPTIONS]\nTry 'cli --help' for help.\n\n"
        "Error: Option '--key' requires '--cert'.\n"
    )


def test_option_from_default_map_is_not_checked():
    """R5: an option whose value comes from the default map is not checked."""
    cli = _key_cert_cli(requires="cert")
    result = CliRunner().invoke(cli, [], default_map={"key": "mk"})
    assert result.exit_code == 0
    assert result.output == "mk None\n"


def test_option_with_default_not_given_is_not_checked():
    """R5: a non-None default alone does not trigger the check."""
    cli = _key_cert_cli(default="dk", requires="cert")
    result = CliRunner().invoke(cli, [])
    assert result.exit_code == 0
    assert result.output == "dk None\n"


def test_multiple_option_given_is_checked():
    """R5, R7: a multiple option given on the command line is checked."""

    @click.command()
    @click.option("--key", multiple=True, requires="cert")
    @click.option("--cert")
    def cli(key, cert):
        pass

    result = CliRunner().invoke(cli, ["--key", "a", "--key", "b"])
    assert result.exit_code == 2
    assert result.output == USAGE_ERR.format("Option '--key' requires '--cert'.")


def test_count_option_given_is_checked():
    """R5, R7: a count option given on the command line is checked."""

    @click.command()
    @click.option("-v", "--verbose", count=True, requires="cert")
    @click.option("--cert")
    def cli(verbose, cert):
        pass

    result = CliRunner().invoke(cli, ["-vv"])
    assert result.exit_code == 2
    assert result.output == USAGE_ERR.format("Option '-v' requires '--cert'.")


# ---------------------------------------------------------------- R6


def test_empty_string_satisfies_requirement():
    """R6: '--cert ""' on the command line counts as present."""
    cli = _key_cert_cli(requires="cert")
    result = CliRunner().invoke(cli, ["--key", "k", "--cert", ""])
    assert result.exit_code == 0
    assert result.output == "k \n"


def test_required_value_from_default_does_not_satisfy():
    """R6, R7: a value that only comes from default= counts as missing."""

    @click.command()
    @click.option("--key", requires="cert")
    @click.option("--cert", default="dc")
    def cli(key, cert):
        click.echo("ran")

    result = CliRunner().invoke(cli, ["--key", "k"])
    assert result.exit_code == 2
    assert result.output == USAGE_ERR.format("Option '--key' requires '--cert'.")


def test_required_value_from_environment_satisfies():
    """R6: a required option supplied through its environment variable is present."""

    @click.command()
    @click.option("--key", requires="cert")
    @click.option("--cert", envvar="TEST_REQ_CERT")
    def cli(key, cert):
        click.echo(f"{key} {cert}")

    result = CliRunner().invoke(cli, ["--key", "k"], env={"TEST_REQ_CERT": "ec"})
    assert result.exit_code == 0
    assert result.output == "k ec\n"


def test_required_value_from_default_map_satisfies():
    """R6: a required option supplied through the default map is present."""
    cli = _key_cert_cli(requires="cert")
    result = CliRunner().invoke(cli, ["--key", "k"], default_map={"cert": "mc"})
    assert result.exit_code == 0
    assert result.output == "k mc\n"


def test_required_default_map_entry_none_satisfies():
    """R6: a default_map entry whose value is None still counts as present."""
    cli = _key_cert_cli(requires="cert")
    result = CliRunner().invoke(cli, ["--key", "k"], default_map={"cert": None})
    assert result.exception is None
    assert result.exit_code == 0
    assert result.output == "k None\n"


def test_required_param_without_exposed_value_given_satisfies():
    """R6: a required option with expose_value=False given on the command line is present."""

    @click.command()
    @click.option("--key", requires="cert")
    @click.option("--cert", expose_value=False)
    def cli(key):
        click.echo(f"ran {key}")

    result = CliRunner().invoke(cli, ["--key", "k", "--cert", "c"])
    assert result.exception is None
    assert result.exit_code == 0
    assert result.output == "ran k\n"


def test_required_param_without_exposed_value_missing():
    """R6, R7: a required option with expose_value=False not given is missing."""

    @click.command()
    @click.option("--key", requires="cert")
    @click.option("--cert", expose_value=False)
    def cli(key):
        click.echo("ran")

    result = CliRunner().invoke(cli, ["--key", "k"])
    assert result.exit_code == 2
    assert result.output == USAGE_ERR.format("Option '--key' requires '--cert'.")


def test_checked_option_without_exposed_value_is_checked():
    """R5, R6, R7: an explicitly given option with expose_value=False is still checked."""

    @click.command()
    @click.option("--key", requires="cert", expose_value=False)
    @click.option("--cert")
    def cli(cert):
        click.echo(f"ran {cert}")

    runner = CliRunner()
    bad = runner.invoke(cli, ["--key", "k"])
    assert bad.exit_code == 2
    assert bad.output == USAGE_ERR.format("Option '--key' requires '--cert'.")
    good = runner.invoke(cli, ["--key", "k", "--cert", "c"])
    assert good.exit_code == 0
    assert good.output == "ran c\n"


def test_shared_name_feature_switch_given_satisfies():
    """R6: a name shared by feature-switch flags is present when one of them is given."""

    @click.command()
    @click.option("--key", requires="transform")
    @click.option("--upper", "transform", flag_value="upper")
    @click.option("--lower", "transform", flag_value="lower")
    def cli(key, transform):
        click.echo(f"{key} {transform}")

    runner = CliRunner()
    for flag in ("--upper", "--lower"):
        result = runner.invoke(cli, ["--key", "k", flag])
        assert result.exception is None
        assert result.exit_code == 0
        assert result.output == f"k {flag[2:]}\n"


def test_shared_name_feature_switch_missing():
    """R6, R7: a shared name with no switch given is missing (which flag is named is not checked)."""

    @click.command()
    @click.option("--key", requires="transform")
    @click.option("--upper", "transform", flag_value="upper")
    @click.option("--lower", "transform", flag_value="lower")
    def cli(key, transform):
        click.echo("ran")

    result = CliRunner().invoke(cli, ["--key", "k"])
    assert result.exit_code == 2
    assert result.output.startswith("Usage: cli [OPTIONS]\nTry 'cli --help' for help.\n\n")
    last = result.output.splitlines()[-1]
    assert last in (
        "Error: Option '--key' requires '--upper'.",
        "Error: Option '--key' requires '--lower'.",
    )
    assert "ran" not in result.output


def test_required_value_from_prompt_satisfies():
    """R6, R9: a required option filled by a prompt is present."""

    @click.command()
    @click.option("--key", requires="cert")
    @click.option("--cert", prompt=True)
    def cli(key, cert):
        click.echo(f"got {key} {cert}")

    result = CliRunner().invoke(cli, ["--key", "k"], input="pc\n")
    assert result.exit_code == 0
    assert result.output.endswith("got k pc\n")


def test_required_argument_given_satisfies():
    """R6: an optional argument given on the command line is present."""

    @click.command()
    @click.option("--key", requires="cert")
    @click.argument("cert", required=False)
    def cli(key, cert):
        click.echo(f"{key} {cert}")

    result = CliRunner().invoke(cli, ["--key", "k", "c"])
    assert result.exit_code == 0
    assert result.output == "k c\n"


def test_required_flag_given_by_off_switch_satisfies():
    """R6: a required flag given as '--no-force' is present."""

    @click.command()
    @click.option("--key", requires="force")
    @click.option("--force/--no-force")
    def cli(key, force):
        click.echo(f"{key} {force}")

    result = CliRunner().invoke(cli, ["--key", "k", "--no-force"])
    assert result.exit_code == 0
    assert result.output == "k False\n"


# ---------------------------------------------------------------- R8


def test_reported_name_follows_params_order_not_requires_order():
    """R8: the task's example: '--x' requiring ['b', 'a'] reports '--a'."""

    @click.command()
    @click.option("--a")
    @click.option("--b")
    @click.option("--x", requires=["b", "a"])
    def cli(a, b, x):
        pass

    result = CliRunner().invoke(cli, ["--x", "1"])
    assert result.exit_code == 2
    assert result.output == USAGE_ERR.format("Option '--x' requires '--a'.")


def test_reported_name_params_order_explicit_command():
    """R8: with params built by hand, the first missing name in Command.params wins."""

    def cb(**kw):
        pass

    cli = click.Command(
        "cli",
        callback=cb,
        params=[
            click.Option(["--x"], requires=["a", "b"]),
            click.Option(["--b"]),
            click.Option(["--a"]),
        ],
    )
    result = CliRunner().invoke(cli, ["--x", "1"])
    assert result.exit_code == 2
    assert result.output == USAGE_ERR.format("Option '--x' requires '--b'.")


def test_first_failing_option_in_params_order():
    """R8: when two options fail, the one declared first is reported."""

    def cb(**kw):
        pass

    cli = click.Command(
        "cli",
        callback=cb,
        params=[
            click.Option(["--q"]),
            click.Option(["--second"], requires="q"),
            click.Option(["--first"], requires="p"),
            click.Option(["--p"]),
        ],
    )
    # --first appears earlier on the command line but later in Command.params.
    result = CliRunner().invoke(cli, ["--first", "1", "--second", "2"])
    assert result.exit_code == 2
    assert result.output == USAGE_ERR.format("Option '--second' requires '--q'.")


def test_only_one_error_reported():
    """R8: only one error message is printed."""

    @click.command()
    @click.option("--a", requires="c")
    @click.option("--b", requires="d")
    @click.option("--c")
    @click.option("--d")
    def cli(a, b, c, d):
        pass

    result = CliRunner().invoke(cli, ["--b", "1", "--a", "2"])
    assert result.exit_code == 2
    assert result.output == USAGE_ERR.format("Option '--a' requires '--c'.")
    assert result.output.count("Error:") == 1


# ---------------------------------------------------------------- R9


def test_missing_parameter_error_wins():
    """R9: an existing missing-parameter error is reported instead."""

    @click.command()
    @click.option("--key", requires="cert")
    @click.option("--cert")
    @click.option("--name", required=True)
    def cli(key, cert, name):
        pass

    result = CliRunner().invoke(cli, ["--key", "k"])
    assert result.exit_code == 2
    assert result.output == USAGE_ERR.format("Missing option '--name'.")


def test_bad_parameter_error_wins():
    """R9: a conversion error is reported instead."""

    @click.command()
    @click.option("--key", requires="cert")
    @click.option("--cert")
    @click.option("--n", type=int)
    def cli(key, cert, n):
        pass

    result = CliRunner().invoke(cli, ["--key", "k", "--n", "x"])
    assert result.exit_code == 2
    assert "requires" not in result.output
    assert "Invalid value for '--n'" in result.output


def test_help_exits_first():
    """R9: eager --help exits before the check."""
    cli = _key_cert_cli(requires="cert")
    result = CliRunner().invoke(cli, ["--key", "k", "--help"])
    assert result.exit_code == 0
    assert result.output.startswith("Usage: cli [OPTIONS]\n")
    assert "Error" not in result.output


def test_version_exits_first():
    """R9: eager --version exits before the check."""

    @click.command()
    @click.option("--key", requires="cert")
    @click.option("--cert")
    @click.version_option("1.2.3", prog_name="cli")
    def cli(key, cert):
        pass

    result = CliRunner().invoke(cli, ["--key", "k", "--version"])
    assert result.exit_code == 0
    assert result.output == "cli, version 1.2.3\n"


def test_parameter_callbacks_run_before_check():
    """R9: parameter callbacks run before the requires check."""

    def show(ctx, param, value):
        if value is not None:
            click.echo(f"callback {value}")
        return value

    @click.command()
    @click.option("--key", requires="cert", callback=show)
    @click.option("--cert")
    def cli(key, cert):
        click.echo("ran")

    result = CliRunner().invoke(cli, ["--key", "k"])
    assert result.exit_code == 2
    assert result.output == "callback k\n" + USAGE_ERR.format(
        "Option '--key' requires '--cert'."
    )


def test_converted_value_still_checked_by_source():
    """R6, R9: the check uses the source; a callback returning None does not hide the option."""

    @click.command()
    @click.option("--key", requires="cert", callback=lambda c, p, v: None)
    @click.option("--cert")
    def cli(key, cert):
        click.echo("ran")

    result = CliRunner().invoke(cli, ["--key", "k"])
    assert result.exit_code == 2
    assert result.output == USAGE_ERR.format("Option '--key' requires '--cert'.")


def test_group_checks_own_options_before_subcommand():
    """R7, R9: a group checks its options before resolving the subcommand."""
    ran = []

    @click.group()
    @click.option("--key", requires="cert")
    @click.option("--cert")
    def cli(key, cert):
        ran.append("group")

    @cli.command()
    def sub():
        ran.append("sub")

    result = CliRunner().invoke(cli, ["--key", "k", "sub"])
    assert result.exit_code == 2
    assert result.output == (
        "Usage: cli [OPTIONS] COMMAND [ARGS]...\n"
        "Try 'cli --help' for help.\n"
        "\n"
        "Error: Option '--key' requires '--cert'.\n"
    )
    assert ran == []


def test_group_check_before_unknown_subcommand():
    """R9: the requires error wins over an unknown subcommand name."""

    @click.group()
    @click.option("--key", requires="cert")
    @click.option("--cert")
    def cli(key, cert):
        pass

    @cli.command()
    def sub():
        pass

    result = CliRunner().invoke(cli, ["--key", "k", "nosuch"])
    assert result.exit_code == 2
    assert "Error: Option '--key' requires '--cert'.\n" in result.output
    assert "No such command" not in result.output


def test_group_with_requirement_satisfied_runs_subcommand():
    """R6, R9: a group whose requirement is met runs the subcommand."""

    @click.group()
    @click.option("--key", requires="cert")
    @click.option("--cert")
    def cli(key, cert):
        click.echo(f"group {key} {cert}")

    @cli.command()
    def sub():
        click.echo("sub")

    result = CliRunner().invoke(cli, ["--key", "k", "--cert", "c", "sub"])
    assert result.exit_code == 0
    assert result.output == "group k c\nsub\n"


# ---------------------------------------------------------------- R10


def test_resilient_parsing_skips_usage_error():
    """R10: with resilient parsing, no error is raised for a missing requirement."""
    cli = _key_cert_cli(requires="cert")
    ctx = cli.make_context("cli", ["--key", "k"], resilient_parsing=True)
    assert ctx.params["key"] == "k"
    assert ctx.params["cert"] is None


def test_shell_completion_not_broken():
    """R10: shell completion still works when a requirement is missing."""
    from click.shell_completion import ShellComplete

    @click.command()
    @click.option("--key", requires="cert")
    @click.option("--cert")
    @click.option("--color", type=click.Choice(["red", "green"]))
    def cli(key, cert, color):
        pass

    comp = ShellComplete(cli, {}, "cli", "_CLI_COMPLETE")
    items = comp.get_completions(["--key", "k", "--color"], "")
    assert [c.value for c in items] == ["red", "green"]


# ---------------------------------------------------------------- R11


def test_info_dict_has_requires_list_in_order():
    """R11: the info dict holds the names as a list, in order."""
    opt = click.Option(["--key"], requires=["cert", "ca"])
    info = opt.to_info_dict()
    assert info["requires"] == ["cert", "ca"]
    assert isinstance(info["requires"], list)


def test_info_dict_without_requires_is_unchanged():
    """R11, R12: requires=None or [] gives exactly the same dict as no requires."""
    base = click.Option(["--plain"], default="x", help="h").to_info_dict()
    none = click.Option(["--plain"], default="x", help="h", requires=None)
    empty = click.Option(["--plain"], default="x", help="h", requires=[])
    assert none.to_info_dict() == base
    assert empty.to_info_dict() == base
    assert "requires" not in base


def test_info_dict_only_extra_key_is_requires():
    """R11: adding requires only adds the 'requires' key."""
    base = click.Option(["--key"], default="x").to_info_dict()
    info = click.Option(["--key"], default="x", requires="cert").to_info_dict()
    extra = dict(info)
    assert extra.pop("requires") == ["cert"]
    assert extra == base


def test_command_and_context_info_dict():
    """R11: Command and Context info dicts include requires only on that option."""

    @click.command()
    @click.option("--key", requires=["cert", "name"])
    @click.option("--cert")
    @click.argument("name")
    def cli(key, cert, name):
        pass

    ctx = click.Context(cli)
    for info in (cli.to_info_dict(ctx), ctx.to_info_dict()["command"]):
        params = {p["name"]: p for p in info["params"]}
        assert params["key"]["requires"] == ["cert", "name"]
        assert "requires" not in params["cert"]
        assert "requires" not in params["name"]
        assert params["name"]["param_type_name"] == "argument"


# ---------------------------------------------------------------- R12


def test_help_text_unchanged_by_requires():
    """R12: requires never changes help text."""

    def make(**key_attrs):
        @click.command()
        @click.option("--key", help="The key.", **key_attrs)
        @click.option("--cert", help="The cert.")
        def cli(key, cert):
            pass

        return cli

    runner = CliRunner()
    plain = runner.invoke(make(), ["--help"])
    with_req = runner.invoke(make(requires="cert"), ["--help"])
    with_none = runner.invoke(make(requires=None), ["--help"])
    assert with_req.output == plain.output
    assert with_none.output == plain.output
    assert "required" not in with_req.output


def test_requires_does_not_make_parameter_required():
    """R12: the required option is not made required on its own."""
    cli = _key_cert_cli(requires="cert")
    result = CliRunner().invoke(cli, [])
    assert result.exit_code == 0
    assert result.output == "None None\n"
    cert = next(p for p in cli.params if p.name == "cert")
    assert cert.required is False


def test_requires_none_behaves_as_before():
    """R12: explicit requires=None keeps errors, sources and results unchanged."""

    def make(**attrs):
        @click.command()
        @click.option("--key", **attrs)
        @click.option("--n", type=int)
        def cli(key, n):
            click.echo(f"{key} {n}")

        return cli

    runner = CliRunner()
    for args in (["--key", "k"], [], ["--n", "x"], ["--bogus"]):
        a = runner.invoke(make(), args)
        b = runner.invoke(make(requires=None), args)
        c = runner.invoke(make(requires=[]), args)
        assert (a.exit_code, a.output) == (b.exit_code, b.output)
        assert (a.exit_code, a.output) == (c.exit_code, c.output)

    ctx = make(requires=None).make_context("cli", ["--key", "k"])
    assert ctx.get_parameter_source("key") == click.core.ParameterSource.COMMANDLINE
    assert ctx.get_parameter_source("n") == click.core.ParameterSource.DEFAULT
    assert ctx.params == {"key": "k", "n": None}
