import os
import pathlib

import pytest

import click
from click.testing import CliRunner


def _real(p):
    return os.path.realpath(os.fspath(p))


def _make_base(tmp_path):
    base = tmp_path / "base"
    base.mkdir()
    return base


def _outside_message(exc_info, expected):
    assert exc_info.value.message == expected


# --- R1: parameter, attribute, unchanged behaviour when within is None -------


def test_within_attribute_stored_unchanged():
    """R1: within defaults to None and is stored unchanged as the attribute within."""
    assert click.Path().within is None
    assert click.Path(within=None).within is None
    assert click.Path(within="some/base").within == "some/base"
    p = pathlib.Path("some/base")
    t = click.Path(within=p)
    assert t.within is p


def test_within_is_keyword_only_and_positional_order_unchanged():
    """R1: within is keyword-only; executable stays the last positional parameter."""
    t = click.Path(False, True, True, False, True, False, False, None, True, within=None)
    assert t.executable is True
    assert t.within is None
    with pytest.raises(TypeError):
        click.Path(False, True, True, False, True, False, False, None, False, "base")


def test_within_none_conversion_unchanged(tmp_path, monkeypatch):
    """R1: with within=None, values are returned and errors raised exactly as before."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "f.txt").write_text("x")
    assert click.Path(within=None).convert("../rel/x", None, None) == "../rel/x"
    assert click.Path(within=None).convert("f.txt", None, None) == "f.txt"
    with pytest.raises(click.BadParameter) as exc_info:
        click.Path(exists=True, within=None).convert("nope", None, None)
    assert exc_info.value.message == "Path 'nope' does not exist."


def test_within_none_info_dict_and_completion_unchanged():
    """R1, R11: with within=None, to_info_dict and shell completion are unchanged."""
    for kwargs in ({}, {"dir_okay": False}, {"file_okay": False}, {"exists": True}):
        new = click.Path(within=None, **kwargs)
        old = click.Path(**kwargs)
        assert new.to_info_dict() == old.to_info_dict()
        assert "within" not in new.to_info_dict()
        got = new.shell_complete(None, None, "ab")
        want = old.shell_complete(None, None, "ab")
        assert [(c.value, c.type) for c in got] == [(c.value, c.type) for c in want]


# --- R2: base directory ------------------------------------------------------


def test_relative_within_resolved_against_cwd_at_conversion(tmp_path, monkeypatch):
    """R2, R9: a relative within is resolved against the working directory at conversion time."""
    one = tmp_path / "one"
    two = tmp_path / "two"
    one.mkdir()
    two.mkdir()
    t = click.Path(within="base")
    monkeypatch.chdir(one)
    assert t.convert("a.txt", None, None) == os.path.join(_real(one), "base", "a.txt")
    monkeypatch.chdir(two)
    assert t.convert("a.txt", None, None) == os.path.join(_real(two), "base", "a.txt")


def test_base_need_not_exist(tmp_path):
    """R2, R3: the base directory does not need to exist."""
    base = os.path.join(_real(tmp_path), "missing", "base")
    t = click.Path(within=base)
    assert t.convert("x/y.txt", None, None) == os.path.join(base, "x", "y.txt")
    assert t.convert(base, None, None) == base


def test_symlinked_within_uses_its_real_path(tmp_path):
    """R2, R3, R4: a symlinked within is replaced by its real path as the base."""
    real = _make_base(tmp_path)
    link = tmp_path / "link"
    link.symlink_to(real, target_is_directory=True)
    t = click.Path(within=str(link))
    assert t.convert("f.txt", None, None) == os.path.join(_real(real), "f.txt")
    # an absolute value through the real directory is inside the base
    assert t.convert(str(real / "g.txt"), None, None) == os.path.join(_real(real), "g.txt")


# --- R3: value resolution ----------------------------------------------------


def test_relative_value_joined_to_within_not_cwd(tmp_path, monkeypatch):
    """R3, R9: a relative value is joined to the within directory, not the working directory."""
    base = _make_base(tmp_path)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    t = click.Path(within=str(base))
    assert t.convert("sub/../out.csv", None, None) == os.path.join(_real(base), "out.csv")


def test_absolute_value_used_as_given(tmp_path):
    """R3, R4: an absolute value inside the base is accepted and resolved."""
    base = _make_base(tmp_path)
    t = click.Path(within=str(base))
    value = os.path.join(str(base), "a", "..", "b.txt")
    assert t.convert(value, None, None) == os.path.join(_real(base), "b.txt")


def test_dotdot_staying_inside_is_accepted(tmp_path):
    """R3, R4: .. segments are collapsed; a path that stays inside is accepted."""
    base = _make_base(tmp_path)
    t = click.Path(within=str(base))
    assert t.convert("a/b/../../c", None, None) == os.path.join(_real(base), "c")


def test_symlinked_final_component_pointing_outside_rejected(tmp_path):
    """R3, R4, R5: a symlink inside the base that points outside is rejected."""
    base = _make_base(tmp_path)
    secret = tmp_path / "secret.txt"
    secret.write_text("s")
    (base / "evil").symlink_to(secret)
    t = click.Path(within=str(base))
    with pytest.raises(click.BadParameter) as exc_info:
        t.convert("evil", None, None)
    assert exc_info.value.message == (
        f"Path 'evil' is outside the allowed directory '{base}'."
    )


def test_symlinked_parent_directory_pointing_outside_rejected(tmp_path):
    """R3, R4, R5: a symlinked parent directory that leads outside is rejected."""
    base = _make_base(tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()
    (base / "door").symlink_to(outside, target_is_directory=True)
    t = click.Path(within=str(base))
    with pytest.raises(click.BadParameter) as exc_info:
        t.convert("door/new.txt", None, None)
    assert exc_info.value.message == (
        f"Path 'door/new.txt' is outside the allowed directory '{base}'."
    )


def test_symlink_outside_pointing_inside_accepted(tmp_path):
    """R3, R4, R9: an outside symlink whose target is inside the base is accepted; the target is returned."""
    base = _make_base(tmp_path)
    target = base / "data.txt"
    target.write_text("d")
    link = tmp_path / "shortcut.txt"
    link.symlink_to(target)
    t = click.Path(within=str(base))
    assert t.convert(str(link), None, None) == _real(target)


def test_symlink_inside_pointing_inside_accepted(tmp_path):
    """R3, R4, R9: a symlink inside the base pointing to another place inside is followed."""
    base = _make_base(tmp_path)
    (base / "real").mkdir()
    (base / "alias").symlink_to(base / "real", target_is_directory=True)
    t = click.Path(within=str(base))
    assert t.convert("alias/f.txt", None, None) == os.path.join(_real(base), "real", "f.txt")


def test_bytes_value_decoded(tmp_path):
    """R3, R9: a bytes value is decoded with os.fsdecode; with path_type None a str is returned."""
    base = _make_base(tmp_path)
    t = click.Path(within=str(base))
    rv = t.convert(b"sub/f.txt", None, None)
    assert rv == os.path.join(_real(base), "sub", "f.txt")
    assert isinstance(rv, str)


def test_bytes_value_outside_rejected(tmp_path):
    """R3, R5, R6: an outside bytes value is rejected; the message shows the decoded value."""
    base = _make_base(tmp_path)
    t = click.Path(within=str(base))
    with pytest.raises(click.BadParameter) as exc_info:
        t.convert(b"../x", None, None)
    assert exc_info.value.message == (
        f"Path '../x' is outside the allowed directory '{base}'."
    )


# --- R4: inside / outside comparison -----------------------------------------


def test_base_itself_accepted(tmp_path):
    """R4, R9: the base directory itself is accepted."""
    base = _make_base(tmp_path)
    t = click.Path(within=str(base))
    assert t.convert(str(base), None, None) == _real(base)
    assert t.convert(".", None, None) == _real(base)
    assert t.convert(str(base) + "/", None, None) == _real(base)


def test_empty_value_is_base(tmp_path):
    """R4, R9: an empty string value resolves to the base itself and is accepted."""
    base = _make_base(tmp_path)
    assert click.Path(within=str(base)).convert("", None, None) == _real(base)


def test_sibling_with_same_prefix_is_outside(tmp_path):
    """R4, R5: a sibling whose name starts with the base name is outside."""
    base = _make_base(tmp_path)
    sibling = tmp_path / "base2"
    sibling.mkdir()
    t = click.Path(within=str(base))
    value = str(sibling / "x")
    with pytest.raises(click.BadParameter) as exc_info:
        t.convert(value, None, None)
    assert exc_info.value.message == (
        f"Path '{value}' is outside the allowed directory '{base}'."
    )
    with pytest.raises(click.BadParameter):
        t.convert("../base2", None, None)


def test_parent_of_base_is_outside(tmp_path):
    """R4, R5: the parent of the base and the root are outside."""
    base = _make_base(tmp_path)
    t = click.Path(within=str(base))
    with pytest.raises(click.BadParameter) as exc_info:
        t.convert("..", None, None)
    assert exc_info.value.message == (
        f"Path '..' is outside the allowed directory '{base}'."
    )
    with pytest.raises(click.BadParameter):
        t.convert("/", None, None)


# --- R5, R6: message -------------------------------------------------------


def test_example_outside_message():
    """R3, R5, R6: example 1, a relative value climbing out of the base."""
    t = click.Path(within="/srv/data")
    with pytest.raises(click.BadParameter) as exc_info:
        t.convert("../../etc/passwd", None, None)
    assert exc_info.value.message == (
        "Path '../../etc/passwd' is outside the allowed directory '/srv/data'."
    )


def test_message_type_names():
    """R5: the type name is Path, File or Directory as in existing messages."""
    cases = [
        ({}, "Path"),
        ({"dir_okay": False}, "File"),
        ({"file_okay": False}, "Directory"),
    ]
    for kwargs, name in cases:
        t = click.Path(within="/base", **kwargs)
        with pytest.raises(click.BadParameter) as exc_info:
            t.convert("../x", None, None)
        assert exc_info.value.message == (
            f"{name} '../x' is outside the allowed directory '/base'."
        )


def test_message_shows_value_and_within_as_given(tmp_path, monkeypatch):
    """R2, R6: the message shows the value and the within argument unresolved, as given."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "base").mkdir()
    t = click.Path(within="base/")
    with pytest.raises(click.BadParameter) as exc_info:
        t.convert("./a/../../escape", None, None)
    assert exc_info.value.message == (
        "Path './a/../../escape' is outside the allowed directory 'base/'."
    )


