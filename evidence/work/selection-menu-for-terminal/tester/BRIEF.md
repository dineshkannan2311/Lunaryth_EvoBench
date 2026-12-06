You are a senior test engineer for the open-source project click (pallets/click, pinned commit 08b803cf32ceb2ae6a772c62d5da42757a897d44).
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



# The task (instruction.md, exactly as a solver will see it)

# Selection menu for the terminal

Add `click.selection()`, which shows a numbered list of choices, asks the user to type a number, and returns the chosen string. Wrong input shows an error and asks again.

## What to build

1. Signature: `click.selection(choices, prompt='Select an option', default=None, show_choices=True, err=False)`. It returns the chosen item of `choices` (a sequence of strings).
2. An empty `choices` raises `ValueError`. A `default` that is not `None`, not an int from 1 to `len(choices)` and not one of the choices raises `ValueError`. Both happen before anything is shown.
3. When `show_choices` is true, each choice is printed once, before the first prompt, on its own line as `<number>. <choice>`, numbered from 1. It is not printed again when the prompt repeats.
4. The prompt line is the `prompt` text, then ` [<default>]` when a default is given (the default as passed: a number or a string), then `: `.
5. Input is read the same way as `click.prompt` reads visible input, so `CliRunner` input works and the typed text appears after the prompt in the captured output. Spaces around the input are ignored.
6. A number from 1 to `len(choices)` selects that choice. Empty input selects the default when one is given.
7. Any other input (empty input without a default, text that is not a whole number, or a number out of range) prints `Error: Please enter a number between 1 and <n>.` (n = number of choices) and asks again.
8. With `err=True`, the list, the prompt and the error lines go to stderr instead of stdout.
9. Ctrl+C or end of input raises `click.Abort`, as `click.prompt` does.
10. Existing functions behave exactly as before.

## Examples

Enter selects the default

```python
import click
from click.testing import CliRunner

@click.command()
def cli():
    fruit = click.selection(['apple', 'banana', 'cherry'], prompt='Pick a fruit', default=2)
    click.echo(f'You selected: {fruit}')

print(CliRunner().invoke(cli, input='\n').output, end='')
```

Expected:

```
1. apple
2. banana
3. cherry
Pick a fruit [2]: 
You selected: banana
```

A number out of range, then a valid number

```python
import click
from click.testing import CliRunner

@click.command()
def cli():
    color = click.selection(['red', 'green', 'blue'], prompt='Choose a color')
    click.echo(f'You selected: {color}')

print(CliRunner().invoke(cli, input='4\n2\n').output, end='')
```

Expected:

```
1. red
2. green
3. blue
Choose a color: 4
Error: Please enter a number between 1 and 3.
Choose a color: 2
You selected: green
```

A string default, choices hidden

```python
import click
from click.testing import CliRunner

@click.command()
def cli():
    pet = click.selection(['dog', 'cat'], prompt='Pet', default='cat', show_choices=False)
    click.echo(f'You selected: {pet}')

print(CliRunner().invoke(cli, input='x\n\n').output, end='')
```

Expected:

```
Pet [cat]: x
Error: Please enter a number between 1 and 2.
Pet [cat]: 
You selected: cat
```

## Notes

- New public names: `click.selection`.
- Do not change the behaviour of any existing feature. All existing tests must keep passing.
