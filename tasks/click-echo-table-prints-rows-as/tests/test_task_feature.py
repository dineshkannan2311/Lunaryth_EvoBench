"""Hidden tests for the task: click.echo_table prints rows as an aligned plain-text table."""

import io

import pytest

import click
from click.testing import CliRunner


def _run(func, **invoke_kwargs):
    """Run ``func`` inside a click command with CliRunner and return the result."""

    @click.command()
    def cli():
        func()

    return CliRunner().invoke(cli, catch_exceptions=False, **invoke_kwargs)


def _table(*args, **kwargs):
    """Call click.echo_table into a StringIO and return what was written."""
    from click import echo_table

    buf = io.StringIO()
    rv = echo_table(*args, file=buf, **kwargs)
    assert rv is None
    return buf.getvalue()


# --- Examples from the task text -------------------------------------------------


def test_example_headers_default_left_alignment():
    """R1, R2, R3, R4, R5: example 1, table with headers and default left alignment."""

    def body():
        click.echo_table(
            [("web", "running", 3), ("database", "stopped", 12)],
            headers=("NAME", "STATUS", "PORT"),
        )

    result = _run(body)
    assert result.exit_code == 0
    assert result.output == (
        "NAME      STATUS   PORT\n"
        "--------  -------  ----\n"
        "web       running  3\n"
        "database  stopped  12\n"
    )


def test_example_right_aligned_custom_sep():
    """R3, R5, R6: example 2, right-aligned second column, custom sep, no headers."""

    def body():
        click.echo_table([("a", 1.5), ("bbb", 10)], align=("left", "right"), sep=" | ")

    result = _run(body)
    assert result.exit_code == 0
    assert result.output == "a   | 1.5\nbbb |  10\n"


def test_example_styled_cells_stripped():
    """R2, R4: example 3, styled cells measured by visible width; styles stripped for CliRunner."""

    def body():
        click.echo_table([(click.style("ok", fg="green"), "x"), ("failed", "y")])

    result = _run(body)
    assert result.exit_code == 0
    assert result.output == "ok      x\nfailed  y\n"


def test_example_errors():
    """R6, R8: example 4, bad alignment value and a row with the wrong number of cells."""
    with pytest.raises(ValueError) as exc:
        click.echo_table([("a", "b")], align=("left", "center"))
    assert str(exc.value) == "align must be 'left' or 'right', got 'center'."

    with pytest.raises(ValueError) as exc:
        click.echo_table([("a", "b"), ("c", "d"), ("e", "f", "g")])
    assert str(exc.value) == "Row 2 has 3 cells, expected 2."


# --- R1: signature, return value, input types, str() conversion -----------------


def test_returns_none_and_is_public():
    """R1: click.echo_table is a public function that returns None."""
    assert callable(click.echo_table)
    buf = io.StringIO()
    assert click.echo_table([("a", "b")], file=buf) is None
    assert buf.getvalue() == "a  b\n"


def test_cells_converted_with_str():
    """R1, R2: cells such as None, ints, floats and bools are converted with str()."""
    out = _table([(None, 3), (True, "ab"), (1.5, 0)])
    assert out == "None  3\nTrue  ab\n1.5   0\n"


def test_headers_converted_with_str():
    """R1, R5: header cells are converted with str() as well."""
    out = _table([("x", "y")], headers=(1, None))
    assert out == "1  None\n-  ----\nx  y\n"


def test_rows_as_generator_and_lists():
    """R1: rows may be a generator, and each row may be a list."""
    rows = (r for r in [["aa", "b"], ["c", "dd"]])
    assert _table(rows) == "aa  b\nc   dd\n"
    assert _table(tuple([["aa", "b"], ["c", "dd"]])) == "aa  b\nc   dd\n"


def test_generator_rows_with_headers():
    """R1, R5: a generator of rows works together with headers."""
    rows = ((name, n) for name, n in [("alpha", 1), ("b", 22)])
    out = _table(rows, headers=["K", "VAL"])
    assert out == "K      VAL\n-----  ---\nalpha  1\nb      22\n"


def test_default_sep_is_two_spaces():
    """R1, R3: the default separator is two spaces."""
    assert _table([("a", "b", "c")]) == "a  b  c\n"


# --- R2: column count and widths -------------------------------------------------


def test_width_is_largest_cell_or_header():
    """R2, R3, R5: each column is as wide as its widest cell or header."""
    out = _table([("a", "bb"), ("ccc", "d")], headers=("H", "HEADER"))
    assert out == "H    HEADER\n---  ------\na    bb\nccc  d\n"


def test_styled_header_measured_by_visible_width():
    """R2, R5: escape codes in a styled header do not count toward the width."""
    out = _table(
        [("abcdef", "x")],
        headers=(click.style("ID", bold=True), "V"),
    )
    assert out == "ID      V\n------  -\nabcdef  x\n"