def test_message_with_pathlike_within(tmp_path):
    """R6: a PathLike within is shown with click.format_filename, in single quotes."""
    t = click.Path(within=pathlib.PurePosixPath("/srv/data"))
    with pytest.raises(click.BadParameter) as exc_info:
        t.convert("/srv/other", None, None)
    assert exc_info.value.message == (
        "Path '/srv/other' is outside the allowed directory '/srv/data'."
    )


def test_message_with_symlinked_within_shows_link(tmp_path):
    """R2, R6: a symlinked within is shown as the developer passed it, not resolved."""
    real = _make_base(tmp_path)
    link = tmp_path / "link"
    link.symlink_to(real, target_is_directory=True)
    t = click.Path(within=str(link))
    with pytest.raises(click.BadParameter) as exc_info:
        t.convert("../x", None, None)
    assert exc_info.value.message == (
        f"Path '../x' is outside the allowed directory '{link}'."
    )


def test_command_line_usage_error(tmp_path):
    """R5, R6: on the command line an outside value is a usage error with exit code 2."""

    @click.command()
    @click.option("--out", type=click.Path(within="/base"))
    def cli(out):
        click.echo(out)

    result = CliRunner().invoke(cli, ["--out", "../x"])
    assert result.exit_code == 2
    assert (
        "Error: Invalid value for '--out': Path '../x' is outside the allowed "
        "directory '/base'." in result.output
    )


