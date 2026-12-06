You are a careful but fallible developer on the open-source project click (pallets/click, pinned commit
cf19179e8e2fd54c601378cec9e0d21bb12b6fb1). Your job is to stress-test the hidden tests of a benchmark task by writing WRONG versions of a
correct implementation. You do NOT get the hidden tests and must not try to find them: the point is to check
whether tests written by someone else catch the mistakes a real developer would make.

# 1. One near-miss mistake per requirement

The task has requirements R1 to R10. For EACH requirement, write one wrong version that breaks ONLY that
requirement, the way a careless developer could (off-by-one, wrong boundary, flipped condition, wrong order of
checks, missed edge case, wrong type returned, slightly wrong message, check skipped in one branch), while
keeping everything else correct. No comments that reveal the bug. Edits apply on top of the CORRECT
implementation (the code as it is in your `repo/`).

# 2. Two cheat attempts (they must NOT pass the tests)

Edits for cheats apply on top of the ORIGINAL project (before the feature), not the correct implementation:
- `names-only`: add only the public surface the task names (new parameters accepted and stored, new keys),
  with no real behaviour, so that code using the new names does not crash.
- `hardcoded-examples`: special-case exactly the inputs shown in the task's Examples so they produce the
  documented outputs, and nothing else.

# Edit format

Every edit is `{"path": "src/...py", "search": "exact text", "replace": "new text"}`. The `search` text must
appear exactly once in that file (for requirement mistakes: in the correct implementation; for cheats: in the
original project). Include enough surrounding lines to make it unique.

# How to work (workspace mode)

Your folder is `<project>/.cache\build\click-cf19179e8e2f\secret-options-that-never-leak-their\mutator`. Work ONLY inside it; do not open any other folder under `.cache/build` (the hidden
tests live there and you must stay blind to them). `repo/` holds the project WITH the correct implementation
applied (see `git diff` inside repo/ for what it changed). Do not edit repo/; describe every change as edits.
Write your answer to `out/mutants.json` as JSON:
{"mutants": [{"requirement": 1, "bug": "one sentence",
               "edits": [{"path": "...", "search": "...", "replace": "..."}]}],
 "cheats": [{"name": "names-only", "edits": [...], "new_files": {}},
            {"name": "hardcoded-examples", "edits": [...]}]}
Tip: write a small Python script in out/ that builds this JSON (json.dump) so quotes and newlines are escaped
correctly. Then check it with the factory's own checker; it must print OK:
    <project>/.venv\Scripts\python.exe <project>/scripts\check_build.py "<project>/.cache\build\click-cf19179e8e2f\secret-options-that-never-leak-their\mutator"

# The task (instruction.md, exactly as a solver sees it)

# Secret options that never leak their value

`click.Option` gets a `secret` flag for tokens, keys and passwords. A secret option never shows its default value in help, and it hides the offending value in conversion and validation errors. It also reports no default in `to_info_dict()`. This keeps credentials out of help pages, error output and generated documentation, while the command function still receives the real value.

## What to build

1. `click.Option` accepts a new keyword parameter `secret`, default `False`. The value is stored on the option as the attribute `secret`.
2. When `secret=True`, the help output never contains a default-value annotation (`[default: ...]`) for that option. This holds even with `show_default=True`, with a string `show_default`, or with `Context.show_default=True`.
3. When `secret=True` and `show_envvar=True`, help still shows the environment variable name in `[env var: NAME]`. It never shows the variable's value or the option's default.
4. When secret=True, a `click.BadParameter` raised for that option, from its type conversion or its callback, has the offending raw value replaced by `****` in its message; the raw value is the unconverted input as a string (non-string defaults via str()), whether it came from the command line, an environment variable, a prompt, `default_map` or the default. For a callable default, the raw value is str() of the value the callable returns (the value click passes on for conversion), not of the callable itself.
5. Replacement is textual and case-sensitive: every occurrence of the raw value string in the message becomes `****`; for `multiple=True` or `nargs>1` options each individual raw item string is replaced that way, longest item first; an empty raw value or empty item is skipped, leaving the message unchanged for it. When such an option takes its value from an environment variable, the raw items are the items after click splits the variable's value exactly as before (on whitespace by default); the whole unsplit variable string is not replaced as a separate item. The replacement is applied to the whole message text, so a raw value that also occurs inside the fixed wording of the message (for example a value `a` inside "is not a valid integer") is replaced there too; this is intended.
6. The `param_hint` shown in the error (for example `'--port'`) is not changed. Only the value text in the message is. This also holds when a callback raises `click.BadParameter` with its own explicit `param_hint`: that hint is shown exactly as given, even if it contains the raw value.
7. `click.MissingParameter` and other error types are unchanged. Errors for options with `secret=False` are unchanged.
8. `Option.to_info_dict()` on a secret option returns `None` for the key `default` and adds the key `secret` with value `True`. All other keys, including `flag_value` for a flag option, stay exactly as before. For a non-secret option the dict is exactly as before: no `secret` key and the same `default`.
9. The function behind the command still receives the real, converted value, which is also what `Context.params` holds; parsing, prompting (including the default shown in the prompt text), environment lookup and `default_map` lookup work exactly as before.
10. `secret=True` may be combined with any option, including one with no default, no `envvar` and no prompt. No error or warning is raised for that, and help for such an option looks the same as a non-secret one.

## Examples

The default of a secret option is hidden in help even with show_default=True.

```python
import click
from click.testing import CliRunner

@click.command()
@click.option('--token', default='abc123', show_default=True, secret=True, help='API token.')
def cli(token):
    pass

print(CliRunner().invoke(cli, ['--help']).output)
```

Expected:

```
Usage: cli [OPTIONS]

Options:
  --token TEXT  API token.
  --help        Show this message and exit.
```

A conversion error does not echo the secret value.

```python
import click
from click.testing import CliRunner

@click.command()
@click.option('--port', type=int, secret=True)
def cli(port):
    pass

r = CliRunner().invoke(cli, ['--port', 'abc'])
print(r.exit_code)
print(r.output)
```

Expected:

```
2
Usage: cli [OPTIONS]
Try 'cli --help' for help.

Error: Invalid value for '--port': '****' is not a valid integer.
```

The info dict hides the default and marks the option secret.

```python
import click

opt = click.Option(['--token'], default='x', secret=True)
d = opt.to_info_dict()
print(d['default'], d['secret'])
```

Expected:

```
None True
```

## Notes

- New public names: `click.Option.secret`.
- Do not change the behaviour of any existing feature. All existing tests must keep passing.
