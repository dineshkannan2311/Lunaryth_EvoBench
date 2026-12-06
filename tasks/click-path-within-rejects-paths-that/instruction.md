# click.Path(within=...) rejects paths that escape a base directory

Tools that write exports or read templates take a path from the user and must keep it inside a working folder. Today a value such as ../../etc/passwd, an absolute path, or a symlink pointing elsewhere passes `click.Path` unchecked, so every tool writes its own fragile check. A new keyword-only `within` parameter on `click.Path` makes the type resolve the value to its real absolute location and reject it with `click.BadParameter` when it is not the base directory itself or something inside it.

## What to build

1. `click.Path` accepts a new keyword-only parameter `within` (`str | os.PathLike[str] | None`, default `None`), stored unchanged as the attribute `within`; the positional parameter order is unchanged (`executable` stays last). When `within` is `None`, conversion, returned values, error messages, `to_info_dict` output and shell completion of `click.Path` are exactly as before. Shell completion (`shell_complete`) is also exactly as before when `within` is set: it is not made relative to the `within` directory and does not filter by it. The `within` argument is not validated when `click.Path` is constructed (it is only stored); the behaviour for a `within` that is not a `str` or `os.PathLike[str]` is not checked.
2. When `within` is set, the base directory is the real path of `within`, computed with `os.path.realpath` at conversion time (a relative `within` is therefore resolved against the current working directory at the time of conversion). The base directory does not need to exist. "Set" means any value other than `None`: an empty string `within=""` is set, and its base directory is `os.path.realpath("")`, i.e. the current working directory at the time of conversion.
3. When `within` is set, the value is resolved to its real absolute path with `os.path.realpath`: a relative value is first joined to the `within` directory (not the current working directory), an absolute value is used as given. Because the real path is used, `..` segments are collapsed and symlinks (including a symlinked final component or symlinked parent directories) are followed to their targets. A `bytes` value is decoded with `os.fsdecode` before resolution.
4. The value is accepted only if its real path equals the base directory or lies inside it, compared by whole path components (as if `os.path.commonpath` of both real paths equals the base). A sibling whose name only starts with the base name (`/base2` for base `/base`) is outside. Paths that cannot be compared (e.g. different drives on Windows) are outside. An empty string value resolves to the base itself and is accepted. The comparison uses the result of `os.path.realpath` in its default non-strict mode, which follows a symlink even when its target does not exist: a dangling symlink inside the base whose target would lie outside the base is outside and is rejected, and a dangling symlink whose target would lie inside the base passes the within check (the checks of requirement 8 then apply to that non-existent target).
5. A value outside the base fails with `click.BadParameter` with the exact message "{Name} '{value}' is outside the allowed directory '{within}'.", where {Name} is the type name in title case as in existing `click.Path` messages ("Path" by default, "File" when only `file_okay` is true, "Directory" when only `dir_okay` is true, and "Path" as today when both `file_okay` and `dir_okay` are false), e.g. "Path '../x' is outside the allowed directory '/base'.".
6. In that message {value} is `click.format_filename` of the value exactly as the user gave it (not resolved) and {within} is `click.format_filename` of the `within` argument as the developer passed it (not resolved), each wrapped in literal single quotes (not `repr`). On the command line it is the usual usage error, e.g. "Error: Invalid value for '--out': Path '../x' is outside the allowed directory '/base'." with exit code 2.
7. The within check runs before all other `click.Path` checks: a value outside the base directory is rejected with the outside message even when `exists=True` and the path does not exist, or when it would also fail the `file_okay`, `dir_okay`, `readable`, `writable` or `executable` checks.
8. For a value that passes the within check, the existing checks (`exists`, `file_okay`, `dir_okay`, `readable`, `writable`, `executable`) are applied to the resolved real path (so a relative value is checked relative to the `within` directory), and their error messages are unchanged (they still show the value as the user gave it). As before, when the resolved path does not exist and `exists` is false, the remaining checks are skipped and the value is accepted.
9. When `within` is set, the returned value (for every value except the dash of requirement 10) is always the resolved real absolute path (regardless of `resolve_path`), converted with `path_type` exactly as today: `str` when `path_type` is `None` or `str`, `bytes` when `path_type` is `bytes`, otherwise `path_type(resolved)` such as a `pathlib.Path`.
10. With `allow_dash=True` (and `file_okay=True`, as today), the single value `-` is not checked against `within` and is returned as `-` (converted with `path_type`) without resolution, exactly as without `within`; in particular a `bytes` value `b'-'` with `path_type` `None` is returned unchanged as `b'-'`, as click does today. With `allow_dash=False`, `-` is treated as an ordinary relative file name inside the `within` directory.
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
