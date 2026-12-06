import copy
import enum
import pickle
import types

import pytest

import click
from click.testing import CliRunner


class Color(enum.Enum):
    RED = 1
    BLUE = 2


def _ctx(*params, **ctx_kwargs):
    return click.Context(click.Command("cli", params=list(params)), **ctx_kwargs)


def _mode_cli(choice_type, **option_kwargs):
    @click.command()
    @click.option("--mode", type=choice_type, **option_kwargs)
    def cli(mode):
        click.echo(repr(mode))

    return cli


# ---------------------------------------------------------------- R1


def test_descriptions_attribute_default_none():
    """R1: without descriptions (or with None) the attribute is None."""
    assert click.Choice(["a", "b"]).descriptions is None
    assert click.Choice(["a", "b"], descriptions=None).descriptions is None


def test_descriptions_attribute_is_new_plain_dict():
    """R1: the attribute is a new plain dict with the same pairs, independent of the caller's mapping."""
    given = {"a": "First."}
    t = click.Choice(["a", "b"], case_sensitive=True, descriptions=given)
    assert type(t.descriptions) is dict
    assert t.descriptions == {"a": "First."}
    assert t.descriptions is not given
    given["b"] = "Second."
    given["a"] = "Changed."
    assert t.descriptions == {"a": "First."}


def test_descriptions_attribute_from_read_only_mapping():
    """R1: any mapping is stored as a plain dict."""
    t = click.Choice(["a", "b"], descriptions=types.MappingProxyType({"b": "Bee."}))
    assert type(t.descriptions) is dict
    assert t.descriptions == {"b": "Bee."}


def test_descriptions_keyword_positional_order():
    """R1: signature is Choice(choices, case_sensitive=True, descriptions=None)."""
    t = click.Choice(["a", "b"], False, {"a": "First."})
    assert t.case_sensitive is False
    assert t.descriptions == {"a": "First."}


# ---------------------------------------------------------------- R2


def test_unknown_key_raises_value_error():
    """R2: example, a key that is not a choice is rejected."""
    with pytest.raises(ValueError) as exc:
        click.Choice(["a", "b"], descriptions={"a": "First.", "c": "Unknown."})
    assert str(exc.value) == "Description given for unknown choice 'c'."


def test_first_unknown_key_in_iteration_order_is_reported():
    """R2: the first unknown key in iteration order is reported."""
    with pytest.raises(ValueError) as exc:
        click.Choice(["a", "b"], descriptions={"z": "Z.", "a": "A.", "y": "Y."})
    assert str(exc.value) == "Description given for unknown choice 'z'."


def test_enum_keys_must_be_members():
    """R2: for an Enum class, keys are members; names and values are rejected."""
    t = click.Choice(Color, descriptions={Color.RED: "Hot."})
    assert t.descriptions == {Color.RED: "Hot."}
    with pytest.raises(ValueError) as exc:
        click.Choice(Color, descriptions={"RED": "Hot."})
    assert str(exc.value) == "Description given for unknown choice 'RED'."
    with pytest.raises(ValueError) as exc:
        click.Choice(Color, descriptions={2: "Calm."})
    assert str(exc.value) == "Description given for unknown choice 2."


def test_non_string_choice_key_uses_equality():
    """R2: keys are compared with == to the choice objects, not their strings."""
    t = click.Choice([1, 2], descriptions={2: "Two."})
    assert t.descriptions == {2: "Two."}
    with pytest.raises(ValueError) as exc:
        click.Choice([1, 2], descriptions={"1": "One."})
    assert str(exc.value) == "Description given for unknown choice '1'."


def test_case_insensitive_does_not_relax_key_check():
    """R2: keys must equal a choice object even when case_sensitive=False."""
    with pytest.raises(ValueError) as exc:
        click.Choice(["Fast"], case_sensitive=False, descriptions={"fast": "Quick."})
    assert str(exc.value) == "Description given for unknown choice 'fast'."


# ---------------------------------------------------------------- R3