def test_example_command_with_exists_and_file_name():
    """R5, R6, R7: example 3, File name and outside message even with exists=True."""

    @click.command()
    @click.option(
        "--out", type=click.Path(exists=True, dir_okay=False, within="/srv/data")
    )
    def cli(out):
        click.echo(out)

    result = CliRunner().invoke(cli, ["--out", "/srv/data2/x"])
    assert result.exit_code == 2
    assert result.output == (
        "Usage: cli [OPTIONS]\n"
        "Try 'cli --help' for help.\n"
        "\n"
        "Error: Invalid value for '--out': File '/srv/data2/x' is outside the "
        "allowed directory '/srv/data'.\n"
    )


def test_command_line_inside_value_returned_resolved(tmp_path):
    """R3, R9: on the command line an inside value reaches the callback as the resolved path."""
    base = _make_base(tmp_path)

    @click.command()
    @click.argument("p", type=click.Path(within=str(base)))
    def cli(p):
        click.echo(p)

    result = CliRunner().invoke(cli, ["x/../y.txt"])
    assert result.exit_code == 0, result.output
    assert result.output == os.path.join(_real(base), "y.txt") + "\n"


# --- R7: within check first --------------------------------------------------


def test_outside_checked_before_exists(tmp_path):
    """R7: an outside, missing value gets the outside message even with exists=True."""
    base = _make_base(tmp_path)
    t = click.Path(within=str(base), exists=True)
    with pytest.raises(click.BadParameter) as exc_info:
        t.convert("../missing.txt", None, None)
    assert exc_info.value.message == (
        f"Path '../missing.txt' is outside the allowed directory '{base}'."
    )


