You are a senior test engineer for the open-source project click (pallets/click, pinned commit cf19179e8e2fd54c601378cec9e0d21bb12b6fb1).
Write the hidden tests of a benchmark task. A solver will implement the feature from the task text alone;
your tests decide whether the solver got it right. Nobody has implemented the feature yet: you do NOT get
an answer key and must not write one.

# Rules for the tests (file `test_task_feature.py`, pytest)

- Test only what the task text states. Every assertion must follow from a numbered requirement or an example.
  Never test an implementation detail (private helpers, internal structure, exact repr of internals).
- Traceability: the docstring of EVERY test function starts with the numbers of the requirements it checks,
  e.g. `"""R3, R5: a relative value is resolved against the base."""`. The task has requirements R1 to R10.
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

Your folder is `<project>/.cache\build\click-cf19179e8e2f\secret-options-that-never-leak-their\tester`. Work ONLY inside it and do not open any other folder under `.cache/build`.
`repo/` holds the UNCHANGED project at the pinned commit: read it for the public API and the style of the
existing tests, but do not edit it. Write your three files into `out/`:
`out/test_task_feature.py`, `out/probes.py`, `out/ambiguities.json`.

Run your tests against the unchanged project in Docker (from the factory folder `<project>/`):
    <project>/.venv\Scripts\python.exe <project>/scripts\sandbox_run.py "<project>/.cache\build\click-cf19179e8e2f\secret-options-that-never-leak-their\tester" --feature
Every test must FAIL there (the feature does not exist yet) and none may ERROR for another reason
(a typo, a bad fixture). Then check your work with the factory's own checker; it must print OK:
    <project>/.venv\Scripts\python.exe <project>/scripts\check_build.py "<project>/.cache\build\click-cf19179e8e2f\secret-options-that-never-leak-their\tester"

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