def test_empty_mapping_allowed_and_same_as_none():
    """R3, R10, R12: {} is allowed and gives the same output as None."""
    t_empty = click.Choice(["fast", "safe"], descriptions={})
    t_none = click.Choice(["fast", "safe"])
    assert t_empty.descriptions == {}
    o1 = click.Option(["--mode"], type=t_empty, help="How.")
    o2 = click.Option(["--mode"], type=t_none, help="How.")
    assert o1.get_help_record(_ctx(o1)) == o2.get_help_record(_ctx(o2))
    assert o1.get_help_record(_ctx(o1)) == ("--mode [fast|safe]", "How.")
    assert t_empty.to_info_dict() == t_none.to_info_dict()
    assert "descriptions" not in t_empty.to_info_dict()


def test_empty_string_description_used_as_given():
    """R3, R5, R7, R8: an empty description string is used exactly as given."""
    t = click.Choice(["fast", "safe"], descriptions={"fast": ""})
    opt = click.Option(["--mode"], type=t, help="How.")
    ctx = _ctx(opt)
    assert opt.get_help_record(ctx) == ("--mode [fast|safe]", "How.\n\n\b\nfast: ")
    items = t.shell_complete(ctx, opt, "")
    assert [(i.value, i.help) for i in items] == [("fast", ""), ("safe", None)]


def test_deepcopy_and_pickle_keep_descriptions():
    """R3: deepcopy and pickle keep descriptions."""
    t = click.Choice(["fast", "safe"], descriptions={"safe": "Careful."})
    c = copy.deepcopy(t)
    assert c.descriptions == {"safe": "Careful."}
    assert c.choices == ("fast", "safe")
    p = pickle.loads(pickle.dumps(t))
    assert p.descriptions == {"safe": "Careful."}
    assert p.choices == ("fast", "safe")
    opt = click.Option(["--mode"], type=p)
    assert opt.get_help_record(_ctx(opt)) == ("--mode [fast|safe]", "\b\nsafe: Careful.")


def test_options_accept_values_including_multiple():
    """R3, R4: options with a described Choice accept values as before, also with multiple=True."""
    t = click.Choice(["fast", "safe"], descriptions={"fast": "Quick."})

    @click.command()
    @click.option("--mode", type=t, multiple=True)
    def cli(mode):
        click.echo(repr(mode))

    result = CliRunner().invoke(cli, ["--mode", "safe", "--mode", "fast"])
    assert result.exit_code == 0
    assert result.output == "('safe', 'fast')\n"

    single = _mode_cli(click.Choice(["fast", "safe"], descriptions={"fast": "Quick."}))
    result = CliRunner().invoke(single, ["--mode", "fast"])
    assert result.exit_code == 0
    assert result.output == "'fast'\n"


# ---------------------------------------------------------------- R4


def test_conversion_case_insensitive_and_enum_unchanged():
    """R4: case_sensitive and enum conversion decide the returned original choice."""
    t = click.Choice(["Fast", "Safe"], case_sensitive=False, descriptions={"Fast": "Quick."})
    assert t.convert("FAST", None, None) == "Fast"
    assert t.convert("safe", None, None) == "Safe"
    e = click.Choice(Color, case_sensitive=False, descriptions={Color.BLUE: "Calm."})
    assert e.convert("blue", None, None) is Color.BLUE
    assert e.convert("Red", None, None) is Color.RED


def test_conversion_with_token_normalize_func():
    """R4: token_normalize_func still decides matching."""
    t = click.Choice(["fast", "safe"], descriptions={"fast": "Quick."})
    ctx = _ctx(token_normalize_func=lambda s: s.lower())
    assert t.convert("FAST", None, ctx) == "fast"


def test_invalid_value_error_unchanged():
    """R4, R12: the invalid-choice message is unchanged."""
    described = click.Choice(["fast", "safe"], descriptions={"fast": "Quick."})
    plain = click.Choice(["fast", "safe"])
    assert described.get_invalid_choice_message("x", None) == plain.get_invalid_choice_message("x", None)
    assert described.get_invalid_choice_message("x", None) == "'x' is not one of 'fast', 'safe'."
    with pytest.raises(click.BadParameter) as exc:
        described.convert("x", None, None)
    assert exc.value.message == "'x' is not one of 'fast', 'safe'."

    result = CliRunner().invoke(_mode_cli(described), ["--mode", "x"])
    plain_result = CliRunner().invoke(_mode_cli(plain), ["--mode", "x"])
    assert result.exit_code == 2
    assert result.output == plain_result.output