def test_outside_checked_before_dir_okay(tmp_path):
    """R7: an outside existing directory gets the outside message, not 'is a directory'."""
    base = _make_base(tmp_path)
    (tmp_path / "other").mkdir()
    t = click.Path(within=str(base), exists=True, dir_okay=False)
    with pytest.raises(click.BadParameter) as exc_info:
        t.convert("../other", None, None)
    assert exc_info.value.message == (
        f"File '../other' is outside the allowed directory '{base}'."
    )


def test_outside_checked_before_file_okay(tmp_path):
    """R7: an outside existing file gets the outside message, not 'is a file'."""
    base = _make_base(tmp_path)
    (tmp_path / "f.txt").write_text("x")
    t = click.Path(within=str(base), exists=True, file_okay=False)
    with pytest.raises(click.BadParameter) as exc_info:
        t.convert("../f.txt", None, None)
    assert exc_info.value.message == (
        f"Directory '../f.txt' is outside the allowed directory '{base}'."
    )


def test_outside_checked_before_executable(tmp_path):
    """R7: an outside non-executable file gets the outside message, not 'is not executable'."""
    base = _make_base(tmp_path)
    f = tmp_path / "plain.txt"
    f.write_text("x")
    f.chmod(0o644)
    t = click.Path(within=str(base), exists=True, executable=True)
    with pytest.raises(click.BadParameter) as exc_info:
        t.convert(str(f), None, None)
    assert exc_info.value.message == (
        f"Path '{f}' is outside the allowed directory '{base}'."
    )


# --- R8: existing checks on the resolved path ---------------------------------


def test_exists_checked_relative_to_within(tmp_path, monkeypatch):
    """R8, R9: exists is checked on the resolved path, relative to within, not the working directory."""
    base = _make_base(tmp_path)
    (base / "data.csv").write_text("x")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    t = click.Path(within=str(base), exists=True, dir_okay=False)
    assert t.convert("data.csv", None, None) == os.path.join(_real(base), "data.csv")


def test_exists_message_unchanged_for_inside_value(tmp_path, monkeypatch):
    """R8: a missing inside value with exists=True keeps the existing message with the value as given."""
    base = _make_base(tmp_path)
    # a file with that name in the working directory must not count
    monkeypatch.chdir(tmp_path)
    (tmp_path / "missing.txt").write_text("x")
    t = click.Path(within=str(base), exists=True)
    with pytest.raises(click.BadParameter) as exc_info:
        t.convert("missing.txt", None, None)
    assert exc_info.value.message == "Path 'missing.txt' does not exist."


def test_dir_okay_message_unchanged_for_inside_value(tmp_path):
    """R8: an inside directory with dir_okay=False keeps the 'is a directory' message."""
    base = _make_base(tmp_path)
    (base / "sub").mkdir()
    t = click.Path(within=str(base), dir_okay=False)
    with pytest.raises(click.BadParameter) as exc_info:
        t.convert("sub", None, None)
    assert exc_info.value.message == "File 'sub' is a directory."


def test_file_okay_message_unchanged_for_inside_value(tmp_path, monkeypatch):
    """R8: an inside file with file_okay=False keeps the 'is a file' message."""
    base = _make_base(tmp_path)
    (base / "f.txt").write_text("x")
    monkeypatch.chdir(tmp_path)
    t = click.Path(within=str(base), file_okay=False)
    with pytest.raises(click.BadParameter) as exc_info:
        t.convert("f.txt", None, None)
    assert exc_info.value.message == "Directory 'f.txt' is a file."


