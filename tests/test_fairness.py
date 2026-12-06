"""Fairness Check rules (no AI, no Docker)."""

from evobench.m4_verification import fairness as f


def _s(model, reward=1.0, failed=()):
    return f.Student(model=model, company="x", answered=True, reward=reward, failed_new=list(failed))


def test_official_grading_rule():
    out = {"a": "passed", "b": "failed", "old": "passed"}
    assert f.grade(["a", "b"], ["old"], out) == (0.5, ["b"], [])
    assert f.grade(["a"], ["old"], out)[0] == 1.0
    assert f.grade(["a"], ["old", "gone"], out) == (0.0, [], ["gone"])
    assert f.grade(["a"], ["old"], {})[0] == 0.0                        # the patch did not apply


def test_difficulty_and_stable_probes():
    assert [f.difficulty([_s("a", x), _s("b", y)]) for x, y in ((1, 1), (1, 0.5), (0, 0))] == ["easy", "medium", "hard"]
    assert f.stable([{"p": {"v": 1}, "q": {"v": 1}}, {"p": {"v": 1}, "q": {"v": 2}}]) == {"p": '{"v": 1}'}


def test_compare_routes_differences():
    people = [_s("a"), _s("b", 0.5, ["t1", "t2"])]
    key = {"p1": "1", "p2": "1", "p3": "1", "p0": "1"}
    tags = {"p1": [1], "p2": [2], "p3": [3], "p0": [0]}
    answers = {"a": {"p1": "9", "p2": "7", "p3": "1", "p0": "5"}, "b": {"p1": "9", "p2": "1", "p3": "8", "p0": "5"}}
    compared, score, findings = f.compare(people, key, answers, tags)
    # p1: both agree against us; p2: only the student that passes all tests differs; p3: a wrong answer the tests caught
    assert compared == 3 and score == 0.667
    assert [(x["kind"], x["probe"]) for x in findings] == [("unclear-text", "p1"), ("missing-test", "p2")]
    both = [_s("a", 0.5, ["t1"]), _s("b", 0.5, ["t1", "t2"])]
    assert [x["test"] for x in f.compare(both, {}, {"a": {}, "b": {}}, {})[2]] == ["t1"]
    assert f.compare([_s("a")], {"p1": "1"}, {"a": {"p1": "1"}}, tags)[1] is None       # one student proves nothing