def test_missing_message_metavar_repr_unchanged():
    """R4: missing-value message, metavar and repr are unchanged."""
    described = click.Choice(["fast", "safe"], descriptions={"safe": "Careful."})
    plain = click.Choice(["fast", "safe"])
    opt = click.Option(["--mode"], type=described)
    ctx = _ctx(opt)
    assert described.get_missing_message(opt, ctx) == plain.get_missing_message(opt, ctx)
    assert described.get_missing_message(opt, ctx) == "Choose from:\n\tfast,\n\tsafe"
    assert described.get_metavar(opt, ctx) == "[fast|safe]"
    assert repr(described) == "Choice(['fast', 'safe'])"

    arg = click.Argument(["mode"], type=described)
    actx = _ctx(arg)
    assert described.get_metavar(arg, actx) == "{fast|safe}"


def test_missing_argument_message_unchanged():
    """R4: a missing required argument reports the same message as today."""
    described = click.Choice(["fast", "safe"], descriptions={"safe": "Careful."})
    plain = click.Choice(["fast", "safe"])

    def make(t):
        @click.command()
        @click.argument("mode", type=t)
        def cli(mode):
            click.echo(mode)

        return cli

    r1 = CliRunner().invoke(make(described), [])
    r2 = CliRunner().invoke(make(plain), [])
    assert r1.exit_code == 2
    assert r1.output == r2.output


def test_prompt_unchanged():
    """R4: option prompts, including the listed choices, are unchanged."""
    described = click.Choice(["fast", "safe"], descriptions={"safe": "Careful."})

    @click.command()
    @click.option("--mode", type=described, prompt=True)
    def cli(mode):
        click.echo(f"got {mode}")

    result = CliRunner().invoke(cli, [], input="safe\n")
    assert result.exit_code == 0
    assert result.output == "Mode (fast, safe): safe\ngot safe\n"


# ---------------------------------------------------------------- R5


def test_shell_complete_example():
    """R5: example, items carry descriptions as help; matching unchanged."""
    from click.shell_completion import CompletionItem

    t = click.Choice(["fast", "safe", "debug"], descriptions={"fast": "Skip all checks."})
    opt = click.Option(["--mode"], type=t)
    ctx = _ctx(opt)
    items = t.shell_complete(ctx, opt, "")
    assert all(isinstance(i, CompletionItem) for i in items)
    assert [(i.value, i.help) for i in items] == [
        ("fast", "Skip all checks."),
        ("safe", None),
        ("debug", None),
    ]
    assert [i.type for i in items] == ["plain", "plain", "plain"]
    assert [(i.value, i.help) for i in t.shell_complete(ctx, opt, "s")] == [("safe", None)]


def test_shell_complete_order_follows_choices_not_mapping():
    """R5: items are in choices order whatever the mapping order."""
    t = click.Choice(["a1", "b1", "a2"], descriptions={"a2": "Second.", "a1": "First."})
    opt = click.Option(["--x"], type=t)
    ctx = _ctx(opt)
    assert [(i.value, i.help) for i in t.shell_complete(ctx, opt, "a")] == [
        ("a1", "First."),
        ("a2", "Second."),
    ]


def test_shell_complete_case_insensitive_and_enum():
    """R5: case-insensitive prefix match; value is the normalized string, help the description."""
    t = click.Choice(Color, case_sensitive=False, descriptions={Color.BLUE: "Calm."})
    opt = click.Option(["--color"], type=t)
    ctx = _ctx(opt)
    assert [(i.value, i.help) for i in t.shell_complete(ctx, opt, "B")] == [("blue", "Calm.")]
    assert [(i.value, i.help) for i in t.shell_complete(ctx, opt, "")] == [
        ("red", None),
        ("blue", "Calm."),
    ]


def test_shell_complete_with_token_normalize_func():
    """R5: value is the normalized choice string for the context."""
    t = click.Choice(["fast", "safe"], descriptions={"safe": "Careful."})
    opt = click.Option(["--mode"], type=t)
    ctx = _ctx(opt, token_normalize_func=str.upper)
    assert [(i.value, i.help) for i in t.shell_complete(ctx, opt, "S")] == [("SAFE", "Careful.")]


