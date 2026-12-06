import io
import sys
import time
import threading

import pytest

import click

CR = chr(13)
NL = chr(10)
BS = chr(92)


class TTY(io.StringIO):
    def isatty(self):
        return True


class Rec(io.StringIO):
    """Stream that remembers the text that had been written when flush() ran."""

    def __init__(self, tty):
        super().__init__()
        self.tty = tty
        self.flushed = ''

    def flush(self):
        self.flushed = self.getvalue()
        super().flush()

    def isatty(self):
        return self.tty


def test_default_frames_and_target_object():
    """R1, R5: default frames are | / - backslash and wrap; target has tick and label."""
    f = TTY()
    with click.spinner('L', file=f, auto=False) as s:
        assert s.label == 'L'
        assert callable(s.tick)
        for _ in range(5):
            s.tick()
    expected = (
        CR + '| L' + CR + '/ L' + CR + '- L' + CR + BS + ' L' + CR + '| L'
        + CR + ' ' * 3 + CR
    )
    assert f.getvalue() == expected


def test_default_label_is_empty_string():
    """R1: label defaults to '' and is readable and assignable."""
    f = io.StringIO()
    with click.spinner(file=f, auto=False) as s:
        assert s.label == ''
        s.label = 'abc'
        assert s.label == 'abc'


def test_empty_frames_raises_value_error():
    """R2: empty frames raise ValueError with the exact message at call time."""
    with pytest.raises(ValueError) as e:
        click.spinner(frames='')
    assert str(e.value) == 'frames must not be empty'


def test_empty_frames_raises_before_block_entered():
    """R2: the error is raised by the call itself, with no output written."""
    f = TTY()
    with pytest.raises(ValueError, match='frames must not be empty'):
        click.spinner('x', file=f, frames='', auto=False)
    assert f.getvalue() == ''


def test_empty_frames_raises_regardless_of_other_arguments():
    """R2, R8: empty frames raise ValueError whatever hidden, auto, file or label are."""
    for hidden in (True, False):
        for auto in (True, False):
            for make in (TTY, io.StringIO):
                f = make()
                with pytest.raises(ValueError) as e:
                    click.spinner('lbl', file=f, hidden=hidden, frames='', auto=auto)
                assert str(e.value) == 'frames must not be empty'
                assert f.getvalue() == ''
    with pytest.raises(ValueError) as e:
        click.spinner(hidden=True, frames='')
    assert str(e.value) == 'frames must not be empty'
    with pytest.raises(ValueError) as e:
        click.spinner('', file=None, hidden=True, frames='', auto=False)
    assert str(e.value) == 'frames must not be empty'


def test_output_to_stdout_captured_by_runner():
    """R3, R7: without file the output goes to stdout; CliRunner stdout is not a tty."""
    from click.testing import CliRunner

    @click.command()
    def cli():
        with click.spinner('Wait', auto=False) as s:
            s.tick()

    result = CliRunner().invoke(cli, [])
    assert result.exit_code == 0
    assert result.output == 'Wait' + NL


def test_stdout_resolved_when_block_entered(monkeypatch):
    """R3, R4, R5, R6: stdout is looked up at block entry and its isatty is used."""
    sp = click.spinner('L', auto=False)
    tty = TTY()
    monkeypatch.setattr(sys, 'stdout', tty)
    with sp as s:
        s.tick()
    assert tty.getvalue() == CR + '| L' + CR + ' ' * 3 + CR


def test_flush_after_writes_terminal():
    """R3: all text written on a terminal is flushed after each operation and after exit."""
    f = Rec(True)
    with click.spinner('L', file=f, auto=False) as s:
        s.tick()
        assert f.getvalue() == CR + '| L'
        assert f.flushed == f.getvalue()
        s.tick()
        assert f.getvalue() == CR + '| L' + CR + '/ L'
        assert f.flushed == f.getvalue()
    assert f.getvalue() == CR + '| L' + CR + '/ L' + CR + ' ' * 3 + CR
    assert f.flushed == f.getvalue()


def test_flush_cleanup_without_tick():
    """R3, R6: the exit cleanup is flushed even if no line was written."""
    f = Rec(True)
    with click.spinner('L', file=f, auto=False):
        pass
    assert f.getvalue() == CR + CR
    assert f.flushed == CR + CR


