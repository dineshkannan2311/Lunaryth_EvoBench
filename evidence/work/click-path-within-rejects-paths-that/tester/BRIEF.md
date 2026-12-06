You are a senior test engineer for the open-source project click (pallets/click, pinned commit cf19179e8e2fd54c601378cec9e0d21bb12b6fb1).
Write the hidden tests of a benchmark task. A solver will implement the feature from the task text alone;
your tests decide whether the solver got it right. Nobody has implemented the feature yet: you do NOT get
an answer key and must not write one.

# Rules for the tests (file `test_task_feature.py`, pytest)

- Test only what the task text states. Every assertion must follow from a numbered requirement or an example.
  Never test an implementation detail (private helpers, internal structure, exact repr of internals).
- Traceability: the docstring of EVERY test function starts with the numbers of the requirements it checks,
  e.g. `"""R3, R5: a relative value is resolved against the base."""`. The task has requirements R1 to R11.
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

Your folder is `<project>/.cache\build\click-cf19179e8e2f\click-path-within-rejects-paths-that\tester`. Work ONLY inside it and do not open any other folder under `.cache/build`.
`repo/` holds the UNCHANGED project at the pinned commit: read it for the public API and the style of the
existing tests, but do not edit it. Write your three files into `out/`:
`out/test_task_feature.py`, `out/probes.py`, `out/ambiguities.json`.

Run your tests against the unchanged project in Docker (from the factory folder `<project>/`):
    .venv\Scripts\python scripts\sandbox_run.py "<project>/.cache\build\click-cf19179e8e2f\click-path-within-rejects-paths-that\tester" --feature
Every test must FAIL there (the feature does not exist yet) and none may ERROR for another reason
(a typo, a bad fixture). Then check your work with the factory's own checker; it must print OK:
    .venv\Scripts\python scripts\check_build.py "<project>/.cache\build\click-cf19179e8e2f\click-path-within-rejects-paths-that\tester"

# The task (instruction.md, exactly as a solver will see it)

# click.Path(within=...) rejects paths that escape a base directory

Tools that write exports or read templates take a path from the user and must keep it inside a working folder. Today a value such as ../../etc/passwd, an absolute path, or a symlink pointing elsewhere passes `click.Path` unchecked, so every tool writes its own fragile check. A new keyword-only `within` parameter on `click.Path` makes the type resolve the value to its real absolute location and reject it with `click.BadParameter` when it is not the base directory itself or something inside it.

## What to build

1. `click.Path` accepts a new keyword-only parameter `within` (`str | os.PathLike[str] | None`, default `None`), stored unchanged as the attribute `within`; the positional parameter order is unchanged (`executable` stays last). When `within` is `None`, conversion, returned values, error messages, `to_info_dict` output and shell completion of `click.Path` are exactly as before.
2. When `within` is set, the base directory is the real path of `within`, computed with `os.path.realpath` at conversion time (a relative `within` is therefore resolved against the current working directory at the time of conversion). The base directory does not need to exist.
3. When `within` is set, the value is resolved to its real absolute path with `os.path.realpath`: a relative value is first joined to the `within` directory (not the current working directory), an absolute value is used as given. Because the real path is used, `..` segments are collapsed and symlinks (including a symlinked final component or symlinked parent directories) are followed to their targets. A `bytes` value is decoded with `os.fsdecode` before resolution.
4. The value is accepted only if its real path equals the base directory or lies inside it, compared by whole path components (as if `os.path.commonpath` of both real paths equals the base). A sibling whose name only starts with the base name (`/base2` for base `/base`) is outside. Paths that cannot be compared (e.g. different drives on Windows) are outside. An empty string value resolves to the base itself and is accepted.
5. A value outside the base fails with `click.BadParameter` with the exact message "{Name} '{value}' is outside the allowed directory '{within}'.", where {Name} is the type name in title case as in existing `click.Path` messages ("Path" by default, "File" when only `file_okay` is true, "Directory" when only `dir_okay` is true), e.g. "Path '../x' is outside the allowed directory '/base'.".
6. In that message {value} is `click.format_filename` of the value exactly as the user gave it (not resolved) and {within} is `click.format_filename` of the `within` argument as the developer passed it (not resolved), each wrapped in literal single quotes (not `repr`). On the command line it is the usual usage error, e.g. "Error: Invalid value for '--out': Path '../x' is outside the allowed directory '/base'." with exit code 2.
7. The within check runs before all other `click.Path` checks: a value outside the base directory is rejected with the outside message even when `exists=True` and the path does not exist, or when it would also fail the `file_okay`, `dir_okay`, `readable`, `writable` or `executable` checks.
8. For a value that passes the within check, the existing checks (`exists`, `file_okay`, `dir_okay`, `readable`, `writable`, `executable`) are applied to the resolved real path (so a relative value is checked relative to the `within` directory), and their error messages are unchanged (they still show the value as the user gave it). As before, when the resolved path does not exist and `exists` is false, the remaining checks are skipped and the value is accepted.
9. When `within` is set, the returned value is always the resolved real absolute path (regardless of `resolve_path`), converted with `path_type` exactly as today: `str` when `path_type` is `None` or `str`, `bytes` when `path_type` is `bytes`, otherwise `path_type(resolved)` such as a `pathlib.Path`.
10. With `allow_dash=True` (and `file_okay=True`, as today), the single value `-` is not checked against `within` and is returned as `-` (converted with `path_type`) without resolution, exactly as without `within`. With `allow_dash=False`, `-` is treated as an ordinary relative file name inside the `within` directory.
11. `click.Path.to_info_dict` includes the key "within" only when `within` is not `None`, with the value `os.fspath(within)` (a `str`); when `within` is `None` the returned dict is exactly the same as before (no "within" key).

## Examples

A relative value that climbs out of the base directory is rejected; the error names the value and the base as given.

```python
import click
t = click.Path(within="/srv/data")
try:
    t.convert("../../etc/passwd", None, None)
except click.BadParameter as e:
    print(e.message)
```

Expected:

```
Path '../../etc/passwd' is outside the allowed directory '/srv/data'.
```

A relative value is resolved against the base directory, not the working directory, and the resolved absolute path is returned (POSIX, base without symlinks).

```python
import click, pathlib
print(click.Path(within="/srv/data").convert("reports/../out.csv", None, None))
print(repr(click.Path(within="/srv/data", path_type=pathlib.Path).convert("/srv/data", None, None)))
print(click.Path(within="/srv/data", allow_dash=True).convert("-", None, None))
```

Expected:

```
/srv/data/out.csv
PosixPath('/srv/data')
-
```

Used in a command: an option outside the base fails as a usage error even when exists=True would also fail; the File name is used when only files are allowed.

```python
import click
from click.testing import CliRunner

@click.command()
@click.option("--out", type=click.Path(exists=True, dir_okay=False, within="/srv/data"))
def cli(out):
    click.echo(out)

result = CliRunner().invoke(cli, ["--out", "/srv/data2/x"])
print(result.exit_code)
print(result.output)
```

Expected:

```
2
Usage: cli [OPTIONS]
Try 'cli --help' for help.

Error: Invalid value for '--out': File '/srv/data2/x' is outside the allowed directory '/srv/data'.
```

to_info_dict reports within only when it is set.

```python
import click
print(click.Path(within="base").to_info_dict()["within"])
print("within" in click.Path().to_info_dict())
```

Expected:

```
base
False
```

## Notes

- New public names: `click.Path.within`.
- Do not change the behaviour of any existing feature. All existing tests must keep passing.
