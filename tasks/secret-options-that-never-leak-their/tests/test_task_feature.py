import warnings

import click
from click.testing import CliRunner


def _run(cli, args=(), **kwargs):
    return CliRunner().invoke(cli, list(args), **kwargs)


def test_secret_parameter_default_false():
    """R1: Option accepts secret, defaults to False, stored as attribute."""
    opt = click.Option(["--token"])
    assert opt.secret is False
    opt2 = click.Option(["--token"], secret=True)
    assert opt2.secret is True
    opt3 = click.Option(["--token"], secret=False)
    assert opt3.secret is False


def test_example_help_hides_default():
    """R2: example - default hidden in help even with show_default=True."""

    @click.command()
    @click.option(
        "--token", default="abc123", show_default=True, secret=True, help="API token."
    )
    def cli(token):
        pass

    result = _run(cli, ["--help"])
    assert result.exit_code == 0
    assert result.output == (
        "Usage: cli [OPTIONS]\n"
        "\n"
        "Options:\n"
        "  --token TEXT  API token.\n"
        "  --help        Show this message and exit.\n"
    )


def test_help_hides_string_show_default():
    """R2: a string show_default is not shown for a secret option."""

    @click.command()
    @click.option(
        "--token", default="abc123", show_default="the usual", secret=True, help="T."
    )
    def cli(token):
        pass

    result = _run(cli, ["--help"])
    assert result.exit_code == 0
    assert "default" not in result.output
    assert "the usual" not in result.output
    assert "abc123" not in result.output
    assert "--token TEXT" in result.output


def test_help_hides_context_show_default():
    """R2: Context.show_default=True does not show a secret option's default."""

    @click.command(context_settings={"show_default": True})
    @click.option("--token", default="abc123", secret=True, help="T.")
    @click.option("--name", default="bob", help="N.", secret=False)
    def cli(token, name):
        pass

    result = _run(cli, ["--help"])
    assert result.exit_code == 0
    assert "abc123" not in result.output
    assert "[default: bob]" in result.output
    token_line = [ln for ln in result.output.splitlines() if "--token" in ln][0]
    assert "default" not in token_line


def test_help_show_envvar_without_default():
    """R3, R2: env var name shown, default and env value never shown."""

    @click.command()
    @click.option(
        "--token",
        default="abc123",
        show_default=True,
        envvar="MY_TOKEN",
        show_envvar=True,
        secret=True,
        help="API token.",
    )
    def cli(token):
        pass

    result = _run(cli, ["--help"], env={"MY_TOKEN": "zq9secretvalue"})
    assert result.exit_code == 0
    assert "[env var: MY_TOKEN]" in result.output
    assert "abc123" not in result.output
    assert "zq9secretvalue" not in result.output
    assert "default" not in result.output


def test_example_conversion_error_hidden():
    """R4: example - conversion error does not echo the secret value."""

    @click.command()
    @click.option("--port", type=int, secret=True)
    def cli(port):
        pass

    result = _run(cli, ["--port", "abc"])
    assert result.exit_code == 2
    assert result.output == (
        "Usage: cli [OPTIONS]\n"
        "Try 'cli --help' for help.\n"
        "\n"
        "Error: Invalid value for '--port': '****' is not a valid integer.\n"
    )


def test_callback_error_hidden():
    """R4: BadParameter from a callback has the raw value replaced."""

    def check(ctx, param, value):
        raise click.BadParameter(f"token {value} is revoked")

    @click.command()
    @click.option("--token", secret=True, callback=check)
    def cli(token):
        pass

    result = _run(cli, ["--token", "s3cr3t"])
    assert result.exit_code == 2
    assert "Error: Invalid value for '--token': token **** is revoked" in result.output
    assert "s3cr3t" not in result.output


def test_envvar_error_hidden():
    """R4, R6: value from env var is hidden; the env var hint is unchanged."""

    @click.command()
    @click.option(
        "--port", type=int, envvar="PORT_ENV", show_envvar=True, secret=True
    )
    def cli(port):
        pass

    result = _run(cli, [], env={"PORT_ENV": "zzq"})
    assert result.exit_code == 2
    assert (
        "Error: Invalid value for '--port' (env var: 'PORT_ENV'): "
        "'****' is not a valid integer." in result.output
    )
    assert "zzq" not in result.output


def test_default_map_error_hidden():
    """R4: value from default_map is hidden."""

    @click.command(context_settings={"default_map": {"port": "zzq"}})
    @click.option("--port", type=int, secret=True)
    def cli(port):
        pass

    result = _run(cli, [])
    assert result.exit_code == 2
    assert (
        "Error: Invalid value for '--port': '****' is not a valid integer."
        in result.output
    )
    assert "zzq" not in result.output


