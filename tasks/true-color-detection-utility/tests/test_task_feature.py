import pytest
import os


def test_r1_r2_no_color_set():
    """R1, R2: NO_COLOR non-empty (after stripping whitespace) returns False regardless of other vars."""
    from click import true_color_supported
    assert true_color_supported(env={'NO_COLOR': '1', 'COLORTERM': 'truecolor'}) is False
    assert true_color_supported(env={'NO_COLOR': 'yes', 'TERM': 'xterm-direct'}) is False
    # R2: non-empty after stripping whitespace
    assert true_color_supported(env={'NO_COLOR': ' '}) is False  # whitespace only -> empty after strip -> not non-empty -> should not trigger NO_COLOR
    assert true_color_supported(env={'NO_COLOR': '0'}) is False
    # Additional tests for R2 clarification: surrounding whitespace stripped, non-empty only if at least one non-whitespace character
    assert true_color_supported(env={'NO_COLOR': '  \t  '}) is False  # all whitespace -> empty after strip -> NO_COLOR not considered set
    assert true_color_supported(env={'NO_COLOR': '  a  '}) is False  # non-empty after strip -> NO_COLOR triggers
    assert true_color_supported(env={'NO_COLOR': '\t\n\r'}) is False  # all whitespace -> empty after strip


def test_r3_colorterm_truecolor():
    """R3: COLORTERM is 'truecolor' or '24bit' (case-insensitive, spaces stripped) returns True."""
    from click import true_color_supported
    assert true_color_supported(env={'COLORTERM': 'truecolor'}) is True
    assert true_color_supported(env={'COLORTERM': 'TrueColor'}) is True
    assert true_color_supported(env={'COLORTERM': 'TRUECOLOR'}) is True
    assert true_color_supported(env={'COLORTERM': '24bit'}) is True
    assert true_color_supported(env={'COLORTERM': '24Bit'}) is True
    assert true_color_supported(env={'COLORTERM': '  truecolor  '}) is True
    assert true_color_supported(env={'COLORTERM': '\t24bit\t'}) is True


def test_r4_term_contains_or_ends():
    """R4: TERM contains 'truecolor' or '24bit' (case-insensitive) or ends with '-direct' (case-insensitive) returns True."""
    from click import true_color_supported
    # Contains truecolor or 24bit (case-insensitive)
    assert true_color_supported(env={'TERM': 'xterm-truecolor'}) is True
    assert true_color_supported(env={'TERM': 'xterm-24bit'}) is True
    assert true_color_supported(env={'TERM': 'screen-24bit'}) is True
    assert true_color_supported(env={'TERM': 'TrueColor'}) is True
    assert true_color_supported(env={'TERM': '24BIT'}) is True
    # Ends with -direct (case-insensitive)
    assert true_color_supported(env={'TERM': 'xterm-direct'}) is True
    assert true_color_supported(env={'TERM': 'xterm-DIRECT'}) is True
    assert true_color_supported(env={'TERM': 'xterm-Direct'}) is True
    # Negative
    assert true_color_supported(env={'TERM': 'xterm-256color'}) is False
    # Additional tests for R4 clarifications: substring anywhere, not just at start
    assert true_color_supported(env={'TERM': 'mytruecolorterm'}) is True
    assert true_color_supported(env={'TERM': 'some-24bit-term'}) is True
    # -direct must be at the end
    assert true_color_supported(env={'TERM': 'xterm-direct-suffix'}) is False


def test_r5_other_cases_return_false():
    """R5: In every other case, including when none of these variables is set, returns False."""
    from click import true_color_supported
    assert true_color_supported(env={}) is False
    assert true_color_supported(env={'COLORTERM': 'yes', 'TERM': 'xterm-256color'}) is False
    assert true_color_supported(env={'TERM': 'xterm'}) is False
    assert true_color_supported(env={'COLORTERM': ''}) is False
    assert true_color_supported(env={'NO_COLOR': ''}) is False  # empty string -> not non-empty -> NO_COLOR not triggered
    assert true_color_supported(env={'COLORTERM': 'truecolor', 'NO_COLOR': ''}) is True  # NO_COLOR empty -> not triggered


