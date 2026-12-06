"""A PROGRAM with its code and tests at the top of the folder (the calculator) goes through M2, M3 and M4, while a
library with src/ (click) keeps its exact old texts."""

from evobench.m1_reverse_engineering import final_list
from evobench.m2_opportunity import opportunity as opp
from evobench.m2_opportunity import stakeholder as sh
from evobench.m3_forward_engineering import roles
from evobench.m4_verification import mutation
from evobench.shared.target import Target, code_dir
from evobench.shared.textio import write_text
from test_stakeholder import AREAS, _diff, _idea, _spec


def _target(**kw) -> Target:
    base = dict(name="calc", repository="local/calc", repository_url="", base_tag="unknown", base_commit="a" * 40,
                license="x", install="x", test_dir=".")
    return Target(**(base | kw))


def test_tests_beside_the_code_are_restored_without_undoing_the_answer_key():
    calc, click = _target(), _target(test_dir="tests")
    assert (calc.feature_path, calc.test_pathspec) == ("test_task_feature.py", "':(glob)**/test_*.py'")
    assert (click.feature_path, click.test_pathspec) == ("tests/test_task_feature.py", "tests")


def test_code_at_the_top(tmp_path):
    write_text(tmp_path / "calc.py", "def add(a, b):\n    return a + b\n")
    write_text(tmp_path / "test_calc.py", "def test_add():\n    pass\n")
    (tmp_path / ".hidden").mkdir()
    write_text(tmp_path / ".hidden" / "x.py", "x = 1\n")
    assert code_dir(tmp_path) == "" and mutation._source_paths(tmp_path) == ["calc.py"]
    patch = "diff --git a/{0} b/{0}\n--- a/{0}\n+++ b/{0}\n@@ -1 +1 @@\n-x\n+y\n"
    assert roles.check_patch(patch.format("calc.py"), tmp_path, _target()) == []
    assert "must not touch tests" in roles.check_patch(patch.format("test_calc.py"), tmp_path, _target())[0]
    assert "only source files under the project folder" in roles.check_patch(patch.format("README.md"), tmp_path,
                                                                              _target())[0]
    (tmp_path / "src").mkdir()
    assert code_dir(tmp_path) == "src"
    assert "under src/" in roles.check_patch(patch.format("calc.py"), tmp_path, _target())[0]


def test_project_kind_comes_from_the_final_list(tmp_path):
    target = _target()
    assert final_list.project_kind(target, tmp_path) == "library"          # no list (click): as before
    saved = {"answer": {"kind": "program", "summary": [], "items": []},
             "record": {"agent": "reader", "provider": "p", "model": "m"}}
    (tmp_path / "understand" / f"calc-{'a' * 12}").mkdir(parents=True)
    write_text(tmp_path / "understand" / f"calc-{'a' * 12}" / "final-list.json", __import__("json").dumps(saved))
    assert final_list.project_kind(target, tmp_path) == "program"


def test_program_ideas_and_specs(fake):
    plain = sh.IdeasAnswer(ideas=[_idea(title=f"Typed idea {i}", new_names=[]) for i in range(4)])
    assert any("name the new public names" in p for p in sh.check_ideas(fake, _diff(), AREAS, plain))
    assert sh.check_ideas(fake, _diff(), AREAS, plain, project="program") == []   # only what the person sees
    typed = ["After the operation question, typing ^ raises the first number to the second.",
             "The result line is printed as \"Result: 8.0\" for 2, ^ and 3.",
             "A result above 1e100 prints \"Error: Result too large.\" instead.",
             "Every other operation works exactly as before."]
    power = sh.Example(description="Power", code="2\n^\n3", expected="Result: 8.0")
    spec = _spec(new_names=[], requirements=typed, examples=[power])
    assert "list the new public names" in sh.check_spec(fake, _diff(), _idea(), spec)
    assert sh.check_spec(fake, _diff(), _idea(), spec, "program") == []
    long = _spec(new_names=[], requirements=[f"Rule {i}: " + "old behaviour " * 30 for i in range(5)], examples=[power])
    assert any("the limit is 240" in p for p in sh.check_spec(fake, _diff(), _idea(), long, "program"))
    md = sh.render_instruction(spec, "program")
    assert "```text\n2\n^\n3\n```" in md and "New public names" not in md
    assert "```python" in sh.render_instruction(_spec())                            # a library: as before

    note = opp.grid_note(["main"], "program")
    assert "typed" not in note and "a new kind of input the program accepts" in note and "security feature" not in note
    assert "CliRunner" in opp.grid_note(["main"]) and "at least 1 security feature" in opp.grid_note(["main"])
    assert sh.persona_prompt("user", "C", "G", project="program").startswith("You are a person who uses this program")
    assert sh.persona_prompt("user", "C", "G").startswith("You are a developer who writes command-line tools")


def test_tester_hint_for_a_library_is_the_old_text_word_for_word(monkeypatch):
    monkeypatch.setattr(roles, "project_kind", lambda target: "library")
    text = roles.brief("tester", _target(name="click", test_dir="tests"), "1. R one.", "")
    assert "- Probes may use `click.testing.CliRunner` and return `(result.exit_code, result.output)`." in text
    monkeypatch.setattr(roles, "project_kind", lambda target: "program")
    text = roles.brief("tester", _target(package="calc"), "1. R one.", "")
    assert "calc is a PROGRAM" in text and "CliRunner" not in text


def test_both_keys_failing_the_same_way_gives_the_repairer_the_evidence():
    from types import SimpleNamespace

    from evobench.m4_verification import evaluate

    text = ("    def test_x():\n>       assert out == 'First number: Result: 7.0'\n"
            "E       AssertionError: assert 'Result: 7.0' == 'First number: Result: 7.0'\n"
            "E         - First number: Result: 7.0\nE         + Result: 7.0\n\ntest_task_feature.py:9: AssertionError")
    core = evaluate.failure_core(text)
    assert core.splitlines() == ["AssertionError: assert 'Result: 7.0' == 'First number: Result: 7.0'",
                                 "- First number: Result: 7.0", "+ Result: 7.0"]
    same = {k: SimpleNamespace(fail_reasons={"t": text}) for k in ("developer", "alt_developer")}
    said = evaluate._shared_code_error(same, "t")
    assert "fail it in exactly the same way" in said and "- First number: Result: 7.0" in said
    other = dict(same, alt_developer=SimpleNamespace(fail_reasons={"t": "E   assert 1 == 2"}))
    assert evaluate._shared_code_error(other, "t") == ""          # different failures: nothing is shown
    crash = {k: SimpleNamespace(fail_reasons={"t": "E   NameError: name 'x' is not defined"}) for k in same}
    said = evaluate._shared_code_error(crash, "t")
    assert said == ". The test's own code fails with: NameError: name 'x' is not defined"