def test_default_error_hidden():
    """R4: an invalid string default is hidden in the error."""

    @click.command()
    @click.option("--port", type=int, default="zzq", secret=True)
    def cli(port):
        pass

    result = _run(cli, [])
    assert result.exit_code == 2
    assert (
        "Error: Invalid value for '--port': '****' is not a valid integer."
        in result.output
    )
    assert "zzq" not in result.output


def test_non_string_default_uses_str():
    """R4: a non-string default's raw value is its str()."""

    def check(ctx, param, value):
        raise click.BadParameter(f"{value} is too small")

    @click.command()
    @click.option("--level", type=int, default=7, secret=True, callback=check)
    def cli(level):
        pass

    result = _run(cli, [])
    assert result.exit_code == 2
    assert "Error: Invalid value for '--level': **** is too small" in result.output


def test_prompt_value_hidden_in_callback_error():
    """R4, R9: a value typed at the prompt is hidden in a callback error."""
    seen = {}

    def check(ctx, param, value):
        if value == "hunter2":
            raise click.BadParameter(f"{value} rejected")
        return value

    @click.command()
    @click.option("--token", prompt=True, secret=True, callback=check)
    def cli(token):
        seen["token"] = token

    result = _run(cli, [], input="hunter2\nfine\n")
    assert result.exit_code == 0
    assert "Error: **** rejected" in result.output
    assert "hunter2 rejected" not in result.output
    assert seen["token"] == "fine"


def test_prompt_conversion_error_hidden():
    """R4, R9: a bad value typed at the prompt is hidden in the conversion error."""
    seen = {}

    @click.command()
    @click.option("--port", type=int, prompt=True, secret=True)
    def cli(port):
        seen["port"] = port

    result = _run(cli, [], input="zzq\n5\n")
    assert result.exit_code == 0
    assert "Error: '****' is not a valid integer." in result.output
    assert "'zzq' is not" not in result.output
    assert seen["port"] == 5


def test_every_occurrence_replaced_case_sensitive():
    """R5: every occurrence replaced, case-sensitively."""

    def check(ctx, param, value):
        raise click.BadParameter(f"{value} / {value} / {value.lower()}")

    @click.command()
    @click.option("--token", secret=True, callback=check)
    def cli(token):
        pass

    result = _run(cli, ["--token", "Qwerty"])
    assert result.exit_code == 2
    assert "Error: Invalid value for '--token': **** / **** / qwerty" in result.output


def test_multiple_items_longest_first():
    """R5: multiple=True replaces each item, longest item first."""

    def check(ctx, param, value):
        raise click.BadParameter("bad: " + ",".join(value))

    @click.command()
    @click.option("--key", multiple=True, secret=True, callback=check)
    def cli(key):
        pass

    result = _run(cli, ["--key", "ab", "--key", "abab"])
    assert result.exit_code == 2
    assert "Error: Invalid value for '--key': bad: ****,****" in result.output
    assert "ab" not in result.output.split("Error:")[1].split(":", 1)[1]


def test_multiple_conversion_error_hidden():
    """R5, R4: a multiple option conversion error hides the item."""

    @click.command()
    @click.option("--num", type=int, multiple=True, secret=True)
    def cli(num):
        pass

    result = _run(cli, ["--num", "1", "--num", "xy"])
    assert result.exit_code == 2
    assert (
        "Error: Invalid value for '--num': '****' is not a valid integer."
        in result.output
    )
    assert "xy" not in result.output


def test_nargs_conversion_error_hidden():
    """R5, R4: an nargs=2 option conversion error hides the item."""

    @click.command()
    @click.option("--pair", type=int, nargs=2, secret=True)
    def cli(pair):
        pass

    result = _run(cli, ["--pair", "1", "xy"])
    assert result.exit_code == 2
    assert (
        "Error: Invalid value for '--pair': '****' is not a valid integer."
        in result.output
    )
    assert "xy" not in result.output


def test_empty_item_skipped():
    """R5: an empty item is skipped, other items still replaced."""

    def check(ctx, param, value):
        raise click.BadParameter("bad [" + "|".join(value) + "]")

    @click.command()
    @click.option("--key", multiple=True, secret=True, callback=check)
    def cli(key):
        pass

    result = _run(cli, ["--key", "", "--key", "zz"])
    assert result.exit_code == 2
    assert "Error: Invalid value for '--key': bad [|****]" in result.output