def test_r6_no_side_effects():
    """R6: Does not look at whether the output is a terminal, does not change any environment variable or global state, and does not raise for any string values."""
    from click import true_color_supported
    # No raise for any string values
    true_color_supported(env={'COLORTERM': '\x00'})
    true_color_supported(env={'TERM': '\x00'})
    true_color_supported(env={'NO_COLOR': '\x00'})
    # Does not change os.environ
    old = os.environ.copy()
    true_color_supported(env={'COLORTERM': 'truecolor'})
    assert os.environ == old


def test_r1_empty_env_mapping_does_not_read_os_environ(monkeypatch):
    """R1: An empty env mapping is used as given; os.environ is not read."""
    from click import true_color_supported
    monkeypatch.delenv('NO_COLOR', raising=False)
    monkeypatch.setenv('COLORTERM', 'truecolor')
    monkeypatch.setenv('TERM', 'xterm-direct')
    assert true_color_supported(env={}) is False
    # And a given env with NO_COLOR is not overridden by os.environ either.
    monkeypatch.setenv('NO_COLOR', '1')
    assert true_color_supported(env={'COLORTERM': '24bit'}) is True


def test_r6_does_not_add_environment_variables(monkeypatch):
    """R6: Reading the environment does not add or change any variable, in os.environ or in env."""
    from click import true_color_supported
    for name in ('COLORTERM', 'TERM', 'NO_COLOR'):
        monkeypatch.delenv(name, raising=False)
    before = dict(os.environ)
    assert true_color_supported() is False
    assert 'COLORTERM' not in os.environ
    assert 'TERM' not in os.environ
    assert 'NO_COLOR' not in os.environ
    assert dict(os.environ) == before
    given = {}
    assert true_color_supported(env=given) is False
    assert given == {}
    given2 = {'TERM': 'xterm'}
    assert true_color_supported(env=given2) is False
    assert given2 == {'TERM': 'xterm'}


def test_r7_existing_behavior_unchanged():
    """R7: Existing behaviour of click is unchanged."""
    import click
    # Just ensure that the new function exists and can be called without breaking existing imports
    assert hasattr(click, 'true_color_supported')
    # Call with default env=None to ensure it reads os.environ
    try:
        click.true_color_supported()
    except Exception:
        pytest.fail("true_color_supported() raised an exception unexpectedly")


def test_example1():
    """Example 1: Decisions from a given environment."""
    from click import true_color_supported
    assert true_color_supported(env={'COLORTERM': 'TrueColor'}) is True
    assert true_color_supported(env={'TERM': 'xterm-24bit'}) is True
    assert true_color_supported(env={'TERM': 'xterm-direct'}) is True
    assert true_color_supported(env={'COLORTERM': 'truecolor', 'NO_COLOR': '1'}) is False
    assert true_color_supported(env={'COLORTERM': 'yes', 'TERM': 'xterm-256color'}) is False
    assert true_color_supported(env={}) is False


def test_example2(monkeypatch):
    """Example 2: Without env it reads os.environ."""
    from click import true_color_supported
    monkeypatch.delenv('NO_COLOR', raising=False)
    monkeypatch.setenv('COLORTERM', '24bit')
    assert true_color_supported() is True


def test_r2_spaces_only_no_color_is_ignored():
    """R2: a NO_COLOR value that is only whitespace counts as empty, so the other variables decide."""
    from click import true_color_supported
    assert true_color_supported(env={'NO_COLOR': '  ', 'COLORTERM': 'truecolor'}) is True
    assert true_color_supported(env={'NO_COLOR': '	', 'TERM': 'xterm-direct'}) is True
    assert true_color_supported(env={'NO_COLOR': ' 1 ', 'COLORTERM': 'truecolor'}) is False