def test_flush_after_writes_non_terminal():
    """R3, R7: the label written on entry is flushed."""
    f = Rec(False)
    with click.spinner('L', file=f, auto=False) as s:
        assert f.getvalue() == 'L' + NL
        assert f.flushed == 'L' + NL
        s.tick()
    assert f.getvalue() == 'L' + NL
    assert f.flushed == 'L' + NL


def test_isatty_true_on_first_check_only():
    """R4: isatty is checked once when the block is entered."""
    class Once(io.StringIO):
        calls = 0

        def isatty(self):
            self.calls += 1
            return self.calls == 1

    f = Once()
    with click.spinner('L', file=f, auto=False) as s:
        s.tick()
        s.tick()
    assert f.getvalue() == CR + '| L' + CR + '/ L' + CR + ' ' * 3 + CR


def test_isatty_false_on_first_check_only():
    """R4, R7: a stream that is not a tty at entry stays non-terminal."""
    class Once(io.StringIO):
        calls = 0

        def isatty(self):
            self.calls += 1
            return self.calls > 1

    f = Once()
    with click.spinner('L', file=f, auto=False) as s:
        s.tick()
        s.tick()
    assert f.getvalue() == 'L' + NL


def test_terminal_enter_writes_nothing():
    """R5: entering the block on a terminal writes nothing."""
    f = TTY()
    with click.spinner('L', file=f, auto=False):
        assert f.getvalue() == ''


def test_example_manual_ticks_label_change():
    """R5, R6, R11: example with label change and cleanup."""
    f = TTY()
    with click.spinner('Working', file=f, auto=False) as s:
        s.tick()
        s.tick()
        s.label = 'Done'
        s.tick()
    assert f.getvalue() == CR + '| Working' + CR + '/ Working' + CR + '- Done' + CR + ' ' * 6 + CR


def test_example_custom_frames_wrap():
    """R1, R5, R6: custom frames wrap around."""
    f = TTY()
    with click.spinner('Hi', file=f, frames='ab', auto=False) as s:
        s.tick()
        s.tick()
        s.tick()
    assert f.getvalue() == CR + 'a Hi' + CR + 'b Hi' + CR + 'a Hi' + CR + ' ' * 4 + CR


def test_exit_without_tick_writes_zero_spaces():
    """R6: N is 0 if no line was written."""
    f = TTY()
    with click.spinner('Long label', file=f, auto=False):
        pass
    assert f.getvalue() == CR + CR


def test_exit_cleanup_uses_last_written_line_length():
    """R6, R11: label change without a tick does not alter N."""
    f = TTY()
    with click.spinner('abc', file=f, auto=False) as s:
        s.tick()
        s.label = 'x'
        assert f.getvalue() == CR + '| abc'
    assert f.getvalue() == CR + '| abc' + CR + ' ' * 5 + CR


def test_exit_cleanup_counts_code_points():
    """R6: N is len() of the last line in code points, with no display-width handling."""
    combining = 'e' + chr(0x301)  # 2 code points, 1 column
    wide = chr(0x65e5) + chr(0x672c)  # 2 code points, 4 columns
    for label in (combining, wide):
        assert len(label) == 2
        f = TTY()
        with click.spinner(label, file=f, auto=False) as s:
            s.tick()
        assert f.getvalue() == CR + '| ' + label + CR + ' ' * 4 + CR


def test_exit_cleanup_counts_code_points_multichar_frame():
    """R6: N counts every code point of the frame, the space and the label."""
    f = TTY()
    label = chr(0x65e5) + 'e' + chr(0x301)
    with click.spinner(label, file=f, frames='ab', auto=False) as s:
        s.tick()
    assert f.getvalue() == CR + 'a ' + label + CR + ' ' * (2 + len(label)) + CR


def test_exit_cleanup_on_exception_propagates_unchanged():
    """R6: cleanup is written on exception and the exception propagates unchanged."""
    f = TTY()
    err = RuntimeError('boom')
    with pytest.raises(RuntimeError) as e:
        with click.spinner('ab', file=f, auto=False) as s:
            s.tick()
            raise err
    assert e.value is err
    assert f.getvalue() == CR + '| ab' + CR + ' ' * 4 + CR


def test_example_non_terminal_label_only():
    """R7: non-terminal writes only the label and a newline."""
    f = io.StringIO()
    with click.spinner('Loading', file=f, auto=False) as s:
        assert f.getvalue() == 'Loading' + NL
        s.tick()
    assert f.getvalue() == 'Loading' + NL


