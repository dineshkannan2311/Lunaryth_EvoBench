# Redact conversion errors for sensitive options

Mark options that accept passwords or tokens as sensitive so rejected values are not exposed in Click validation errors and configured defaults are not displayed in help or prompts.

## What to build

1. Add keyword-only `sensitive: bool = False` to `click.Option` and accept it through `click.option`; store it unchanged as `click.Option.sensitive`, without runtime type validation, and apply the rules below only when it is truthy. Whether `to_info_dict` includes the new sensitivity attribute is not checked.
2. For a sensitive option, omit only the default annotation from help without evaluating a default solely for display, even if option or context `show_default` is enabled or the option supplies a custom `show_default` string. This suppression is for help only: the existing default entry in `to_info_dict` stays exactly as before.
3. For a sensitive option, hide the default annotation on the initial input prompt and all retries regardless of `show_default`, without changing Enter-to-accept behavior, empty-input handling, `hide_input`, or confirmation behavior. For a boolean flag prompt, omit the entire bracketed annotation, as `click.confirm` does when `show_default` is false; do not substitute `[y/n]`.
4. When sensitive-option conversion or its parameter callback raises a redaction-eligible `click.BadParameter`, raise a fresh `click.BadParameter` with exactly "Invalid sensitive value.", a hint containing only the declared option spellings in normal hint order (including aliases and secondary flags, not the destination name), and no original error displayed through exception chaining. The exact quoting of spellings that themselves contain quotes is not checked.
5. Apply redaction only to conversion and parameter callback errors during normal option processing, from every source including the command line, explicit and automatic environment variables, the default map, option defaults, and prompts. Conversion here means converting an obtained value, not extracting or preparing it from its source. Calls to `split_envvar_value` while extracting an environment value or splitting a default-map string are source preparation, so errors from those calls are not redacted. A `click.BadParameter` raised by a default factory itself, before conversion or the parameter callback, is likewise not redacted. Keep existing processing order, eager exits, and handling of missing, empty, and repeated inputs.
6. If a replaced error is displayed during an option prompt retry, print exactly "Error: Invalid sensitive value." followed by a newline, then retry normally. This replaces any existing hidden-input error wording for that failure.
7. Do not replace `click.MissingParameter`, even though it is a subclass of `click.BadParameter`; this exception takes precedence over redaction. Do not replace other exception types.
8. Sensitivity does not change value resolution, source reporting, successful conversion, or the values passed to callbacks. It does not redact argv, environment variables, or application-written output.

## Examples

An invalid command-line value is not shown in the error.

```python
import click
from click.testing import CliRunner

@click.command()
@click.option('--token', type=int, sensitive=True)
def cli(token):
    pass

result = CliRunner().invoke(cli, ['--token', 'secret'])
print(result.output.splitlines()[-1])
```

Expected:

```
Error: Invalid value for '--token': Invalid sensitive value.
```

A rejected prompted value is redacted before the retry.

```python
import click
from click.testing import CliRunner

@click.command()
@click.option('--token', prompt=True, type=int, sensitive=True)
def cli(token):
    click.echo('Accepted')

result = CliRunner().invoke(cli, [], input='abc\n42\n')
print(result.output, end='')
```

Expected:

```
Token: abc
Error: Invalid sensitive value.
Token: 42
Accepted
```

## Notes

- New public names: `click.Option.sensitive`.
- Apart from the sensitive-option behavior specified above, existing behavior stays exactly as before.
