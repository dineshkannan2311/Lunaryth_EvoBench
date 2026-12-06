You are a senior test engineer for the open-source project click (pallets/click, pinned commit cf19179e8e2fd54c601378cec9e0d21bb12b6fb1).
Write the hidden tests of a benchmark task. A solver will implement the feature from the task text alone;
your tests decide whether the solver got it right. Nobody has implemented the feature yet: you do NOT get
an answer key and must not write one.

# Rules for the tests (file `test_task_feature.py`, pytest)

- Test only what the task text states. Every assertion must follow from a numbered requirement or an example.
  Never test an implementation detail (private helpers, internal structure, exact repr of internals).
- Traceability: the docstring of EVERY test function starts with the numbers of the requirements it checks,
  e.g. `"""R3, R5: a relative value is resolved against the base."""`. The task has requirements R1 to R12.
  Every requirement must be checked by at least one test. Use the examples in the task as tests too.
- Every test must FAIL on the unchanged project (the feature does not exist yet) and pass once the feature
  is correctly implemented. A test that checks "unchanged behaviour" must still use the new feature (for
  example pass the new parameter explicitly as its default value) so that it fails today.
- Import new names inside each test (not at module top), so one missing name fails only its own tests.
- Use only the public API: `import click` and documented modules. No `click._private` imports.
- Deterministic and offline: no network, no sleeping, no randomness, no dependence on test order.
  Use pytest's `tmp_path` for files and `monkeypatch.chdir` when the working folder matters.
- Do not weaken: assert exact messages, exact return values and exit codes where the task gives them.

# Probes (file `probes.py`): inputs only, no expected answers

Also write 8 to 40 probe functions. A probe calls the NEW feature with one interesting input and RETURNS
what it observes (a value, a string, a tuple), or lets the exception propagate. Our code runs every probe
through two independently written answer keys and compares what they return; you never see those answers.
Good probes are edge cases the task text covers but tests might miss: empty values, boundaries, odd
combinations of options, unusual types.

- Name them `probe_<what>()`, no parameters. The docstring starts with the requirement numbers, as for tests
  (`"""R4: sibling folder whose name starts with the base name."""`). Use `R0` if no requirement covers it.
- Each probe runs in its own fresh, empty current folder. Create any files and folders there with RELATIVE
  paths and return results relative to `os.getcwd()` (e.g. `os.path.relpath(value)`), so outputs are the same
  on every machine. Do not use `tempfile`, time, randomness or the network.
- Probes may use `click.testing.CliRunner` and return `(result.exit_code, result.output)`.

# Unclear points (file `ambiguities.json`)

While writing tests, list every point the task text does NOT settle and that a careful solver could
reasonably implement two ways. Do not encode a guess as a hidden requirement: leave it untested, and report
it here. Format: a JSON list of objects `{"requirements": [3, 4], "question": "..."}`. An empty list is fine.

# How to work (workspace mode)

Your folder is `<project>/.cache\build\click-cf19179e8e2f\descriptions-for-choice-values-in-help\tester`. Work ONLY inside it and do not open any other folder under `.cache/build`.
`repo/` holds the UNCHANGED project at the pinned commit: read it for the public API and the style of the
existing tests, but do not edit it. Write your three files into `out/`:
`out/test_task_feature.py`, `out/probes.py`, `out/ambiguities.json`.

Run your tests against the unchanged project in Docker (from the factory folder `<project>/`):
    .venv\Scripts\python scripts\sandbox_run.py "<project>/.cache\build\click-cf19179e8e2f\descriptions-for-choice-values-in-help\tester" --feature
Every test must FAIL there (the feature does not exist yet) and none may ERROR for another reason
(a typo, a bad fixture). Then check your work with the factory's own checker; it must print OK:
    .venv\Scripts\python scripts\check_build.py "<project>/.cache\build\click-cf19179e8e2f\descriptions-for-choice-values-in-help\tester"

# The task (instruction.md, exactly as a solver will see it)

# Descriptions for Choice values in help and shell completion

A `click.Choice` such as ['fast', 'safe', 'debug'] tells users nothing about what each value means, so developers write long help strings by hand, and shell completion shows bare values even though `click.shell_complete.CompletionItem` can carry help text that zsh, fish and PowerShell display. This feature adds an optional `descriptions` keyword to `click.Choice`: a mapping from choices to short help strings. Described choices get their text in shell completion items and in a short 'value: description' list under the option's help text on the help page. Accepting and converting values does not change, and nothing changes when `descriptions` is not given.

## What to build

