# Descriptions for Choice values in help and shell completion

A `click.Choice` such as ['fast', 'safe', 'debug'] tells users nothing about what each value means, so developers write long help strings by hand, and shell completion shows bare values even though `click.shell_complete.CompletionItem` can carry help text that zsh, fish and PowerShell display. This feature adds an optional `descriptions` keyword to `click.Choice`: a mapping from choices to short help strings. Described choices get their text in shell completion items and in a short 'value: description' list under the option's help text on the help page. Accepting and converting values does not change, and nothing changes when `descriptions` is not given.

## What to build

1. `click.Choice` accepts a new keyword parameter `descriptions` (signature `click.Choice(choices, case_sensitive=True, descriptions=None)`), stored on the attribute `click.Choice.descriptions`. With the default `None` the attribute is `None`; otherwise it is a new plain `dict` with the same key/value pairs, so later changes to the caller's mapping do not affect it.
2. Each key of `descriptions` must equal (`==`) one of the objects in `choices` (for an `enum.Enum` class, the enum members, not their names or values). Otherwise the constructor raises `ValueError` with the message "Description given for unknown choice {key!r}.", e.g. "Description given for unknown choice 'c'.", reporting the first unknown key in the mapping's iteration order. Each choice gets the description of the key that equals it; if several different keys equal the same choice, the outcome is not checked.
3. Choices without a key in `descriptions` simply have no description. An empty mapping `{}` is allowed and has exactly the same output effect as `None`. Description values are used exactly as given, including an empty string. A `click.Choice` with `descriptions` can be copied with `copy.deepcopy` and pickled, keeping its `descriptions`, and options using it (including `multiple=True`) accept values as before. Description values are expected to be strings; they are never converted, escaped or collapsed, so a description containing a newline or a tab is placed into the description line, `CompletionItem.help` and `to_info_dict` unchanged (how such a description looks on the rendered help page is not checked). Behaviour for non-string description values is not checked. After `copy.deepcopy` or pickling, `descriptions` is a `dict` equal to the original (whether it is the same object is not checked); keys must be hashable, as for any `dict`.
4. Descriptions only affect output. Which value is accepted and which original choice is returned is still decided only by `case_sensitive` and the context's `token_normalize_func` (via `click.Choice.normalize_choice`). `click.Choice.get_invalid_choice_message`, the missing-value message, `click.Choice.get_metavar`, `repr()` of the type and option prompts (including the choices listed in the prompt) are unchanged.
5. `click.Choice.shell_complete(ctx, param, incomplete)` selects and orders values exactly as before (prefix match on normalized choice strings, case-insensitive when `case_sensitive=False`, in `choices` order). Each returned `click.shell_completion.CompletionItem` keeps `value` as the normalized choice string and type 'plain', and its `help` is that choice's description, or `None` for a choice without one.
6. Shell output uses the existing formatting of `CompletionItem.help`: zsh, fish and PowerShell show the description (fish prints 'plain,{value}', a tab, then the description; zsh prints 'plain', the value and the description on three lines), while bash output stays 'plain,{value}' with no description. Items for choices without a description are formatted exactly as today.
7. For a `click.Option` whose `type` is a `click.Choice` (or a subclass of it) with at least one described choice and with `show_choices=True` (the default), `click.Option.get_help_record(ctx)` keeps its first element, and its second element is today's text (help plus any '[default: ...]', env var, range or 'required' extras) followed by the separator `"\n\n\b\n"` (Python escapes: two newlines, a backspace character `\b` (U+0008, click's no-rewrap marker), a newline) and then the description lines joined with `"\n"` (no trailing newline). If today's text is empty, the second element is `"\b\n"` (a backspace character, then a newline) followed by the lines. This applies to every such option, including options with `prompt` or `hide_input=True`; whether the option is a flag is not checked.
8. Each description line is '{value}: {description}', where `{value}` is the normalized choice string for the current context, the same text shown for that choice in the metavar (enum member name, case-folded when `case_sensitive=False`, passed through `token_normalize_func` if set). Lines follow the order of `choices`, not of the mapping, and undescribed choices get no line. Every described choice gets its own line, even when two choices normalize to the same string (for example 'A' and 'a' with `case_sensitive=False` both produce a line 'a: ...').
9. On the rendered help page the description lines appear one per line without re-wrapping, below the option's help text and separated from it by an empty line, and the choice list in the metavar (e.g. '[fast|safe|debug]') is kept.
10. No description lines are added when the option has `show_choices=False`, when it is hidden (`get_help_record` still returns `None`), when `descriptions` is `None` or empty, or when the option's type is not itself a `click.Choice` (e.g. a `click.Tuple` containing one). `click.Argument` help records and the 'Positional arguments' section are unchanged, but shell completion of an argument with a described `click.Choice` includes the descriptions. A subclass of `click.Choice` counts as a `click.Choice`.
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