def test_executable_checked_on_resolved_path(tmp_path, monkeypatch):
    """R8, R9: executable is checked on the resolved path inside within."""
    base = _make_base(tmp_path)
    tool = base / "tool.sh"
    tool.write_text("#!/bin/sh\n")
    tool.chmod(0o755)
    plain = base / "plain.txt"
    plain.write_text("x")
    plain.chmod(0o644)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    t = click.Path(within=str(base), exists=True, executable=True)
    assert t.convert("tool.sh", None, None) == os.path.join(_real(base), "tool.sh")
    with pytest.raises(click.BadParameter) as exc_info:
        t.convert("plain.txt", None, None)
    assert exc_info.value.message == "Path 'plain.txt' is not executable."


def test_missing_inside_value_accepted_when_exists_false(tmp_path):
    """R8, R9: a missing inside value is accepted when exists is false; other checks are skipped."""
    base = _make_base(tmp_path)
    t = click.Path(within=str(base), file_okay=False, executable=True)
    assert t.convert("new/report.txt", None, None) == os.path.join(
        _real(base), "new", "report.txt"
    )


# --- R9: return value ---------------------------------------------------------


def test_return_is_absolute_even_without_resolve_path(tmp_path):
    """R9: the resolved absolute path is returned regardless of resolve_path."""
    base = _make_base(tmp_path)
    for resolve_path in (False, True):
        t = click.Path(within=str(base), resolve_path=resolve_path)
        assert t.convert("a/./b", None, None) == os.path.join(_real(base), "a", "b")


def test_return_path_types(tmp_path):
    """R9: the resolved path is converted with path_type (str, bytes, pathlib.Path)."""
    base = _make_base(tmp_path)
    expected = os.path.join(_real(base), "f.txt")

    rv = click.Path(within=str(base), path_type=str).convert("f.txt", None, None)
    assert rv == expected and isinstance(rv, str)

    rv = click.Path(within=str(base), path_type=bytes).convert("f.txt", None, None)
    assert rv == os.fsencode(expected) and isinstance(rv, bytes)

    rv = click.Path(within=str(base), path_type=pathlib.Path).convert(
        "f.txt", None, None
    )
    assert rv == pathlib.Path(expected) and isinstance(rv, pathlib.Path)


def test_example_returned_values():
    """R3, R4, R9, R10: example 2, resolved returns and the dash."""
    assert (
        click.Path(within="/srv/data").convert("reports/../out.csv", None, None)
        == "/srv/data/out.csv"
    )
    rv = click.Path(within="/srv/data", path_type=pathlib.Path).convert(
        "/srv/data", None, None
    )
    assert repr(rv) == "PosixPath('/srv/data')"
    assert click.Path(within="/srv/data", allow_dash=True).convert("-", None, None) == "-"


# --- R10: dash -------------------------------------------------------------------


def test_dash_not_checked_with_allow_dash(tmp_path):
    """R10: with allow_dash=True the dash is returned unchanged, converted with path_type."""
    base = _make_base(tmp_path)
    assert click.Path(within=str(base), allow_dash=True).convert("-", None, None) == "-"
    rv = click.Path(
        within=str(base), allow_dash=True, path_type=pathlib.Path
    ).convert("-", None, None)
    assert rv == pathlib.Path("-")
    rv = click.Path(
        within=str(base), allow_dash=True, exists=True, dir_okay=False
    ).convert("-", None, None)
    assert rv == "-"


def test_dash_is_ordinary_name_without_allow_dash(tmp_path):
    """R10: with allow_dash=False the dash is a relative file name inside within."""
    base = _make_base(tmp_path)
    t = click.Path(within=str(base), allow_dash=False)
    assert t.convert("-", None, None) == os.path.join(_real(base), "-")


# --- R11: to_info_dict --------------------------------------------------------


def test_info_dict_includes_within():
    """R11: to_info_dict includes within as a str when it is set."""
    info = click.Path(within="base").to_info_dict()
    assert info["within"] == "base"
    info = click.Path(within=pathlib.Path("a/b")).to_info_dict()
    assert info["within"] == os.fspath(pathlib.Path("a/b"))
    assert isinstance(info["within"], str)


def test_info_dict_other_keys_unchanged_with_within():
    """R11: apart from the within key, the info dict is the same as without within."""
    with_within = click.Path(within="/srv/data", exists=True).to_info_dict()
    without = click.Path(exists=True).to_info_dict()
    assert with_within.pop("within") == "/srv/data"
    assert with_within == without