# ---------------------------------------------------------------- R6


def _completions(cli, args, incomplete):
    from click.shell_completion import ShellComplete

    return ShellComplete(cli, {}, "cli", "_CLI_COMPLETE").get_completions(args, incomplete)


def _desc_cli():
    t = click.Choice(["fast", "safe"], descriptions={"fast": "Skip all checks."})

    @click.command()
    @click.option("--mode", type=t)
    def cli(mode):
        pass

    return cli


def test_shell_output_formats():
    """R6: fish, zsh and PowerShell show the description; bash does not; undescribed items as today."""
    from click.shell_completion import BashComplete
    from click.shell_completion import FishComplete
    from click.shell_completion import PowerShellComplete
    from click.shell_completion import ZshComplete

    cli = _desc_cli()
    items = _completions(cli, ["--mode"], "")
    assert [i.value for i in items] == ["fast", "safe"]

    def fmt(cls):
        comp = cls(cli, {}, "cli", "_CLI_COMPLETE")
        return [comp.format_completion(i) for i in items]

    assert fmt(FishComplete) == ["plain,fast\tSkip all checks.", "plain,safe"]
    assert fmt(ZshComplete) == ["plain\nfast\nSkip all checks.", "plain\nsafe\n_"]
    assert fmt(PowerShellComplete) == ["plain\nfast\nSkip all checks.", "plain\nsafe\n_"]
    assert fmt(BashComplete) == ["plain,fast", "plain,safe"]


@pytest.mark.parametrize(
    ("shell", "env", "expect"),
    [
        ("bash", {"COMP_WORDS": "cli --mode ", "COMP_CWORD": "2"}, "plain,fast\nplain,safe\n"),
        (
            "zsh",
            {"COMP_WORDS": "cli --mode ", "COMP_CWORD": "2"},
            "plain\nfast\nSkip all checks.\nplain\nsafe\n_\n",
        ),
        ("fish", {"COMP_WORDS": "cli --mode ", "COMP_CWORD": ""}, "plain,fast\tSkip all checks.\nplain,safe\n"),
        (
            "powershell",
            {"COMP_WORDS": "cli --mode ", "COMP_CWORD": "2"},
            "plain\nfast\nSkip all checks.\nplain\nsafe\n_\n",
        ),
    ],
)
def test_full_shell_completion_output(shell, env, expect):
    """R6: end-to-end completion output of each shell."""
    cli = _desc_cli()
    result = CliRunner().invoke(cli, env={**env, "_CLI_COMPLETE": f"{shell}_complete"}, prog_name="cli")
    assert result.output == expect


# ---------------------------------------------------------------- R7, R8, R9


EXAMPLE_HELP = (
    "Usage: cli [OPTIONS]\n"
    "\n"
    "Options:\n"
    "  --mode [fast|safe|debug]  How to run.  [default: safe]\n"
    + " " * 28
    + "\n"
    "                            fast: Skip all checks.\n"
    "                            safe: Run every check.\n"
    "  --help                    Show this message and exit.\n"
)


def _example_cli():
    @click.command()
    @click.option(
        "--mode",
        type=click.Choice(
            ["fast", "safe", "debug"],
            descriptions={"safe": "Run every check.", "fast": "Skip all checks."},
        ),
        default="safe",
        show_default=True,
        help="How to run.",
    )
    def cli(mode):
        click.echo(mode)

    return cli


def test_help_page_example():
    """R7, R8, R9: example help page; lines in choices order; metavar kept."""
    result = CliRunner().invoke(_example_cli(), ["--help"])
    assert result.exit_code == 0
    assert result.output == EXAMPLE_HELP


def test_help_record_with_default_extra():
    """R7, R8: second element is today's text, then a blank line, a \\b line and the lines."""
    cli = _example_cli()
    ctx = click.Context(cli)
    opt = next(p for p in cli.params if p.name == "mode")
    assert opt.get_help_record(ctx) == (
        "--mode [fast|safe|debug]",
        "How to run.  [default: safe]\n\n\b\nfast: Skip all checks.\nsafe: Run every check.",
    )


