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

# IP address parameter type

Add a parameter type `click.IPAddress` that turns a command-line string into an `ipaddress.IPv4Address` or `ipaddress.IPv6Address` object, optionally limited to one IP version. Invalid input gives click's usual "Invalid value" error.

## What to build

1. `click.IPAddress` is a subclass of `click.ParamType` and is available as `click.IPAddress`.
2. `click.IPAddress(version=None)` takes one optional argument `version`: `None`, `4` or `6`. Any other value raises `ValueError` when the type is created.
3. With `version=None`, a valid IPv4 string converts to an `ipaddress.IPv4Address` and a valid IPv6 string converts to an `ipaddress.IPv6Address`.
4. With `version=4`, only a valid IPv4 string is accepted (result: `ipaddress.IPv4Address`); with `version=6`, only a valid IPv6 string is accepted (result: `ipaddress.IPv6Address`). Everything else fails, including a valid address of the other version.
5. An `ipaddress.IPv4Address` or `ipaddress.IPv6Address` object given as the value (for example as a default) is returned unchanged when its version is allowed, and fails otherwise.
6. A failure uses the type's normal fail path (`click.BadParameter`), so the command exits with code 2. The message is `'<value>' is not a valid IP address.` for `version=None`, `'<value>' is not a valid IPv4 address.` for 4 and `'<value>' is not a valid IPv6 address.` for 6, where `<value>` is `str()` of the given value.
7. The type's `name` is `ip`, `ipv4` or `ipv6` (for `version` None, 4, 6), so help shows the metavar `IP`, `IPV4` or `IPV6`.
8. `to_info_dict()` returns a dict with `param_type` equal to `IPAddress`, `name` as above, and `version` equal to the `version` argument.
9. Existing types and commands behave exactly as before.

## Examples

Both IP versions are accepted by default

```python
import click
from click.testing import CliRunner

@click.command()
@click.option('--ip', type=click.IPAddress(), required=True)
def cli(ip):
    click.echo(f'{type(ip).__name__} {ip}')

runner = CliRunner()
print(runner.invoke(cli, ['--ip', '192.168.1.1']).output, end='')
print(runner.invoke(cli, ['--ip', '::1']).output, end='')
```

Expected:

```
IPv4Address 192.168.1.1
IPv6Address ::1
```

version=4 rejects an IPv6 address

```python
import click
from click.testing import CliRunner

@click.command()
@click.option('--ip', type=click.IPAddress(version=4))
def cli(ip):
    pass

result = CliRunner().invoke(cli, ['--ip', '::1'])
print(result.exit_code)
print(result.output, end='')
```

Expected:

```
2
Usage: cli [OPTIONS]
Try 'cli --help' for help.

Error: Invalid value for '--ip': '::1' is not a valid IPv4 address.
```

An invalid string, and the metavar in help

```python
import click
from click.testing import CliRunner

@click.command()
@click.option('--ip', type=click.IPAddress(version=4), help='An IPv4 address.')
def cli(ip):
    pass

runner = CliRunner()
print(runner.invoke(cli, ['--ip', 'not-an-ip']).output.splitlines()[-1])
print(runner.invoke(cli, ['--help']).output, end='')
```

Expected:

```
Error: Invalid value for '--ip': 'not-an-ip' is not a valid IPv4 address.
Usage: cli [OPTIONS]

Options:
  --ip IPV4  An IPv4 address.
  --help     Show this message and exit.
```

Info dict

```python
import click
print(click.IPAddress(version=6).to_info_dict())
```

Expected:

```
{'param_type': 'IPAddress', 'name': 'ipv6', 'version': 6}
```

## Notes

- New public names: `click.IPAddress`.
- Do not change the behaviour of any existing feature. All existing tests must keep passing.
