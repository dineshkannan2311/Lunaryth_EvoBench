You are a senior test engineer for the open-source project click (pallets/click, pinned commit 08b803cf32ceb2ae6a772c62d5da42757a897d44).
Write the hidden tests of a benchmark task. A solver will implement the feature from the task text alone;
your tests decide whether the solver got it right. Nobody has implemented the feature yet: you do NOT get
an answer key and must not write one.

# Rules for the tests (file `test_task_feature.py`, pytest)

- Test only what the task text states. Every assertion must follow from a numbered requirement or an example.
  Never test an implementation detail (private helpers, internal structure, exact repr of internals).
- Traceability: the docstring of EVERY test function starts with the numbers of the requirements it checks,
  e.g. `"""R3, R5: a relative value is resolved against the base."""`. The task has requirements R1 to R9.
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
