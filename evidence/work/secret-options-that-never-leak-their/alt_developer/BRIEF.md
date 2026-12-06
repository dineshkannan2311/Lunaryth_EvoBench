You are a senior maintainer of the open-source project click (pallets/click, pinned commit cf19179e8e2fd54c601378cec9e0d21bb12b6fb1).
Implement the feature described in the task below. Your code becomes the answer key of a benchmark task,
so it must follow the task text exactly and must not change anything else.

# Your route

Route B (standalone): put ALL new logic in ONE new private module-level function (outside any class, not a method), written from scratch from the task text, and call it from as few places in the existing code as the task allows (one where possible). Add no new methods beyond the public names the task requires. Do not copy the structure of the nearby code. Keep the rest of the existing code as it is.

# Rules

- Follow the task text exactly: names, signatures, defaults, messages, return values, order of checks.
- Keep every existing behaviour unchanged. All of the project's existing tests must keep passing.
- Change only source files under `src/`. Do not create or edit any test file, documentation,
  configuration or packaging file.
- Do not add new third-party dependencies. Match the style of the surrounding code (type hints, docstrings).
- You do NOT get the hidden tests and must not try to find or guess them. Work from the task text only.
- If the task text is unclear on some point, choose the most natural reading and say which in your approach note.

# How to work (workspace mode)

Your folder is `<project>/.cache\build\click-cf19179e8e2f\secret-options-that-never-leak-their\alt_developer`. Work ONLY inside it and do not open any other folder under `.cache/build`.
`repo/` is your private copy of the project at the pinned commit: edit files under `repo/src/` directly.
Run the project's existing tests in Docker against your change (from the factory folder `<project>/`):
    <project>/.venv\Scripts\python.exe <project>/scripts\sandbox_run.py "<project>/.cache\build\click-cf19179e8e2f\secret-options-that-never-leak-their\alt_developer" --existing tests/test_x.py   (one or more test files)
    <project>/.venv\Scripts\python.exe <project>/scripts\sandbox_run.py "<project>/.cache\build\click-cf19179e8e2f\secret-options-that-never-leak-their\alt_developer" --existing   (the whole suite; can take a few minutes)
Try your feature by hand with a small script run the same way:
    <project>/.venv\Scripts\python.exe <project>/scripts\sandbox_run.py "<project>/.cache\build\click-cf19179e8e2f\secret-options-that-never-leak-their\alt_developer" --script out/try.py   (your own script in out/; prints its output)
When finished, write a short note (3 to 8 lines) on your approach to `out/approach.md`, then check your
work with the factory's own checker; it must print OK:
    <project>/.venv\Scripts\python.exe <project>/scripts\check_build.py "<project>/.cache\build\click-cf19179e8e2f\secret-options-that-never-leak-their\alt_developer"

# The task (instruction.md, exactly as a solver will see it)

# Secret options that never leak their value

`click.Option` gets a `secret` flag for tokens, keys and passwords. A secret option never shows its default value in help, and it hides the offending value in conversion and validation errors. It also reports no default in `to_info_dict()`. This keeps credentials out of help pages, error output and generated documentation, while the command function still receives the real value.

## What to build

1. `click.Option` accepts a new keyword parameter `secret`, default `False`. The value is stored on the option as the attribute `secret`.
2. When `secret=True`, the help output never contains a default-value annotation (`[default: ...]`) for that option. This holds even with `show_default=True`, with a string `show_default`, or with `Context.show_default=True`.
3. When `secret=True` and `show_envvar=True`, help still shows the environment variable name in `[env var: NAME]`. It never shows the variable's value or the option's default.
4. When secret=True, a `click.BadParameter` raised for that option, from its type conversion or its callback, has the offending raw value replaced by `****` in its message; the raw value is the unconverted input as a string (non-string defaults via str()), whether it came from the command line, an environment variable, a prompt, `default_map` or the default.
5. Replacement is textual and case-sensitive: every occurrence of the raw value string in the message becomes `****`; for `multiple=True` or `nargs>1` options each individual raw item string is replaced that way, longest item first; an empty raw value or empty item is skipped, leaving the message unchanged for it.
6. The `param_hint` shown in the error (for example `'--port'`) is not changed. Only the value text in the message is.
7. `click.MissingParameter` and other error types are unchanged. Errors for options with `secret=False` are unchanged.
8. `Option.to_info_dict()` on a secret option returns `None` for the key `default` and adds the key `secret` with value `True`. For a non-secret option the dict is exactly as before: no `secret` key and the same `default`.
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