def test_styled_cells_kept_with_color_stay_aligned():
    """R2, R4: when colour is kept, padding is based on visible width, codes are passed on."""
    styled = click.style("ok", fg="green")

    def body():
        click.echo_table([(styled, "x"), ("failed", "y")])

    result = _run(body, color=True)
    assert result.exit_code == 0
    assert result.output == styled + "      x\nfailed  y\n"


def test_styled_right_aligned_cell_with_color():
    """R2, R4, R6: a right-aligned styled cell gets padding before it, by visible width."""
    styled = click.style("7", fg="red")

    def body():
        click.echo_table([("n", styled), ("m", "1234")], align=("left", "right"))

    result = _run(body, color=True)
    assert result.output == "n     " + styled + "\nm  1234\n"


def test_width_ignores_every_sequence_click_echo_strips():
    """R2: sequences that click.echo strips do not count, also when they are not colours."""
    for code in ("\x1b[2K", "\x1b[?25l", "\x1b[1;38;5;10m"):
        out = _table([(code + "ab", "x"), ("cdef", "y")])
        assert out == "ab    x\ncdef  y\n"


def test_wide_and_combining_characters_count_as_one():
    """R2, R5: wide East Asian and combining characters each count as one character."""
    out = _table([("\u65e5\u672c", "x"), ("e\u0301", "y"), ("abc", "z")])
    assert out == "\u65e5\u672c   x\ne\u0301   y\nabc  z\n"

    out = _table([("a", "b")], headers=("\u65e5\u672c\u8a9e", "e\u0301"))
    assert out == "\u65e5\u672c\u8a9e  e\u0301\n---  --\na    b\n"


# --- R3: padding, joining and trailing spaces ------------------------------------


def test_trailing_spaces_removed():
    """R3: trailing space characters are removed from the end of each line."""
    out = _table([("a", "b"), ("long", "")])
    assert out == "a     b\nlong\n"


def test_trailing_spaces_inside_cell_removed_at_line_end():
    """R3: spaces at the end of the last cell are also removed."""
    out = _table([("x  ",), ("yy",)])
    assert out == "x\nyy\n"


def test_only_space_characters_are_trimmed():
    """R3: only " " characters are removed at line end, a tab separator is kept."""
    out = _table([("a", ""), ("b", "c")], sep="\t")
    assert out == "a\t\nb\tc\n"


def test_trailing_part_of_custom_sep_removed():
    """R3: trailing spaces coming from sep are removed when the last cell is empty."""
    out = _table([("a", ""), ("b", "c")], sep=" | ")
    assert out == "a |\nb | c\n"


def test_empty_sep():
    """R3: an empty separator joins padded cells directly."""
    out = _table([("ab", "c"), ("d", "ef")], sep="")
    assert out == "abc\nd ef\n"


# --- R4: output through click.echo -----------------------------------------------


def test_err_true_writes_to_stderr():
    """R4: err=True writes the table to stderr, not stdout."""

    def body():
        click.echo_table([("a", "bb"), ("ccc", "d")], err=True)

    result = _run(body)
    assert result.stdout == ""
    assert result.stderr == "a    bb\nccc  d\n"


def test_default_writes_to_stdout():
    """R4: by default (err=False) the table goes to stdout."""

    def body():
        click.echo_table([("a", "bb")], err=False)

    result = _run(body)
    assert result.stdout == "a  bb\n"
    assert result.stderr == ""


def test_file_argument_receives_table():
    """R4: the file argument receives every line, each followed by a newline."""
    buf = io.StringIO()
    click.echo_table([("one", 1), ("two", 2)], headers=("W", "N"), file=buf)
    assert buf.getvalue() == "W    N\n---  -\none  1\ntwo  2\n"


def test_file_stream_styles_like_click_echo():
    """R2, R4: styles are stripped or kept for the stream exactly as click.echo does."""
    styled = click.style("ok", fg="green")
    probe = io.StringIO()
    click.echo(styled, file=probe)
    shown = probe.getvalue()[:-1]

    buf = io.StringIO()
    click.echo_table([(styled, "x"), ("failed", "y")], file=buf)
    assert buf.getvalue() == shown + "      x\nfailed  y\n"


def test_omitted_err_writes_styled_table_to_stdout():
    """R1, R4: without an err argument everything goes to stdout and nothing to stderr."""

    def body():
        click.echo_table(
            [(click.style("a", underline=True), "b")],
            headers=(click.style("LONG", fg="red"), "C"),
        )

    result = _run(body)
    assert result.stdout == "LONG  C\n----  -\na     b\n"
    assert result.stderr == ""

    styled = click.style("z", fg="yellow")
    result = _run(lambda: click.echo_table([("a", styled), ("b", "wide")]), color=True)
    assert result.stdout == "a  " + styled + "\nb  wide\n"
    assert result.stderr == ""