def test_help_record_enum_no_help_example():
    """R7, R8, R11: example, option without help text and a case-insensitive Enum."""
    t = click.Choice(Color, case_sensitive=False, descriptions={Color.BLUE: "Calm."})
    opt = click.Option(["--color"], type=t)
    ctx = _ctx(opt)
    assert opt.get_help_record(ctx) == ("--color [red|blue]", "\x08\nblue: Calm.")
    assert t.to_info_dict()["descriptions"] == {"blue": "Calm."}


def test_help_record_case_sensitive_enum_uses_member_name():
    """R8: an Enum value is shown by member name."""
    t = click.Choice(Color, descriptions={Color.RED: "Hot.", Color.BLUE: "Calm."})
    opt = click.Option(["--color"], type=t, help="Pick.")
    ctx = _ctx(opt)
    assert opt.get_help_record(ctx) == (
        "--color [RED|BLUE]",
        "Pick.\n\n\b\nRED: Hot.\nBLUE: Calm.",
    )


def test_help_record_with_envvar_and_required_extras():
    """R7: env var and required extras stay in today's text before the lines."""
    t = click.Choice(["fast", "safe"], descriptions={"safe": "Careful."})
    opt = click.Option(["--mode"], type=t, help="How.", envvar="MODE", show_envvar=True, required=True)
    ctx = _ctx(opt)
    assert opt.get_help_record(ctx) == (
        "--mode [fast|safe]",
        "How.  [env var: MODE; required]\n\n\b\nsafe: Careful.",
    )


def test_help_record_extras_without_help_text():
    """R7: today's text that is only extras is still non-empty."""
    t = click.Choice(["fast", "safe"], descriptions={"fast": "Quick."})
    opt = click.Option(["--mode"], type=t, default="fast", show_default=True)
    ctx = _ctx(opt)
    assert opt.get_help_record(ctx) == (
        "--mode [fast|safe]",
        "[default: fast]\n\n\b\nfast: Quick.",
    )


def test_help_record_case_insensitive_strings_are_case_folded():
    """R8: values are case-folded when case_sensitive=False, as in the metavar."""
    t = click.Choice(["Fast", "SAFE"], case_sensitive=False, descriptions={"SAFE": "Careful.", "Fast": "Quick."})
    opt = click.Option(["--mode"], type=t, help="How.")
    ctx = _ctx(opt)
    assert opt.get_help_record(ctx) == (
        "--mode [fast|safe]",
        "How.\n\n\b\nfast: Quick.\nsafe: Careful.",
    )


def test_help_record_token_normalize_func():
    """R8: values pass through the context's token_normalize_func, as in the metavar."""
    t = click.Choice(["fast", "safe"], descriptions={"fast": "Quick."})
    opt = click.Option(["--mode"], type=t, help="How.")
    ctx = _ctx(opt, token_normalize_func=str.upper)
    assert opt.get_help_record(ctx) == ("--mode [FAST|SAFE]", "How.\n\n\b\nFAST: Quick.")


def test_help_record_non_string_choices():
    """R8: non-string choices are shown by their normalized string."""
    t = click.Choice([1, 2, 3], descriptions={3: "Three.", 1: "One."})
    opt = click.Option(["--n"], type=t, help="Number.")
    ctx = _ctx(opt)
    assert opt.get_help_record(ctx) == ("--n [1|2|3]", "Number.\n\n\b\n1: One.\n3: Three.")


def test_help_page_long_description_not_rewrapped():
    """R9: a long description line is not re-wrapped on the help page."""
    long_text = "word " * 30
    long_text = long_text.strip()
    t = click.Choice(["low", "high"], descriptions={"low": long_text})

    @click.command()
    @click.option("--level", type=t, help="Pick a level.")
    def cli(level):
        pass

    result = CliRunner().invoke(cli, ["--help"])
    assert result.exit_code == 0
    lines = result.output.splitlines()
    assert "                      low: " + long_text in lines
    assert "  --level [low|high]  Pick a level." in lines
    idx = lines.index("  --level [low|high]  Pick a level.")
    assert lines[idx + 1].strip() == ""
    assert lines[idx + 2] == "                      low: " + long_text


