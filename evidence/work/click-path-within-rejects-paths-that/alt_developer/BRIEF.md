You are a senior maintainer of the open-source project click (pallets/click, pinned commit cf19179e8e2fd54c601378cec9e0d21bb12b6fb1).
Implement the feature described in the task below. Your code becomes the answer key of a benchmark task,
so it must follow the task text exactly and must not change anything else.

# Your route

Route B (standalone): put ALL new logic in ONE new private module-level function (outside any class, not a method), written from scratch from the task text, and call it from exactly one place in the existing code. Add no new methods. Do not copy the structure of the nearby code. Keep the rest of the existing code as it is.

Strict: an earlier independent attempt on this task was rejected because it was too similar to another answer key. Avoid the most obvious names and structure; choose your own naming and your own order of steps, while still following the task text exactly.

# Rules

- Follow the task text exactly: names, signatures, defaults, messages, return values, order of checks.
- Keep every existing behaviour unchanged. All of the project's existing tests must keep passing.
- Change only source files under `src/`. Do not create or edit any test file, documentation,
  configuration or packaging file.
- Do not add new third-party dependencies. Match the style of the surrounding code (type hints, docstrings).
- You do NOT get the hidden tests and must not try to find or guess them. Work from the task text only.
- If the task text is unclear on some point, choose the most natural reading and say which in your approach note.

# How to work (workspace mode)

Your folder is `<project>/.cache\build\click-cf19179e8e2f\click-path-within-rejects-paths-that\alt_developer`. Work ONLY inside it and do not open any other folder under `.cache/build`.
`repo/` is your private copy of the project at the pinned commit: edit files under `repo/src/` directly.
Run the project's existing tests in Docker against your change (from the factory folder `<project>/`):
    .venv\Scripts\python scripts\sandbox_run.py "<project>/.cache\build\click-cf19179e8e2f\click-path-within-rejects-paths-that\alt_developer" --existing tests/test_types.py   (one or more test files)
    .venv\Scripts\python scripts\sandbox_run.py "<project>/.cache\build\click-cf19179e8e2f\click-path-within-rejects-paths-that\alt_developer" --existing                      (the whole suite, ~2 minutes)
Try your feature by hand with a small script run the same way:
    .venv\Scripts\python scripts\sandbox_run.py "<project>/.cache\build\click-cf19179e8e2f\click-path-within-rejects-paths-that\alt_developer" --script out/try.py   (your own script in out/; prints its output)
When finished, write a short note (3 to 8 lines) on your approach to `out/approach.md`, then check your
work with the factory's own checker; it must print OK:
    .venv\Scripts\python scripts\check_build.py "<project>/.cache\build\click-cf19179e8e2f\click-path-within-rejects-paths-that\alt_developer"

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