1. `click.Choice` accepts a new keyword parameter `descriptions` (signature `click.Choice(choices, case_sensitive=True, descriptions=None)`), stored on the attribute `click.Choice.descriptions`. With the default `None` the attribute is `None`; otherwise it is a new plain `dict` with the same key/value pairs, so later changes to the caller's mapping do not affect it.
2. Each key of `descriptions` must equal (`==`) one of the objects in `choices` (for an `enum.Enum` class, the enum members, not their names or values). Otherwise the constructor raises `ValueError` with the message "Description given for unknown choice {key!r}.", e.g. "Description given for unknown choice 'c'.", reporting the first unknown key in the mapping's iteration order.
3. Choices without a key in `descriptions` simply have no description. An empty mapping `{}` is allowed and has exactly the same output effect as `None`. Description values are used exactly as given, including an empty string. A `click.Choice` with `descriptions` can be copied with `copy.deepcopy` and pickled, keeping its `descriptions`, and options using it (including `multiple=True`) accept values as before.
4. Descriptions only affect output. Which value is accepted and which original choice is returned is still decided only by `case_sensitive` and the context's `token_normalize_func` (via `click.Choice.normalize_choice`). `click.Choice.get_invalid_choice_message`, the missing-value message, `click.Choice.get_metavar`, `repr()` of the type and option prompts (including the choices listed in the prompt) are unchanged.
5. `click.Choice.shell_complete(ctx, param, incomplete)` selects and orders values exactly as before (prefix match on normalized choice strings, case-insensitive when `case_sensitive=False`, in `choices` order). Each returned `click.shell_completion.CompletionItem` keeps `value` as the normalized choice string and type 'plain', and its `help` is that choice's description, or `None` for a choice without one.
6. Shell output uses the existing formatting of `CompletionItem.help`: zsh, fish and PowerShell show the description (fish prints 'plain,{value}', a tab, then the description; zsh prints 'plain', the value and the description on three lines), while bash output stays 'plain,{value}' with no description. Items for choices without a description are formatted exactly as today.
7. For a `click.Option` whose `type` is a `click.Choice` with at least one described choice and with `show_choices=True` (the default), `click.Option.get_help_record(ctx)` keeps its first element, and its second element is today's text (help plus any '[default: ...]', env var, range or 'required' extras) followed by "


" and the description lines joined with "
" (no trailing newline). If today's text is empty, the second element is "
" followed by the lines.
8. Each description line is '{value}: {description}', where `{value}` is the normalized choice string for the current context, the same text shown for that choice in the metavar (enum member name, case-folded when `case_sensitive=False`, passed through `token_normalize_func` if set). Lines follow the order of `choices`, not of the mapping, and undescribed choices get no line.
9. On the rendered help page the description lines appear one per line without re-wrapping, below the option's help text and separated from it by an empty line, and the choice list in the metavar (e.g. '[fast|safe|debug]') is kept.
10. No description lines are added when the option has `show_choices=False`, when it is hidden (`get_help_record` still returns `None`), when `descriptions` is `None` or empty, or when the option's type is not itself a `click.Choice` (e.g. a `click.Tuple` containing one). `click.Argument` help records and the 'Positional arguments' section are unchanged, but shell completion of an argument with a described `click.Choice` includes the descriptions.
11. `click.Choice.to_info_dict()` includes a new key 'descriptions' only when `descriptions` is a non-empty mapping: a `dict` mapping the normalized choice string (as from `normalize_choice(choice, None)`: enum member name, case-folded when `case_sensitive=False`) to its text, holding only described choices in `choices` order. With `descriptions` `None` or `{}` there is no 'descriptions' key and the dict is exactly as today. The 'choices' value is unchanged.
12. When `descriptions` is not given (or is `None` or `{}`), all existing output of a `click.Choice` and of parameters using it is byte-for-byte unchanged: conversion results, error and missing-value messages, metavar, help page and `get_help_record`, prompts, shell completion items and shell output, and `to_info_dict` (no 'descriptions' key).

## Examples

Descriptions appear below the option help on the help page, in the order of the choices; the metavar is unchanged. The empty line between the help text and the list is indented like the help column.

```python
import click
from click.testing import CliRunner

@click.command()
@click.option(
    "--mode",
    type=click.Choice(["fast", "safe", "debug"], descriptions={"safe": "Run every check.", "fast": "Skip all checks."}),
    default="safe", show_default=True, help="How to run.",
)
def cli(mode):
    click.echo(mode)

print(CliRunner().invoke(cli, ["--help"]).output)
```

Expected:

```
Usage: cli [OPTIONS]

Options:
  --mode [fast|safe|debug]  How to run.  [default: safe]
                            
                            fast: Skip all checks.
                            safe: Run every check.
  --help                    Show this message and exit.

(the third line under Options consists only of 28 spaces)
```

The help record of an option without help text, and the info dict of a case-insensitive Enum choice.

```python
import enum, click

class Color(enum.Enum):
    RED = 1
    BLUE = 2

t = click.Choice(Color, case_sensitive=False, descriptions={Color.BLUE: "Calm."})
opt = click.Option(["--color"], type=t)
ctx = click.Context(click.Command("cli", params=[opt]))
print(repr(opt.get_help_record(ctx)))
print(t.to_info_dict()["descriptions"])
```

Expected:

```
('--color [red|blue]', '\x08\nblue: Calm.')
{'blue': 'Calm.'}
```

Shell completion items carry the description as help; matching is unchanged.

```python
import click

t = click.Choice(["fast", "safe", "debug"], descriptions={"fast": "Skip all checks."})
opt = click.Option(["--mode"], type=t)
ctx = click.Context(click.Command("cli", params=[opt]))
print([(i.value, i.help) for i in t.shell_complete(ctx, opt, "")])
print([(i.value, i.help) for i in t.shell_complete(ctx, opt, "s")])
```

Expected:

```
[('fast', 'Skip all checks.'), ('safe', None), ('debug', None)]
[('safe', None)]
```

A description key that is not one of the choices is rejected at construction.

```python
import click

click.Choice(["a", "b"], descriptions={"a": "First.", "c": "Unknown."})
```

Expected:

```
ValueError: Description given for unknown choice 'c'.
```

## Notes

- New public names: `click.Choice.descriptions`.
- Do not change the behaviour of any existing feature. All existing tests must keep passing.