def test_empty_value_leaves_message():
    """R5: an empty raw value leaves the message unchanged."""

    def check(ctx, param, value):
        raise click.BadParameter("must not be empty")

    @click.command()
    @click.option("--token", secret=True, callback=check)
    def cli(token):
        pass

    result = _run(cli, ["--token", ""])
    assert result.exit_code == 2
    assert "Error: Invalid value for '--token': must not be empty" in result.output
    assert "****" not in result.output


def test_param_hint_unchanged():
    """R6: the param hint is not changed even if it contains the value."""

    @click.command()
    @click.option("--port", type=int, secret=True)
    def cli(port):
        pass

    result = _run(cli, ["--port", "port"])
    assert result.exit_code == 2
    assert (
        "Error: Invalid value for '--port': '****' is not a valid integer."
        in result.output
    )


def test_non_secret_error_unchanged():
    """R7: errors for secret=False options are unchanged."""

    @click.command()
    @click.option("--port", type=int, secret=False)
    def cli(port):
        pass

    result = _run(cli, ["--port", "abc"])
    assert result.exit_code == 2
    assert (
        "Error: Invalid value for '--port': 'abc' is not a valid integer."
        in result.output
    )


def test_missing_parameter_unchanged():
    """R7: MissingParameter for a secret option is unchanged."""

    @click.command()
    @click.option("--token", required=True, secret=True)
    def cli(token):
        pass

    result = _run(cli, [])
    assert result.exit_code == 2
    assert result.output == (
        "Usage: cli [OPTIONS]\n"
        "Try 'cli --help' for help.\n"
        "\n"
        "Error: Missing option '--token'.\n"
    )


def test_other_error_type_unchanged():
    """R7: a UsageError (not BadParameter) from a callback is unchanged."""

    def check(ctx, param, value):
        raise click.UsageError(f"usage problem with {value}")

    @click.command()
    @click.option("--token", secret=True, callback=check)
    def cli(token):
        pass

    result = _run(cli, ["--token", "s3cr3t"])
    assert result.exit_code == 2
    assert "Error: usage problem with s3cr3t" in result.output


def test_example_info_dict():
    """R8: example - info dict hides default and marks secret."""
    opt = click.Option(["--token"], default="x", secret=True)
    d = opt.to_info_dict()
    assert d["default"] is None
    assert d["secret"] is True


def test_info_dict_non_secret_unchanged():
    """R8: non-secret info dict has no secret key and the same default."""
    opt = click.Option(["--token"], default="x", secret=False)
    d = opt.to_info_dict()
    assert "secret" not in d
    assert d["default"] == "x"
    plain = click.Option(["--token"], default="x").to_info_dict()
    assert d == plain


def test_info_dict_secret_same_other_keys():
    """R8: secret info dict differs from non-secret only in default and secret."""
    secret = click.Option(["--token"], default="x", secret=True).to_info_dict()
    plain = click.Option(["--token"], default="x", secret=False).to_info_dict()
    assert secret.pop("secret") is True
    assert secret.pop("default") is None
    plain.pop("default")
    assert secret == plain


def test_command_receives_real_value():
    """R9: the command gets the real converted value, same as Context.params."""
    seen = {}

    @click.command()
    @click.option("--port", type=int, default=80, show_default=True, secret=True)
    @click.pass_context
    def cli(ctx, port):
        seen["port"] = port
        seen["params"] = dict(ctx.params)

    result = _run(cli, ["--port", "8080"])
    assert result.exit_code == 0
    assert seen["port"] == 8080
    assert seen["params"] == {"port": 8080}

    result = _run(cli, [])
    assert result.exit_code == 0
    assert seen["port"] == 80


def test_envvar_and_default_map_lookup_work():
    """R9: env var and default_map lookups still work for secret options."""
    seen = {}

    @click.command(context_settings={"default_map": {"key": "from-map"}})
    @click.option("--token", envvar="MY_TOKEN", secret=True)
    @click.option("--key", secret=True)
    def cli(token, key):
        seen["token"] = token
        seen["key"] = key

    result = _run(cli, [], env={"MY_TOKEN": "env-value"})
    assert result.exit_code == 0
    assert seen == {"token": "env-value", "key": "from-map"}


def test_prompt_shows_default_and_works():
    """R9: prompting works and the prompt text still shows the default."""
    seen = {}

    @click.command()
    @click.option("--token", prompt=True, default="abc123", secret=True)
    def cli(token):
        seen["token"] = token

    result = _run(cli, [], input="\n")
    assert result.exit_code == 0
    assert "Token [abc123]: " in result.output
    assert seen["token"] == "abc123"

    result = _run(cli, [], input="other\n")
    assert result.exit_code == 0
    assert seen["token"] == "other"