def test_help_page_option_without_help_text():
    """R7, R9: an option with no help text shows only the lines."""
    t = click.Choice(Color, case_sensitive=False, descriptions={Color.BLUE: "Calm."})

    @click.command()
    @click.option("--color", type=t)
    def cli(color):
        pass

    result = CliRunner().invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert result.output == (
        "Usage: cli [OPTIONS]\n"
        "\n"
        "Options:\n"
        "  --color [red|blue]  blue: Calm.\n"
        "  --help              Show this message and exit.\n"
    )


# ---------------------------------------------------------------- R10


def test_no_lines_when_show_choices_false():
    """R10: show_choices=False adds no description lines."""
    t = click.Choice(["fast", "safe"], descriptions={"fast": "Quick."})
    opt = click.Option(["--mode"], type=t, help="How.", show_choices=False)
    ctx = _ctx(opt)
    plain_opt = click.Option(["--mode"], type=click.Choice(["fast", "safe"]), help="How.", show_choices=False)
    assert opt.get_help_record(ctx) == plain_opt.get_help_record(_ctx(plain_opt))
    assert opt.get_help_record(ctx)[1] == "How."


def test_no_record_when_hidden():
    """R10: a hidden option still has no help record."""
    t = click.Choice(["fast", "safe"], descriptions={"fast": "Quick."})
    opt = click.Option(["--mode"], type=t, help="How.", hidden=True)
    assert opt.get_help_record(_ctx(opt)) is None


def test_no_lines_when_descriptions_none():
    """R10, R12: descriptions=None gives today's help record."""
    opt = click.Option(["--mode"], type=click.Choice(["fast", "safe"], descriptions=None), help="How.")
    assert opt.get_help_record(_ctx(opt)) == ("--mode [fast|safe]", "How.")


def test_no_lines_for_tuple_containing_choice():
    """R10: a Tuple containing a described Choice adds no lines."""
    inner = click.Choice(["fast", "safe"], descriptions={"fast": "Quick."})
    opt = click.Option(["--pair"], type=click.Tuple([inner, int]), help="Pair.")
    plain = click.Option(["--pair"], type=click.Tuple([click.Choice(["fast", "safe"]), int]), help="Pair.")
    assert opt.get_help_record(_ctx(opt)) == plain.get_help_record(_ctx(plain))
    assert opt.get_help_record(_ctx(opt))[1] == "Pair."


def test_argument_help_record_unchanged():
    """R10: Argument help records are unchanged."""
    t = click.Choice(["fast", "safe"], descriptions={"fast": "Quick."})
    arg = click.Argument(["mode"], type=t)
    plain = click.Argument(["mode"], type=click.Choice(["fast", "safe"]))
    assert arg.get_help_record(_ctx(arg)) == plain.get_help_record(_ctx(plain))


def test_argument_help_page_unchanged():
    """R10: the help page of a command with a described Choice argument is unchanged."""

    def make(t):
        @click.command()
        @click.argument("mode", type=t)
        def cli(mode):
            """Do things."""

        return cli

    described = CliRunner().invoke(make(click.Choice(["fast", "safe"], descriptions={"fast": "Quick."})), ["--help"])
    plain = CliRunner().invoke(make(click.Choice(["fast", "safe"])), ["--help"])
    assert described.exit_code == 0
    assert described.output == plain.output
    assert "Quick." not in described.output


def test_argument_shell_completion_has_descriptions():
    """R10, R5: completing an argument with a described Choice includes the descriptions."""
    t = click.Choice(["fast", "safe"], descriptions={"safe": "Careful."})

    @click.command()
    @click.argument("mode", type=t)
    def cli(mode):
        pass

    items = _completions(cli, [], "")
    assert [(i.value, i.help) for i in items] == [("fast", None), ("safe", "Careful.")]


# ---------------------------------------------------------------- R11


def test_info_dict_descriptions_in_choices_order():
    """R11: 'descriptions' maps normalized strings to texts, described choices only, in choices order."""
    t = click.Choice(["c", "a", "b"], descriptions={"b": "Bee.", "c": "Sea."})
    info = t.to_info_dict()
    assert info["descriptions"] == {"c": "Sea.", "b": "Bee."}
    assert list(info["descriptions"]) == ["c", "b"]
    assert type(info["descriptions"]) is dict
    assert info["choices"] == ("c", "a", "b")
    assert info["case_sensitive"] is True
    assert info["param_type"] == "Choice"
    assert info["name"] == "choice"


