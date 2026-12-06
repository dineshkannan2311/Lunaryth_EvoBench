You are a senior maintainer of the open-source project click (pallets/click, pinned commit 08b803cf32ceb2ae6a772c62d5da42757a897d44).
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