def test_plain_secret_option_no_warning_same_help():
    """R10: secret with no default/envvar/prompt: no warning, same help."""
    with warnings.catch_warnings():
        warnings.simplefilter("error")

        @click.command("cli")
        @click.option("--token", secret=True, help="API token.")
        def secret_cli(token):
            pass

        @click.command("cli")
        @click.option("--token", secret=False, help="API token.")
        def plain_cli(token):
            pass

        a = _run(secret_cli, ["--help"])
        b = _run(plain_cli, ["--help"])
    assert a.exit_code == 0
    assert a.output == b.output
    result = _run(secret_cli, ["--token", "v"])
    assert result.exit_code == 0


def test_callable_default_raw_value_is_returned_value():
    """R4: for a callable default the raw value is str() of what it returns."""

    @click.command()
    @click.option("--port", type=int, default=lambda: "zzq", secret=True)
    def cli(port):
        pass

    result = _run(cli, [])
    assert result.exit_code == 2
    assert (
        "Error: Invalid value for '--port': '****' is not a valid integer."
        in result.output
    )
    assert "zzq" not in result.output


def test_callable_default_non_string_return_value():
    """R4: a callable default returning a non-string is hidden via str()."""

    def check(ctx, param, value):
        raise click.BadParameter(f"{value} is too small")

    @click.command()
    @click.option("--level", type=int, default=lambda: 4321, secret=True, callback=check)
    def cli(level):
        pass

    result = _run(cli, [])
    assert result.exit_code == 2
    assert "Error: Invalid value for '--level': **** is too small" in result.output
    assert "4321" not in result.output


def test_explicit_callback_param_hint_shown_as_given():
    """R6: an explicit param_hint from a callback is shown exactly as given."""

    def check(ctx, param, value):
        raise click.BadParameter(f"{value} is revoked", param_hint=f"'{value}-hint'")

    @click.command()
    @click.option("--token", secret=True, callback=check)
    def cli(token):
        pass

    result = _run(cli, ["--token", "zzq"])
    assert result.exit_code == 2
    assert "Error: Invalid value for 'zzq-hint': **** is revoked" in result.output


def test_envvar_multiple_items_split_before_replacement():
    """R5: env var items for a multiple option are replaced one by one after splitting."""

    def check(ctx, param, value):
        raise click.BadParameter("got " + " ".join(value))

    @click.command()
    @click.option("--key", multiple=True, envvar="MY_KEYS", secret=True, callback=check)
    def cli(key):
        pass

    result = _run(cli, [], env={"MY_KEYS": "aa bbb"})
    assert result.exit_code == 2
    assert "Error: Invalid value for '--key': got **** ****" in result.output
    assert "aa" not in result.output.split("Error:")[1]


def test_replacement_applies_inside_fixed_wording():
    """R5: a raw value occurring inside the fixed message wording is replaced too."""

    @click.command()
    @click.option("--port", type=int, secret=True)
    def cli(port):
        pass

    result = _run(cli, ["--port", "a"])
    assert result.exit_code == 2
    assert (
        "Error: Invalid value for '--port': '****' is not **** v****lid integer.\n"
        in result.output
    )


def test_info_dict_flag_keeps_flag_value():
    """R8: for a secret flag only default changes; flag_value stays as before."""
    secret = click.Option(
        ["--debug"], is_flag=True, default=True, secret=True
    ).to_info_dict()
    plain = click.Option(["--debug"], is_flag=True, default=True).to_info_dict()
    assert secret["flag_value"] == plain["flag_value"]
    assert secret.pop("secret") is True
    assert secret.pop("default") is None
    plain.pop("default")
    assert secret == plain


def test_multiple_substring_item_given_first_longest_first():
    """R5: a shorter item that is a substring of longer items, given first, does not break them up (longest first)."""

    def check(ctx, param, value):
        raise click.BadParameter("|".join(value))

    @click.command()
    @click.option("--s", multiple=True, secret=True, callback=check)
    def cli(s):
        pass

    result = _run(cli, ["--s", "b", "--s", "abc", "--s", "bc"])
    assert result.exit_code == 2
    assert "Error: Invalid value for '--s': ****|****|****\n" in result.output
    assert "a****c" not in result.output


def test_nargs_substring_item_given_first_longest_first():
    """R5: for nargs>1 a shorter item given first does not break up a longer item containing it."""

    def check(ctx, param, value):
        raise click.BadParameter("|".join(value))

    @click.command()
    @click.option("--s", nargs=3, secret=True, callback=check)
    def cli(s):
        pass

    result = _run(cli, ["--s", "b", "abc", "bc"])
    assert result.exit_code == 2
    assert "Error: Invalid value for '--s': ****|****|****\n" in result.output
    assert "a****c" not in result.output