def test_info_dict_case_sensitive_enum_and_case_folding():
    """R11: enum member names; case-folded when case_sensitive=False; choices unchanged."""
    e = click.Choice(Color, descriptions={Color.BLUE: "Calm.", Color.RED: "Hot."})
    assert list(e.to_info_dict()["descriptions"].items()) == [("RED", "Hot."), ("BLUE", "Calm.")]
    assert e.to_info_dict()["choices"] == (Color.RED, Color.BLUE)
    s = click.Choice(["Fast", "Safe"], case_sensitive=False, descriptions={"Safe": "Careful."})
    assert s.to_info_dict()["descriptions"] == {"safe": "Careful."}
    assert s.to_info_dict()["choices"] == ("Fast", "Safe")


def test_info_dict_without_descriptions_unchanged():
    """R11, R12: with None or {} there is no 'descriptions' key and the dict is as today."""
    plain = click.Choice(["a", "b"]).to_info_dict()
    assert click.Choice(["a", "b"], descriptions=None).to_info_dict() == plain
    assert click.Choice(["a", "b"], descriptions={}).to_info_dict() == plain
    assert "descriptions" not in click.Choice(["a", "b"], descriptions={}).to_info_dict()


def test_info_dict_of_command_includes_descriptions():
    """R11: the command info dict carries the type's descriptions."""
    t = click.Choice(["fast", "safe"], descriptions={"fast": "Quick."})
    opt = click.Option(["--mode"], type=t)
    cmd = click.Command("cli", params=[opt])
    info = cmd.to_info_dict(click.Context(cmd))
    mode = next(p for p in info["params"] if p["name"] == "mode")
    assert mode["type"]["descriptions"] == {"fast": "Quick."}


# ---------------------------------------------------------------- R12


@pytest.mark.parametrize("empty", [None, {}])
def test_everything_unchanged_without_descriptions(empty):
    """R12, R10: with None or {}, help, errors, prompts and completion equal today's output."""
    from click.shell_completion import FishComplete
    from click.shell_completion import ZshComplete

    def make(t):
        @click.command()
        @click.option("--mode", type=t, default="safe", show_default=True, help="How to run.")
        @click.option("--ask", type=t, prompt=True)
        def cli(mode, ask):
            click.echo(f"{mode!r} {ask!r}")

        return cli

    new = make(click.Choice(["fast", "safe"], descriptions=empty))
    old = make(click.Choice(["fast", "safe"]))
    runner = CliRunner()
    for args, inp in [(["--help"], None), (["--mode", "x"], None), (["--mode", "fast"], "safe\n"), ([], "bad\nfast\n")]:
        r_new = runner.invoke(new, args, input=inp)
        r_old = runner.invoke(old, args, input=inp)
        assert (r_new.exit_code, r_new.output) == (r_old.exit_code, r_old.output)

    items_new = _completions(new, ["--mode"], "")
    items_old = _completions(old, ["--mode"], "")
    assert [(i.value, i.help, i.type) for i in items_new] == [(i.value, i.help, i.type) for i in items_old]
    assert [(i.value, i.help) for i in items_new] == [("fast", None), ("safe", None)]
    for cls in (FishComplete, ZshComplete):
        comp = cls(new, {}, "cli", "_CLI_COMPLETE")
        assert [comp.format_completion(i) for i in items_new] == [comp.format_completion(i) for i in items_old]

    ctx_new = click.Context(new)
    ctx_old = click.Context(old)
    rec_new = [p.get_help_record(ctx_new) for p in new.params]
    rec_old = [p.get_help_record(ctx_old) for p in old.params]
    assert rec_new == rec_old
    assert rec_new[0] == ("--mode [fast|safe]", "How to run.  [default: safe]")
    assert new.to_info_dict(ctx_new) == old.to_info_dict(ctx_old)


# ---------------------------------------------------------------- repair round 1 (clarified wording)