def test_non_terminal_empty_label():
    """R7: an empty label gives just a newline."""
    f = io.StringIO()
    with click.spinner(file=f, auto=False) as s:
        s.tick()
    assert f.getvalue() == NL


def test_non_terminal_nothing_on_exception_exit_or_label_change():
    """R7, R11: nothing else is written on a non-terminal, even on exceptions."""
    f = io.StringIO()
    with pytest.raises(KeyError):
        with click.spinner('A', file=f, auto=False) as s:
            s.label = 'B'
            s.tick()
            raise KeyError('k')
    assert f.getvalue() == 'A' + NL


def test_example_hidden_terminal():
    """R8: hidden writes nothing on a terminal."""
    f = TTY()
    with click.spinner('x', file=f, hidden=True, auto=False) as s:
        s.tick()
    assert f.getvalue() == ''


def test_hidden_non_terminal():
    """R8: hidden writes nothing on a non-terminal, even the label."""
    f = io.StringIO()
    with click.spinner('x', file=f, hidden=True, auto=False) as s:
        s.tick()
        s.label = 'y'
        s.tick()
    assert f.getvalue() == ''


def test_hidden_with_exception():
    """R8, R6: hidden writes nothing on exit by exception."""
    f = TTY()
    with pytest.raises(ValueError):
        with click.spinner('x', file=f, hidden=True, auto=False) as s:
            s.tick()
            raise ValueError('v')
    assert f.getvalue() == ''


def test_auto_false_only_ticks_advance():
    """R9: with auto=False nothing happens without tick() calls and no thread starts."""
    f = TTY()
    before = threading.active_count()
    with click.spinner('L', file=f, auto=False) as s:
        assert threading.active_count() == before
        time.sleep(0.25)
        assert f.getvalue() == ''
        s.tick()
    assert f.getvalue() == CR + '| L' + CR + ' ' * 3 + CR


def test_auto_short_block_no_automatic_tick():
    """R10: a block shorter than 0.1 seconds gets no automatic tick."""
    f = TTY()
    with click.spinner('L', file=f, auto=True):
        assert f.getvalue() == ''
    assert f.getvalue() == CR + CR


def test_auto_ticks_in_background_and_stop_at_exit():
    """R10, R6: background ticks follow the frame sequence from frames[0]; nothing is written after exit."""
    f = TTY()
    frames = '|/-' + BS
    with click.spinner('L', file=f, auto=True):
        time.sleep(0.45)
    value = f.getvalue()
    parts = value.split(CR)
    assert parts[0] == ''
    assert parts[-1] == ''
    lines = parts[1:-2]
    assert len(lines) >= 1
    for i, line in enumerate(lines):
        assert line == frames[i % 4] + ' L'
    assert parts[-2] == ' ' * 3
    time.sleep(0.25)
    assert f.getvalue() == value


def test_auto_manual_ticks_advance_frames():
    """R10: with auto=True manual ticks still advance the frame in the same way."""
    f = TTY()
    with click.spinner('L', file=f, auto=True) as s:
        s.tick()
        s.tick()
    assert f.getvalue() == CR + '| L' + CR + '/ L' + CR + ' ' * 3 + CR


def test_auto_manual_tick_after_exit_writes_nothing():
    """R10, R12: after exit with auto=True a tick writes nothing."""
    f = TTY()
    with click.spinner('L', file=f, auto=True) as s:
        s.tick()
    value = f.getvalue()
    s.tick()
    assert f.getvalue() == value


def test_label_assignment_writes_nothing_and_affects_next_tick():
    """R11: reassigning label writes nothing itself; later ticks use it."""
    f = TTY()
    with click.spinner('a', file=f, auto=False) as s:
        s.tick()
        before = f.getvalue()
        s.label = 'bb'
        assert s.label == 'bb'
        assert f.getvalue() == before
        s.tick()
        assert f.getvalue() == before + CR + '/ bb'


def test_tick_after_exit_terminal():
    """R12: tick after exit writes nothing on a terminal."""
    f = TTY()
    with click.spinner('L', file=f, auto=False) as s:
        s.tick()
    value = f.getvalue()
    s.tick()
    assert f.getvalue() == value


def test_tick_after_exit_non_terminal():
    """R12: tick after exit writes nothing on a non-terminal."""
    f = io.StringIO()
    with click.spinner('L', file=f, auto=False) as s:
        pass
    value = f.getvalue()
    s.tick()
    assert f.getvalue() == value == 'L' + NL
