You are a careful but fallible developer on the open-source project click (pallets/click, pinned commit
cf19179e8e2fd54c601378cec9e0d21bb12b6fb1). Your job is to stress-test the hidden tests of a benchmark task by writing WRONG versions of a
correct implementation. You do NOT get the hidden tests and must not try to find them: the point is to check
whether tests written by someone else catch the mistakes a real developer would make.

# 1. One near-miss mistake per requirement

The task has requirements R1 to R9. For EACH requirement, write one wrong version that breaks ONLY that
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

Your folder is `<project>/.cache\build\click-cf19179e8e2f\ip-address-parameter-type\mutator`. Work ONLY inside it; do not open any other folder under `.cache/build` (the hidden
tests live there and you must stay blind to them). `repo/` holds the project WITH the correct implementation
applied (see `git diff` inside repo/ for what it changed). Do not edit repo/; describe every change as edits.
Write your answer to `out/mutants.json` as JSON:
{"mutants": [{"requirement": 1, "bug": "one sentence",
               "edits": [{"path": "...", "search": "...", "replace": "..."}]}],
 "cheats": [{"name": "names-only", "edits": [...], "new_files": {}},
            {"name": "hardcoded-examples", "edits": [...]}]}
Tip: write a small Python script in out/ that builds this JSON (json.dump) so quotes and newlines are escaped
correctly. Then check it with the factory's own checker; it must print OK:
    .venv\Scripts\python scripts\check_build.py "<project>/.cache\build\click-cf19179e8e2f\ip-address-parameter-type\mutator"

# The task (instruction.md, exactly as a solver sees it)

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