def test_separator_and_prefix_are_exact_characters():
    """R7: separator is "\n\n\b\n" (backspace U+0008), lines joined with "\n", empty-text prefix "\b\n"."""
    t = click.Choice(["a", "b", "c"], descriptions={"c": "Sea.", "a": "Ay."})
    opt = click.Option(["--x"], type=t, help="Pick.")
    text = opt.get_help_record(_ctx(opt))[1]
    assert text == "Pick." + "\n\n\x08\n" + "a: Ay.\nc: Sea."
    assert not text.endswith("\n")
    bare = click.Option(["--x"], type=t)
    assert bare.get_help_record(_ctx(bare))[1] == "\x08\n" + "a: Ay.\nc: Sea."


def test_newline_and_tab_in_description_kept_as_is():
    """R3, R5, R8, R11: descriptions with a newline or a tab are never converted, escaped or collapsed."""
    text = "one\ttwo\nthree"
    t = click.Choice(["a", "b"], descriptions={"a": text})
    opt = click.Option(["--x"], type=t, help="H.")
    ctx = _ctx(opt)
    assert opt.get_help_record(ctx)[1] == "H.\n\n\b\na: " + text
    assert [(i.value, i.help) for i in t.shell_complete(ctx, opt, "")] == [("a", text), ("b", None)]
    assert t.to_info_dict()["descriptions"] == {"a": text}


def test_deepcopy_and_pickle_give_equal_plain_dict():
    """R3: after deepcopy or pickling, descriptions is a dict equal to the original."""
    t = click.Choice(["x", "y", "z"], case_sensitive=False, descriptions={"z": "Zed.", "x": "Ex."})
    for c in (copy.deepcopy(t), pickle.loads(pickle.dumps(t))):
        assert isinstance(c.descriptions, dict)
        assert c.descriptions == {"z": "Zed.", "x": "Ex."}
        opt = click.Option(["--x"], type=c, help="H.")
        assert opt.get_help_record(_ctx(opt)) == ("--x [x|y|z]", "H.\n\n\b\nx: Ex.\nz: Zed.")


def test_equal_key_of_other_type_describes_the_choice():
    """R2, R8, R11: a key equal (==) to a choice describes that choice."""
    t = click.Choice([1, 2], descriptions={1.0: "One."})
    opt = click.Option(["--n"], type=t, help="N.")
    ctx = _ctx(opt)
    assert opt.get_help_record(ctx) == ("--n [1|2]", "N.\n\n\b\n1: One.")
    assert [(i.value, i.help) for i in t.shell_complete(ctx, opt, "")] == [("1", "One."), ("2", None)]
    assert t.to_info_dict()["descriptions"] == {"1": "One."}


def test_prompt_and_hide_input_options_get_lines():
    """R7: options with prompt or hide_input=True also get the description lines."""
    t = click.Choice(["fast", "safe"], descriptions={"safe": "Careful."})
    for kwargs in ({"prompt": True}, {"prompt": "Mode", "hide_input": True}, {"hide_input": True}):
        opt = click.Option(["--mode"], type=t, help="How.", **kwargs)
        assert opt.get_help_record(_ctx(opt)) == ("--mode [fast|safe]", "How.\n\n\b\nsafe: Careful.")


def test_choice_subclass_counts_as_choice():
    """R7, R10: an option whose type is a subclass of click.Choice gets the lines."""

    class MyChoice(click.Choice):
        pass

    t = MyChoice(["fast", "safe"], descriptions={"fast": "Quick."})
    opt = click.Option(["--mode"], type=t, help="How.")
    assert opt.get_help_record(_ctx(opt)) == ("--mode [fast|safe]", "How.\n\n\b\nfast: Quick.")

    @click.command()
    @click.option("--mode", type=t, help="How.")
    def cli(mode):
        pass

    result = CliRunner().invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert "                    fast: Quick.\n" in result.output


def test_each_described_choice_gets_own_line_even_if_normalized_equal():
    """R8: choices normalizing to the same string each get their own line."""
    t = click.Choice(["A", "a", "b"], case_sensitive=False, descriptions={"a": "Small.", "A": "Big."})
    opt = click.Option(["--x"], type=t, help="H.")
    assert opt.get_help_record(_ctx(opt))[1] == "H.\n\n\b\na: Big.\na: Small."
