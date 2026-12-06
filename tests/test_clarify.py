"""Unclear points are settled before anyone builds."""

from evobench.m3_forward_engineering import clarify
from evobench.m3_forward_engineering.clarify import ClarifyAnswer, Point

TEXT = ("# T\n\nIntro.\n\n## What to build\n\n1. Returns the first item of a list that may be empty or not.\n"
        "2. Two stays.\n\n## Examples\n\n1. not a rule\n")


def _ask(n, text):
    return ClarifyAnswer(points=[Point(requirement=n, question="?", new_text=text)])


def test_only_the_named_requirement_changes():
    good = _ask(1, "Returns the first item of a list,\nor `None` when it is empty.")
    assert clarify.check(TEXT, good) == []
    new = clarify.apply(TEXT, good.points)
    assert "1. Returns the first item of a list, or `None` when it is empty.\n2. Two stays.\n" in new
    assert new.endswith("## Examples\n\n1. not a rule\n")


def test_bad_changes_are_refused():
    assert clarify.check(TEXT, ClarifyAnswer()) == []                        # clear already: nothing to do
    assert "does not exist" in clarify.check(TEXT, _ask(9, "x"))[0]
    assert "grew from" in " ".join(clarify.check(TEXT, _ask(2, "word " * 60)))
    assert "private names" in " ".join(clarify.check(TEXT, _ask(2, "Uses _helper.")))