def test_no_color_parameter():
    """R1, R4: there is no color parameter."""
    echo_table = click.echo_table
    with pytest.raises(TypeError):
        echo_table([("a", "b")], color=True)


def test_context_color_decides_whether_styles_are_kept():
    """R2, R4: the normal click.echo default (the context's color) keeps or strips styles."""
    styled = click.style("ok", fg="green")

    for color, shown in ((True, styled), (False, "ok")):

        @click.command(context_settings={"color": color})
        def cli():
            click.echo_table([(styled, "x"), ("failed", "y")])

        result = CliRunner().invoke(cli, catch_exceptions=False, color=not color)
        assert result.output == shown + "      x\nfailed  y\n"


# --- R5: header and '-' line -----------------------------------------------------


def test_header_follows_column_alignment():
    """R5, R6: the header line uses the same alignment as the column."""
    out = _table([("a", 100)], headers=("NAME", "N"), align=["left", "right"])
    assert out == "NAME    N\n----  ---\na     100\n"


def test_dash_line_uses_custom_sep():
    """R5: the '-' line is joined with sep."""
    out = _table([("abc", "de")], headers=("A", "B"), sep=" | ")
    assert out == "A   | B\n--- | --\nabc | de\n"


def test_rows_keep_original_order():
    """R5: data rows follow the header lines in their original order."""
    out = _table([("z",), ("a",), ("m",)], headers=("L",))
    assert out == "L\n-\nz\na\nm\n"


# --- R6: align values -------------------------------------------------------------


def test_all_right_aligned():
    """R6: every column right-aligned puts padding before the text."""
    out = _table([("a", "bb"), ("ccc", "d")], align=("right", "right"))
    assert out == "  a  bb\nccc   d\n"


def test_invalid_align_value_message_uses_repr():
    """R6: an invalid entry is shown with repr() in the message."""
    with pytest.raises(ValueError) as exc:
        click.echo_table([("a", "b")], align=("middle", "left"))
    assert str(exc.value) == "align must be 'left' or 'right', got 'middle'."


def test_invalid_align_first_entry_reported():
    """R6: the first invalid entry is the one reported."""
    with pytest.raises(ValueError) as exc:
        click.echo_table([("a", "b", "c")], align=("left", "Right", "centre"))
    assert str(exc.value) == "align must be 'left' or 'right', got 'Right'."


def test_invalid_align_non_string_repr():
    """R6: a non-string entry is shown with repr()."""
    with pytest.raises(ValueError) as exc:
        click.echo_table([("a", "b")], align=("left", None))
    assert str(exc.value) == "align must be 'left' or 'right', got None."


# --- R7: align length --------------------------------------------------------------


def test_align_too_short():
    """R7: align with fewer entries than columns raises ValueError."""
    with pytest.raises(ValueError) as exc:
        click.echo_table([("a", "b")], align=("left",))
    assert str(exc.value) == "align has 1 values, expected 2."


def test_align_too_long_counts_header_columns():
    """R2, R7: the column count comes from headers when they are given."""
    with pytest.raises(ValueError) as exc:
        click.echo_table(
            [("a", "b")], headers=("A", "B"), align=("left", "right", "left")
        )
    assert str(exc.value) == "align has 3 values, expected 2."


def test_align_length_with_empty_rows_and_headers():
    """R7, R10: align length is checked against the header count even with no rows."""
    with pytest.raises(ValueError) as exc:
        click.echo_table([], headers=("A", "B", "C"), align=("left",))
    assert str(exc.value) == "align has 1 values, expected 3."


# --- R8: row lengths -------------------------------------------------------------


def test_first_mismatching_row_reported():
    """R8: the first mismatching row, 0-based, is reported."""
    with pytest.raises(ValueError) as exc:
        click.echo_table([("a", "b"), ("c",), ("d", "e", "f")])
    assert str(exc.value) == "Row 1 has 1 cells, expected 2."


def test_header_length_wins_over_first_row():
    """R8: with headers, a first row that disagrees is reported as Row 0."""
    with pytest.raises(ValueError) as exc:
        click.echo_table([("a", "b"), ("c", "d", "e")], headers=("A", "B", "C"))
    assert str(exc.value) == "Row 0 has 2 cells, expected 3."


def test_row_length_error_with_generator_rows():
    """R1, R8: row validation works for generator rows too."""
    rows = (r for r in [("a", "b"), ("c", "d"), ("e",)])
    with pytest.raises(ValueError) as exc:
        click.echo_table(rows)
    assert str(exc.value) == "Row 2 has 1 cells, expected 2."


# --- R9: validation order and no partial output ------------------------------------


