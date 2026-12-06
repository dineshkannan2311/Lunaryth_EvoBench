"""Shared test data: a tiny pretend project shaped like click."""

import textwrap

import pytest

from evobench.m1_reverse_engineering.scanner import scan


@pytest.fixture(autouse=True)
def _own_story(tmp_path, monkeypatch):
    """Tests tell their story into their own file, never into the real .cache/story.jsonl."""
    monkeypatch.setenv("EVOBENCH_STORY", str(tmp_path / "story.jsonl"))
    monkeypatch.setenv("EVOBENCH_WORDS", "exact")
    from evobench.m3_forward_engineering import clarify
    from evobench.shared import lookup

    monkeypatch.setattr(clarify, "ON", False)
    monkeypatch.setattr(lookup, "ROUNDS", 0)     # fake AIs give fixed answers; tests of the look-up loop turn it on


def _write(root, rel, text):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(textwrap.dedent(text).lstrip().encode("utf-8"))


@pytest.fixture
def fake(tmp_path):
    """A small package shaped like click: src/ layout, re-exports, private module, tests in subfolders."""
    _write(tmp_path, "src/demo/__init__.py", '''
        """Demo package."""
        from .core import Thing as Thing
        from .core import make as make
        from .types import NUMBER as NUMBER

        def __getattr__(name):
            if name == "OldThing":
                return Thing
            raise AttributeError(name)
        ''')
    _write(tmp_path, "src/demo/core.py", '''
        """Core objects."""
        import sys
        import typing as t
        from ._util import helper
        from . import types

        class Thing:
            """A thing."""

            def __init__(self, size: int = 1) -> None:
                """Make it."""
                self.size = size

            @property
            def big(self) -> bool:
                return self.size > 10

            @big.setter
            def big(self, value: bool) -> None:
                self.size = 11 if value else 1

            def _secret(self):
                return helper()

        @t.overload
        def make(x: int) -> Thing: ...
        @t.overload
        def make(x: str) -> Thing: ...
        def make(x):
            """Build a Thing."""
            return Thing(int(x))

        if sys.platform == "win32":
            def platform_name():
                return "windows"
        else:
            def platform_name():
                return "other"
        ''')
    _write(tmp_path, "src/demo/types.py", '''
        import typing as t

        class Number:
            def convert(self, value):
                return float(value)

        NUMBER: t.Final[Number] = Number()
        _hidden = 3

        if t.TYPE_CHECKING:
            from .core import Thing

        def lazy_helper():
            from ._util import helper
            return helper()
        ''')
    _write(tmp_path, "src/demo/_util.py", '''
        def helper():
            return 42
        ''')
    _write(tmp_path, "tests/test_core.py", '''
        import demo
        from demo.core import Thing

        def test_make():
            assert demo.make(3).size == 3

        def test_thing_big():
            t = Thing(20)
            assert t.big

        class TestGroup:
            @pytest.mark.parametrize("v", ["1", "2.5"])
            def test_number(self, v):
                assert demo.types.Number().convert(v) == float(v)

        def helper_not_a_test():
            pass
        ''')
    _write(tmp_path, "tests/sub/test_number.py", '''
        from demo import NUMBER

        def test_constant():
            assert NUMBER.convert("2") == 2.0
        ''')
    _write(tmp_path, "tests/typing/typing_example.py", "def test_ignored(): pass\n")
    return scan(tmp_path, project="demo", repository="me/demo", commit="0" * 40, package="demo")
