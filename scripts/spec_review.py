"""Human review of the M2 task specs for click 8.6.0.dev (2 Dec 2026), applied by code.

Why: M2's checker checks the FORM of a spec, not its FACTS about click. A review against click's real code
found errors in all 6 specs (wrong expected output, rules that test nothing, rules that contradict each other).
Every example output below was built from click's real behaviour, run on the local click-main copy:
  - a failed option prints "Usage: ...", "Try '... --help' for help.", "", "Error: ..." and exits with 2
  - under CliRunner a visible prompt is followed by the typed text; a hidden prompt by a line break only
  - a hidden prompt still shows its default ("Pw [dflt]: "): the reason for the secret-option task
  - ParamType.to_info_dict() has the keys "param_type" and "name"
  - help for an option with no help text and no default is just "  --token TEXT"

What it does for each task: keeps the old spec as spec.before-review.json (once), writes the new spec into
spec.json (plus a "review" list of what changed and why), runs M2's check_spec on it, and writes
instruction.md with M2's own renderer. Stops without writing if the check finds a problem.

    python scripts/spec_review.py [--target config/target.click-main.yaml]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from evobench.m1_reverse_engineering import project_map  # noqa: E402
from evobench.m2_opportunity import stakeholder as sh  # noqa: E402
from evobench.m2_opportunity.upstream import UpstreamDiff  # noqa: E402
from evobench.m3_forward_engineering.station import specs_dir  # noqa: E402
from evobench.shared.target import load_target  # noqa: E402
from evobench.shared.textio import read_text, write_text  # noqa: E402

E = sh.Example
USAGE = "Usage: cli [OPTIONS]\nTry 'cli --help' for help.\n\n"

FIXES: dict[str, tuple[sh.SpecAnswer, list[str]]] = {}

# ---- 1 -----------------------------------------------------------------------------------------------
FIXES["ip-address-parameter-type"] = (sh.SpecAnswer(
    title="IP address parameter type",
    summary=("Add a parameter type `click.IPAddress` that turns a command-line string into an "
             "`ipaddress.IPv4Address` or `ipaddress.IPv6Address` object, optionally limited to one IP version. "
             "Invalid input gives click's usual \"Invalid value\" error."),
    new_names=["click.IPAddress"],
    requirements=[
        "`click.IPAddress` is a subclass of `click.ParamType` and is available as `click.IPAddress`.",
        "`click.IPAddress(version=None)` takes one optional argument `version`: `None`, `4` or `6`. Any other "
        "value raises `ValueError` when the type is created.",
        "With `version=None`, a valid IPv4 string converts to an `ipaddress.IPv4Address` and a valid IPv6 string "
        "converts to an `ipaddress.IPv6Address`.",
        "With `version=4`, only a valid IPv4 string is accepted (result: `ipaddress.IPv4Address`); with "
        "`version=6`, only a valid IPv6 string is accepted (result: `ipaddress.IPv6Address`). Everything else "
        "fails, including a valid address of the other version.",
        "An `ipaddress.IPv4Address` or `ipaddress.IPv6Address` object given as the value (for example as a "
        "default) is returned unchanged when its version is allowed, and fails otherwise.",
        "A failure uses the type's normal fail path (`click.BadParameter`), so the command exits with code 2. "
        "The message is `'<value>' is not a valid IP address.` for `version=None`, "
        "`'<value>' is not a valid IPv4 address.` for 4 and `'<value>' is not a valid IPv6 address.` for 6, "
        "where `<value>` is `str()` of the given value.",
        "The type's `name` is `ip`, `ipv4` or `ipv6` (for `version` None, 4, 6), so help shows the metavar "
        "`IP`, `IPV4` or `IPV6`.",
        "`to_info_dict()` returns a dict with `param_type` equal to `IPAddress`, `name` as above, and "
        "`version` equal to the `version` argument.",
        "Existing types and commands behave exactly as before.",
    ],
    examples=[
        E(description="Both IP versions are accepted by default",
          code=("import click\nfrom click.testing import CliRunner\n\n@click.command()\n"
                "@click.option('--ip', type=click.IPAddress(), required=True)\ndef cli(ip):\n"
                "    click.echo(f'{type(ip).__name__} {ip}')\n\nrunner = CliRunner()\n"
                "print(runner.invoke(cli, ['--ip', '192.168.1.1']).output, end='')\n"
                "print(runner.invoke(cli, ['--ip', '::1']).output, end='')"),
          expected="IPv4Address 192.168.1.1\nIPv6Address ::1"),
        E(description="version=4 rejects an IPv6 address",
          code=("import click\nfrom click.testing import CliRunner\n\n@click.command()\n"
                "@click.option('--ip', type=click.IPAddress(version=4))\ndef cli(ip):\n    pass\n\n"
                "result = CliRunner().invoke(cli, ['--ip', '::1'])\nprint(result.exit_code)\n"
                "print(result.output, end='')"),
          expected="2\n" + USAGE + "Error: Invalid value for '--ip': '::1' is not a valid IPv4 address."),
        E(description="An invalid string, and the metavar in help",
          code=("import click\nfrom click.testing import CliRunner\n\n@click.command()\n"
                "@click.option('--ip', type=click.IPAddress(version=4), help='An IPv4 address.')\n"
                "def cli(ip):\n    pass\n\nrunner = CliRunner()\n"
                "print(runner.invoke(cli, ['--ip', 'not-an-ip']).output.splitlines()[-1])\n"
                "print(runner.invoke(cli, ['--help']).output, end='')"),
          expected=("Error: Invalid value for '--ip': 'not-an-ip' is not a valid IPv4 address.\n"
                    "Usage: cli [OPTIONS]\n\nOptions:\n  --ip IPV4  An IPv4 address.\n"
                    "  --help     Show this message and exit.")),
        E(description="Info dict",
          code="import click\nprint(click.IPAddress(version=6).to_info_dict())",
          expected="{'param_type': 'IPAddress', 'name': 'ipv6', 'version': 6}"),
    ]), [
    "error example: CliRunner output also has the Usage and Try lines (verified); old example showed only Error",
    "to_info_dict: click uses the key param_type, not type (verified on click.INT)",
    "metavar: click upper-cases the type name, so IPV4, not IPv4",
    "message rule rewritten: the old rule built 'IPv{version}', which gives 'IPv address' for version None",
])

# ---- 2 -----------------------------------------------------------------------------------------------
FIXES["true-color-detection-utility"] = (sh.SpecAnswer(
    title="True color detection utility",
    summary=("Add `click.true_color_supported()`, which says from the environment variables whether the "
             "terminal supports 24-bit (true) color, so a program can choose RGB colors or a basic palette."),
    new_names=["click.true_color_supported"],
    requirements=[
        "`click.true_color_supported(env=None)` returns `True` or `False`. It reads `os.environ`, or the "
        "mapping `env` when one is given (then `os.environ` is not read).",
        "If `NO_COLOR` is set to a non-empty value, it returns `False`, whatever the other variables say.",
        "Else, if `COLORTERM` is `truecolor` or `24bit` (case-insensitive, surrounding spaces ignored), it "
        "returns `True`.",
        "Else, if `TERM` contains `truecolor` or `24bit` (case-insensitive), or ends with `-direct`, it "
        "returns `True`.",
        "In every other case, including when none of these variables is set, it returns `False`.",
        "It does not look at whether the output is a terminal, does not change any environment variable or "
        "global state, and does not raise for any string values.",
        "Existing behaviour of click is unchanged.",
    ],
    examples=[
        E(description="Decisions from a given environment",
          code=("import click\n"
                "print(click.true_color_supported(env={'COLORTERM': 'TrueColor'}))\n"
                "print(click.true_color_supported(env={'TERM': 'xterm-24bit'}))\n"
                "print(click.true_color_supported(env={'TERM': 'xterm-direct'}))\n"
                "print(click.true_color_supported(env={'COLORTERM': 'truecolor', 'NO_COLOR': '1'}))\n"
                "print(click.true_color_supported(env={'COLORTERM': 'yes', 'TERM': 'xterm-256color'}))\n"
                "print(click.true_color_supported(env={}))"),
          expected="True\nTrue\nTrue\nFalse\nFalse\nFalse"),
        E(description="Without env it reads os.environ",
          code=("import os, click\nos.environ.pop('NO_COLOR', None)\nos.environ['COLORTERM'] = '24bit'\n"
                "print(click.true_color_supported())"),
          expected="True"),
    ]), [
    "the old 'not a terminal -> False' rule contradicted the examples: they run where stdout is not a terminal",
    "added env= so the function can be tested without changing os.environ, and NO_COLOR (a common standard)",
])

# ---- 3 -----------------------------------------------------------------------------------------------
FIXES["selection-menu-for-terminal"] = (sh.SpecAnswer(
    title="Selection menu for the terminal",
    summary=("Add `click.selection()`, which shows a numbered list of choices, asks the user to type a number, "
             "and returns the chosen string. Wrong input shows an error and asks again."),
    new_names=["click.selection"],
    requirements=[
        "Signature: `click.selection(choices, prompt='Select an option', default=None, show_choices=True, "
        "err=False)`. It returns the chosen item of `choices` (a sequence of strings).",
        "An empty `choices` raises `ValueError`. A `default` that is not `None`, not an int from 1 to "
        "`len(choices)` and not one of the choices raises `ValueError`. Both happen before anything is shown.",
        "When `show_choices` is true, each choice is printed once, before the first prompt, on its own line "
        "as `<number>. <choice>`, numbered from 1. It is not printed again when the prompt repeats.",
        "The prompt line is the `prompt` text, then ` [<default>]` when a default is given (the default as "
        "passed: a number or a string), then `: `.",
        "Input is read the same way as `click.prompt` reads visible input, so `CliRunner` input works and the "
        "typed text appears after the prompt in the captured output. Spaces around the input are ignored.",
        "A number from 1 to `len(choices)` selects that choice. Empty input selects the default when one is "
        "given.",
        "Any other input (empty input without a default, text that is not a whole number, or a number out of "
        "range) prints `Error: Please enter a number between 1 and <n>.` (n = number of choices) and asks again.",
        "With `err=True`, the list, the prompt and the error lines go to stderr instead of stdout.",
        "Ctrl+C or end of input raises `click.Abort`, as `click.prompt` does.",
        "Existing functions behave exactly as before.",
    ],
    examples=[
        E(description="Enter selects the default",
          code=("import click\nfrom click.testing import CliRunner\n\n@click.command()\ndef cli():\n"
                "    fruit = click.selection(['apple', 'banana', 'cherry'], prompt='Pick a fruit', default=2)\n"
                "    click.echo(f'You selected: {fruit}')\n\n"
                "print(CliRunner().invoke(cli, input='\\n').output, end='')"),
          expected="1. apple\n2. banana\n3. cherry\nPick a fruit [2]: \nYou selected: banana"),
        E(description="A number out of range, then a valid number",
          code=("import click\nfrom click.testing import CliRunner\n\n@click.command()\ndef cli():\n"
                "    color = click.selection(['red', 'green', 'blue'], prompt='Choose a color')\n"
                "    click.echo(f'You selected: {color}')\n\n"
                "print(CliRunner().invoke(cli, input='4\\n2\\n').output, end='')"),
          expected=("1. red\n2. green\n3. blue\nChoose a color: 4\nError: Please enter a number between 1 and 3.\n"
                    "Choose a color: 2\nYou selected: green")),
        E(description="A string default, choices hidden",
          code=("import click\nfrom click.testing import CliRunner\n\n@click.command()\ndef cli():\n"
                "    pet = click.selection(['dog', 'cat'], prompt='Pet', default='cat', show_choices=False)\n"
                "    click.echo(f'You selected: {pet}')\n\n"
                "print(CliRunner().invoke(cli, input='x\\n\\n').output, end='')"),
          expected="Pet [cat]: x\nError: Please enter a number between 1 and 2.\nPet [cat]: \nYou selected: cat"),
    ]), [
    "expected outputs were missing the typed text after the prompt (CliRunner shows it, verified)",
    "rule 'uses click.prompt' contradicted rule 'empty input without default prints an error' "
    "(click.prompt asks again silently): now behaviour only, not implementation",
    "error line now has click's usual 'Error: ' prefix; the list is not repeated on re-prompt (was unclear)",
])

# ---- 4 -----------------------------------------------------------------------------------------------
FIXES["assert-prompt-displayed-in-clirunner"] = (sh.SpecAnswer(
    title="Assert that a prompt was shown, in CliRunner results",
    summary=("Add `Result.assert_prompt()` to `click.testing.Result`, so a test can check how many times a "
             "prompt text was shown during an invocation, with a clear message when the count is wrong."),
    new_names=["click.testing.Result.assert_prompt"],
    requirements=[
        "`click.testing.Result` has a method `assert_prompt(prompt_text, times=1)` that returns `None` when "
        "`prompt_text` occurs exactly `times` times in `result.output`.",
        "Occurrences are counted like `str.count`: exact, case-sensitive, not overlapping. `result.output` holds "
        "both stdout and stderr, so a prompt written with `err=True` also counts.",
        "When the count is different, it raises `AssertionError` with the message "
        "`Expected prompt '<prompt_text>' to appear <times> time(s), but found <count>.`",
        "`times=0` passes only when the text does not occur.",
        "An empty `prompt_text` raises `ValueError` with the message `'prompt_text' must not be empty.`",
        "A `times` that is negative or not an int (a bool is not accepted) raises `ValueError` with the message "
        "`'times' must be a non-negative integer.`",
        "The method does not change the result object. Existing behaviour of `CliRunner` and `Result` is "
        "unchanged.",
    ],
    examples=[
        E(description="Counting a prompt, also one written to stderr",
          code=("import click\nfrom click.testing import CliRunner\n\n@click.command()\ndef cli():\n"
                "    click.prompt('Your name')\n    click.prompt('Your name', err=True)\n\n"
                "result = CliRunner().invoke(cli, input='a\\nb\\n')\nprint(repr(result.output))\n"
                "print(result.assert_prompt('Your name: ', times=2))"),
          expected="'Your name: a\\nYour name: b\\n'\nNone"),
        E(description="A wrong count",
          code=("import click\nfrom click.testing import CliRunner\n\n@click.command()\ndef cli():\n"
                "    click.prompt('Your name')\n\nresult = CliRunner().invoke(cli, input='Alice\\n')\ntry:\n"
                "    result.assert_prompt('Your name: ', times=2)\nexcept AssertionError as e:\n    print(e)"),
          expected="Expected prompt 'Your name: ' to appear 2 time(s), but found 1."),
        E(description="Bad arguments",
          code=("import click\nfrom click.testing import CliRunner\n\n@click.command()\ndef cli():\n"
                "    click.echo('No prompt here')\n\nresult = CliRunner().invoke(cli)\n"
                "print(result.assert_prompt('Your name: ', times=0))\n"
                "for kw in ({'prompt_text': ''}, {'prompt_text': 'x', 'times': -1}):\n    try:\n"
                "        result.assert_prompt(**kw)\n    except ValueError as e:\n        print(e)"),
          expected="None\n'prompt_text' must not be empty.\n'times' must be a non-negative integer."),
    ]), [
    "empty prompt_text rule 'counts empty strings' was meaningless (str.count('') = len + 1): now ValueError",
    "dropped the two capture= rules: they only said 'works correctly' (not testable)",
    "stderr prompt example built from verified output: result.output holds both streams",
])

# ---- 5 -----------------------------------------------------------------------------------------------
FIXES["mutually-exclusive-options"] = (sh.SpecAnswer(
    title="Mutually exclusive options",
    summary=("Add a decorator `click.mutually_exclusive()` that marks a group of options of a command so that "
             "at most one of them can be given on the command line. Giving more stops with a usage error."),
    new_names=["click.mutually_exclusive"],
    requirements=[
        "`click.mutually_exclusive(*names)` is a decorator used like `click.option`: below "
        "`@click.command()` or `@click.group()`, above or below the option decorators it names.",
        "Each name is one of an option's declared names (for example `'--opt1'` or `'-o'`). Fewer than two "
        "names raises `ValueError` when the decorator is called.",
        "When the command is created (when `@click.command()` or `@click.group()` runs), a name that matches "
        "no option of that command raises `ValueError` with the message "
        "`Option '<name>' not found on command '<command name>'.`",
        "The decorator can be used several times on one command; each use is a separate group.",
        "An option counts as given only when its value came from the command line. Values from an environment "
        "variable, a default map, a prompt or a default do not count.",
        "When two or more options of one group are given, the command stops with `click.UsageError` (exit code "
        "2) and the message `Options <list> are mutually exclusive.`, where `<list>` is the `spec` of each "
        "given option of that group, in the order the names were passed to the decorator, joined by `, `.",
        "The check runs after all parameters are processed (so `--help` and `--version` still work) and before "
        "the command's callback runs. It works for flags, `multiple=True` and `nargs` options.",
        "Help output is not changed. Commands without the decorator behave exactly as before.",
    ],
    examples=[
        E(description="Two options of one group",
          code=("import click\nfrom click.testing import CliRunner\n\n@click.command()\n"
                "@click.option('--opt1')\n@click.option('--opt2')\n@click.mutually_exclusive('--opt1', '--opt2')\n"
                "def cli(opt1, opt2):\n    click.echo(f'opt1={opt1}, opt2={opt2}')\n\nrunner = CliRunner()\n"
                "result = runner.invoke(cli, ['--opt2', 'b', '--opt1', 'a'])\nprint(result.exit_code)\n"
                "print(result.output, end='')\nprint(runner.invoke(cli, ['--opt1', 'a']).output, end='')"),
          expected="2\n" + USAGE + "Error: Options --opt1, --opt2 are mutually exclusive.\nopt1=a, opt2=None"),
        E(description="Two groups, and an environment variable that does not count",
          code=("import click\nfrom click.testing import CliRunner\n\n@click.command()\n"
                "@click.option('--opt1')\n@click.option('--opt2', envvar='OPT2')\n@click.option('--opt3')\n"
                "@click.mutually_exclusive('--opt1', '--opt2')\n@click.mutually_exclusive('--opt2', '--opt3')\n"
                "def cli(opt1, opt2, opt3):\n    click.echo(f'{opt1} {opt2} {opt3}')\n\nrunner = CliRunner()\n"
                "print(runner.invoke(cli, ['--opt1', 'a', '--opt3', 'c']).output, end='')\n"
                "print(runner.invoke(cli, ['--opt1', 'a'], env={'OPT2': 'e'}).output, end='')"),
          expected="a None c\na e None"),
        E(description="A name that is not an option",
          code=("import click\n\ntry:\n    @click.command()\n    @click.option('--opt1')\n"
                "    @click.mutually_exclusive('--opt1', '--nonexistent')\n    def cli(opt1):\n        pass\n"
                "except ValueError as e:\n    print(e)"),
          expected="Option '--nonexistent' not found on command 'cli'."),
    ]), [
    "the 'name not found' example could never print: the error is raised when the command is created, "
    "outside the old try block; now said when, and the example wraps the definition",
    "message list order and 'given' (command line only) now exact; --help still works",
    "usage-error output verified on click (Usage, Try, Error lines, exit 2)",
])

# ---- 6 -----------------------------------------------------------------------------------------------
FIXES["secret-option-for-sensitive-input"] = (sh.SpecAnswer(
    title="Secret options for sensitive values",
    summary=("Add `secret=True` to `click.Option` for passwords and tokens. A secret option never shows its "
             "value: not as a default in help, not as a default in its prompt, and not in error messages. "
             "Today a hidden prompt still prints its default, for example `Password [hunter2]: `."),
    new_names=["click.Option.secret"],
    requirements=[
        "`click.Option` (and `click.option`) accepts `secret: bool = False`, stored as the attribute `secret`.",
        "A secret option that is a flag (`is_flag=True` or a count option) raises `TypeError` when the option is "
        "created.",
        "Help for a secret option never shows a default value, even with `show_default=True` or a "
        "`show_default` string. The rest of its help line is unchanged.",
        "A secret option with `prompt` hides the typed input unless `hide_input=False` is passed explicitly.",
        "The prompt of a secret option never shows its default value (no ` [...]` part). Pressing Enter still "
        "uses the default.",
        "When converting a value of a secret option fails, the error message has `***` in place of the value: "
        "every occurrence of the given text is replaced. With `multiple=True` or `nargs`, each given text is "
        "replaced.",
        "`to_info_dict()` of a secret option has `secret` equal to `True` and `default` equal to `None`; for "
        "other options `secret` is `False` and `default` is unchanged.",
        "The value the command receives is not changed. Options without `secret=True` behave exactly as before.",
    ],
    examples=[
        E(description="No default in help",
          code=("import click\nfrom click.testing import CliRunner\n\n@click.command()\n"
                "@click.option('--token', secret=True, default='mysecret', show_default=True)\n"
                "@click.option('--pin', type=int, secret=True, default=1234, show_default=True, help='Your PIN.')\n"
                "def cli(token, pin):\n    pass\n\nprint(CliRunner().invoke(cli, ['--help']).output, end='')"),
          expected=("Usage: cli [OPTIONS]\n\nOptions:\n  --token TEXT\n  --pin INTEGER  Your PIN.\n"
                    "  --help         Show this message and exit.")),
        E(description="No value in the error",
          code=("import click\nfrom click.testing import CliRunner\n\n@click.command()\n"
                "@click.option('--pin', type=int, secret=True)\ndef cli(pin):\n    pass\n\n"
                "result = CliRunner().invoke(cli, ['--pin', 'abc'])\nprint(result.exit_code)\n"
                "print(result.output, end='')"),
          expected="2\n" + USAGE + "Error: Invalid value for '--pin': '***' is not a valid integer."),
        E(description="Hidden prompt without the default",
          code=("import click\nfrom click.testing import CliRunner\n\n@click.command()\n"
                "@click.option('--password', secret=True, prompt=True, default='hunter2')\ndef cli(password):\n"
                "    click.echo(f'used default: {password == \"hunter2\"}')\n\n"
                "print(CliRunner().invoke(cli, input='\\n').output, end='')"),
          expected="Password: \nused default: True"),
    ]), [
    "old rules 4, 13, 14 tested nothing: get_error_hint never contains values (core.py:3007); the real leak is "
    "the type conversion message ('abc' is not a valid integer), now redacted",
    "old help example showed '[required]' for an option that is not required",
    "new: the prompt default leak (verified: hidden prompt prints 'Pw [dflt]: ')",
])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", default="config/target.click-main.yaml")
    args = ap.parse_args()
    target = load_target(args.target)
    pm_path = (Path(__file__).resolve().parent.parent / ".cache" / "understand"
               / f"{target.name}-{target.base_commit[:12]}")
    pmap = project_map.load(pm_path / "project-map.json")
    diff = UpstreamDiff.model_validate_json(read_text(pm_path / "upstream.json"))
    specs = specs_dir(target)
    bad = 0
    for slug, (spec, review) in FIXES.items():
        task = specs / slug
        data = json.loads(read_text(task / "spec.json"))
        idea = sh.Idea.model_validate(data["idea"])
        problems = sh.check_spec(pmap, diff, idea, spec)
        if problems:
            bad += 1
            print(f"{slug}: NOT written, check problems:\n  " + "\n  ".join(problems))
            continue
        before = task / "spec.before-review.json"
        if not before.exists():
            write_text(before, read_text(task / "spec.json"))
        data["spec"] = spec.model_dump()
        data["review"] = {"by": "human review against click source, 2 Dec 2026", "changes": review}
        write_text(task / "spec.json", json.dumps(data, indent=1))
        write_text(task / "instruction.md", sh.render_instruction(spec))
        print(f"{slug}: written ({len(spec.requirements)} rules, {len(spec.examples)} examples)")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