def test_align_entries_checked_before_align_length():
    """R9: an invalid align entry is reported before a wrong align length."""
    with pytest.raises(ValueError) as exc:
        click.echo_table([("a", "b")], align=("left", "right", "center"))
    assert str(exc.value) == "align must be 'left' or 'right', got 'center'."

    with pytest.raises(ValueError) as exc:
        click.echo_table([("a", "b")], align=("middle",))
    assert str(exc.value) == "align must be 'left' or 'right', got 'middle'."


def test_align_length_checked_before_rows():
    """R9: a wrong align length is reported before a bad row."""
    with pytest.raises(ValueError) as exc:
        click.echo_table([("a", "b"), ("c",)], align=("left",))
    assert str(exc.value) == "align has 1 values, expected 2."


def test_align_entry_checked_before_rows():
    """R9: an invalid align entry is reported before a bad row."""
    with pytest.raises(ValueError) as exc:
        click.echo_table([("a", "b"), ("c",)], align=("left", "up"))
    assert str(exc.value) == "align must be 'left' or 'right', got 'up'."


def test_nothing_printed_on_row_error():
    """R8, R9: no header line and no partial table when a later row is bad."""
    buf = io.StringIO()
    with pytest.raises(ValueError):
        click.echo_table(
            [("a", "b"), ("c", "d"), ("e",)], headers=("A", "B"), file=buf
        )
    assert buf.getvalue() == ""


def test_nothing_printed_on_errors_in_command():
    """R4, R9: inside a command, a ValueError leaves stdout and stderr empty."""

    def body():
        for kwargs in (
            {"align": ("left", "center")},
            {"align": ("left",)},
            {},
        ):
            try:
                click.echo_table(
                    [("a", "b"), ("c", "d"), ("e", "f", "g")],
                    headers=("A", "B"),
                    **kwargs,
                )
            except ValueError:
                pass
        for err in (False, True):
            try:
                click.echo_table([("a", "b"), ("c",)], err=err)
            except ValueError:
                pass

    result = _run(body)
    assert result.exit_code == 0
    assert result.stdout == ""
    assert result.stderr == ""


# --- R10: empty rows ---------------------------------------------------------------


def test_empty_rows_without_headers_prints_nothing():
    """R10: empty rows and no headers print nothing and raise nothing."""
    assert _table([]) == ""
    assert _table(iter(())) == ""

    def body():
        click.echo_table([])
        click.echo_table((), err=True)

    result = _run(body)
    assert result.stdout == ""
    assert result.stderr == ""


def test_empty_rows_with_headers():
    """R5, R10: empty rows with headers print the header and '-' lines only."""
    assert _table([], headers=("ID", "NAME")) == "ID  NAME\n--  ----\n"


def test_empty_rows_with_headers_and_align():
    """R6, R10: header-only table honours alignment and sep."""
    out = _table([], headers=("A", "BB"), align=("right", "left"), sep=" ")
    assert out == "A BB\n- --\n"


# --- R11: existing behaviour unchanged ---------------------------------------------


def test_existing_helpers_unchanged_after_echo_table():
    """R11: echo, secho, style, wrap_text, HelpFormatter and help output are unchanged."""

    @click.command()
    @click.option("--name", help="The name.")
    def cli(name):
        """Say hello."""

    def snapshot():
        out = io.StringIO()
        click.echo("plain", file=out)
        click.secho("styled", fg="red", file=out, color=True)
        f = click.HelpFormatter(width=40)
        f.write_dl([("--a", "first"), ("--bbbb", "second")])
        help_out = CliRunner().invoke(cli, ["--help"]).output
        return (
            out.getvalue(),
            click.style("x", fg="green"),
            click.wrap_text("aaa bbb ccc", width=7),
            f.getvalue(),
            help_out,
        )

    before = snapshot()
    click.echo_table([("a", "b")], headers=("H", "I"), file=io.StringIO())
    after = snapshot()
    assert before == after
    assert after[0] == "plain\n\x1b[31mstyled\x1b[0m\n"
    assert after[1] == "\x1b[32mx\x1b[0m"
    assert "--name TEXT  The name." in after[4]


def test_echo_table_has_no_effect_until_called():
    """R11: echo after echo_table in the same command prints exactly as usual."""

    def body():
        click.echo_table([("k", "v")])
        click.echo("after")
        click.echo("x  ")

    result = _run(body)
    assert result.output == "k  v\nafter\nx  \n"


def test_help_layout_of_styled_text_unchanged():
    """R11: help columns are still laid out by the visible width of styled text."""
    assert _table([("a", "b")]) == "a  b\n"

    styled = click.style("--a", fg="green")
    formatter = click.HelpFormatter(width=60)
    formatter.write_dl([(styled, "first"), ("--bbbb", "second")])
    assert formatter.getvalue() == styled + "     first\n--bbbb  second\n"
