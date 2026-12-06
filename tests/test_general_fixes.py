"""General factory rules of 4 Dec: undo an invented rule, strengthening never discards, AI code away from the keys."""

from evobench.m4_verification import fairness
from evobench.m4_verification.evaluate import Finding
from evobench.m5_self_healing import repair, undo
from evobench.shared import sandbox
from evobench.shared.target import load_target

OLD_TEXT = "# T\n\n## What to build\n\n1. One.\n2. Two.\n   - more\n\n## Examples\n\n1. not a rule\n"
NEW_TEXT = (OLD_TEXT.replace("2. Two.\n   - more", "2. Two, with an invented attribute.")
            .replace("1. One.", "1. One, clear."))
OLD_TESTS = ('import pytest\n\n\ndef test_a():\n    """R1: a."""\n    assert 1\n\n\n'
             'def test_b():\n    """R2: b."""\n    assert 2\n')
NEW_TESTS = (OLD_TESTS.replace("assert 1", "assert 11").replace("assert 2", "assert 22")
             + '\n\n@pytest.mark.parametrize("x", [1])\ndef test_new(x):\n    """R2: n."""\n    assert x.invented\n')
COVERAGE = {"R1": ["test_a"], "R2": ["test_b", "test_new"]}


def test_undo_takes_back_only_the_invented_rule():
    finding = Finding(route="repair-tests", source="tests",
                      detail="tests/test_task_feature.py::test_new[a-b::c] fails with BOTH independent keys: x")
    failing = undo.failing_with_both([finding])
    assert failing == {"test_new"}
    tests, text, names, reqs = undo.take_back(failing, NEW_TESTS, OLD_TESTS, NEW_TEXT, OLD_TEXT, COVERAGE)
    assert names == {"test_b", "test_new"} and reqs == {2}
    assert "parametrize" not in tests and "assert 2\n" in tests and "assert 11" in tests      # R1's good change stays
    assert "2. Two.\n   - more\n\n## Examples" in text and "1. One, clear." in text and "invented" not in text


def test_undo_leaves_other_failures_to_the_normal_rules():
    assert undo.take_back({"test_old"}, NEW_TESTS, OLD_TESTS, NEW_TEXT, OLD_TEXT, COVERAGE) is None
    # a whole new requirement: everything of that round goes back
    added = OLD_TEXT.replace("   - more\n", "   - more\n3. Invented.\n")
    got = undo.take_back({"test_new"}, NEW_TESTS, OLD_TESTS, added, OLD_TEXT, {"R3": ["test_new"]})
    assert got[:2] == (OLD_TESTS, OLD_TEXT)


def test_only_mutation_gaps_count_as_strengthening():
    gap = Finding(route="add-test", source="mutation-requirement", detail="x")
    assert repair.only_strengthening([gap, Finding(route="note", source="p", detail="y")])
    assert not repair.only_strengthening([gap, Finding(route="repair-tests", source="tests", detail="z")])
    assert not repair.only_strengthening([])


def test_ai_code_never_gets_the_keys(monkeypatch):
    secrets = {"ANTHROPIC_API_KEY", "DEEPSEEK_ENDPOINT", "MY_SECRET", "GITHUB_TOKEN"}
    for name in secrets:
        monkeypatch.setenv(name, "x")
    monkeypatch.setenv("HARMLESS", "y")
    env = sandbox.clean_env()
    assert env["HARMLESS"] == "y" and not secrets & set(env)


def test_a_folder_of_another_computer_falls_back_to_github(tmp_path):
    f = tmp_path / "t.yaml"
    text = ("name: x\nrepository: a/x\nrepository_url: {url}\nbase_tag: '1'\nbase_commit: " + "a" * 40
            + "\nlicense: MIT\ninstall: 'true'\nlocal_path: 'GONE'\n")
    gone = (tmp_path / "not-here").as_posix()                         # an absolute folder that does not exist
    text = text.replace("GONE", gone)                                 # (absolute on Windows and Linux alike)
    f.write_text(text.format(url="https://github.com/a/x"), encoding="utf-8")
    assert load_target(f).local_path is None
    f.write_text(text.format(url="local"), encoding="utf-8")
    assert load_target(f).local_path == gone                           # nowhere else to get it from


def test_everyone_different_means_the_text_leaves_it_open():
    people = [fairness.Student(model=m, company=m, answered=True, reward=1.0) for m in "ab"]
    found = fairness.compare(people, {"p": "1"}, {"a": {"p": "2"}, "b": {"p": "3"}}, {"p": [1]})[2]
    assert [f["kind"] for f in found] == ["left-open"]