def test_example_info_dict():
    """R1, R11: example 4."""
    assert click.Path(within="base").to_info_dict()["within"] == "base"
    assert ("within" in click.Path(within=None).to_info_dict()) is False


# --- Clarified points (repair round 1) -----------------------------------------


def test_shell_complete_unchanged_when_within_set(tmp_path, monkeypatch):
    """R1: shell completion with within set is exactly as without within (not relative, not filtered)."""
    base = _make_base(tmp_path)
    monkeypatch.chdir(tmp_path)
    for kwargs in ({}, {"dir_okay": False}, {"file_okay": False}):
        for within in (str(base), "base", "/srv/data"):
            new = click.Path(within=within, **kwargs)
            old = click.Path(**kwargs)
            for incomplete in ("", "ab", "../x", "/etc/pa", str(base) + "/f"):
                got = new.shell_complete(None, None, incomplete)
                want = old.shell_complete(None, None, incomplete)
                assert [(c.value, c.type) for c in got] == [
                    (c.value, c.type) for c in want
                ]


def test_within_not_validated_at_construction():
    """R1: within is only stored at construction, not validated."""
    t = click.Path(within="/definitely/missing/base/dir")
    assert t.within == "/definitely/missing/base/dir"
    marker = object()
    t = click.Path(within=marker)
    assert t.within is marker


def test_empty_within_is_set_and_means_cwd(tmp_path, monkeypatch):
    """R2, R3, R5, R6, R9: within="" is set; its base is the working directory at conversion time."""
    one = tmp_path / "one"
    two = tmp_path / "two"
    one.mkdir()
    two.mkdir()
    t = click.Path(within="")
    monkeypatch.chdir(one)
    assert t.convert("a.txt", None, None) == os.path.join(_real(one), "a.txt")
    assert t.convert("", None, None) == _real(one)
    with pytest.raises(click.BadParameter) as exc_info:
        t.convert("../two/x", None, None)
    assert exc_info.value.message == (
        "Path '../two/x' is outside the allowed directory ''."
    )
    monkeypatch.chdir(two)
    assert t.convert("a.txt", None, None) == os.path.join(_real(two), "a.txt")
    with pytest.raises(click.BadParameter):
        t.convert(str(one / "a.txt"), None, None)


def test_empty_within_in_info_dict():
    """R2, R11: within="" is set, so to_info_dict includes it as ''."""
    info = click.Path(within="").to_info_dict()
    assert info["within"] == ""


def test_message_name_path_when_files_and_dirs_both_disallowed():
    """R5: with file_okay and dir_okay both false the name is 'Path', as today."""
    t = click.Path(within="/base", file_okay=False, dir_okay=False)
    with pytest.raises(click.BadParameter) as exc_info:
        t.convert("../x", None, None)
    assert exc_info.value.message == (
        "Path '../x' is outside the allowed directory '/base'."
    )


def test_bytes_dash_returned_unchanged(tmp_path):
    """R9, R10: with allow_dash=True a bytes b'-' and path_type None is returned unchanged as b'-'."""
    base = _make_base(tmp_path)
    rv = click.Path(within=str(base), allow_dash=True).convert(b"-", None, None)
    assert rv == b"-"
    assert isinstance(rv, bytes)


def test_dangling_symlink_pointing_outside_rejected(tmp_path):
    """R3, R4, R5, R6: a dangling symlink inside the base whose target would be outside is rejected."""
    base = _make_base(tmp_path)
    (base / "ln").symlink_to(tmp_path / "missing_outside.txt")
    t = click.Path(within=str(base))
    with pytest.raises(click.BadParameter) as exc_info:
        t.convert("ln", None, None)
    assert exc_info.value.message == (
        f"Path 'ln' is outside the allowed directory '{base}'."
    )


def test_dangling_symlink_pointing_inside_passes_within_check(tmp_path):
    """R4, R8, R9: a dangling symlink pointing inside passes; R8 checks apply to the missing target."""
    base = _make_base(tmp_path)
    (base / "ln").symlink_to(base / "missing_inside.txt")
    t = click.Path(within=str(base))
    assert t.convert("ln", None, None) == os.path.join(_real(base), "missing_inside.txt")
    t = click.Path(within=str(base), exists=True)
    with pytest.raises(click.BadParameter) as exc_info:
        t.convert("ln", None, None)
    assert exc_info.value.message == "Path 'ln' does not exist."
