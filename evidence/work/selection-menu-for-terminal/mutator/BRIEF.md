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

Your folder is `<project>/.cache\build\click-cf19179e8e2f\selection-menu-for-terminal\mutator`. Work ONLY inside it; do not open any other folder under `.cache/build` (the hidden
tests live there and you must stay blind to them). `repo/` holds the project WITH the correct implementation
applied (see `git diff` inside repo/ for what it changed). Do not edit repo/; describe every change as edits.
Write your answer to `out/mutants.json` as JSON:
{"mutants": [{"requirement": 1, "bug": "one sentence",
               "edits": [{"path": "...", "search": "...", "replace": "..."}]}],
 "cheats": [{"name": "names-only", "edits": [...], "new_files": {}},
            {"name": "hardcoded-examples", "edits": [...]}]}
Tip: write a small Python script in out/ that builds this JSON (json.dump) so quotes and newlines are escaped
correctly. Then check it with the factory's own checker; it must print OK:
    .venv\Scripts\python scripts\check_build.py "<project>/.cache\build\click-cf19179e8e2f\selection-menu-for-terminal\mutator"

# The task (instruction.md, exactly as a solver sees it)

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
