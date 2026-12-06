"""Stakeholder stage: idea and spec checks, scoring, selection over the grid, and the seal."""

import pytest

from evobench.m2_opportunity import opportunity as opp
from evobench.m2_opportunity import stakeholder as sh
from evobench.m6_package_and_judge import seal
from evobench.m2_opportunity.upstream import UpstreamDiff


def _diff():
    return UpstreamDiff(base_commit="0" * 40, upstream_ref="main", upstream_commit="1" * 40,
                        new_objects=["demo.core:Thing.spec"])


def _idea(**kw):
    base = dict(title="Secret options", problem="Users leak passwords in help and error output today.",
                behaviour="An option marked secret is shown as four stars in help, errors and repr output, "
                          "and its real value is still passed to the command.",
                kind="security", area="engine", modules=["demo.core"], new_names=["demo.Secret"], gap="")
    base.update(kw)
    return sh.Idea(**base)


AREAS = {"entry", "engine", "values"}


def test_check_ideas(fake):
    good = sh.IdeasAnswer(ideas=[_idea(title=f"Idea number {i}", new_names=[f"demo.New{i}"]) for i in range(4)])
    assert sh.check_ideas(fake, _diff(), AREAS, good) == []
    bad = sh.IdeasAnswer(ideas=[
        _idea(title="Same", area="nowhere", modules=["demo.ghost"], new_names=["Thing"]),
        _idea(title="Same", new_names=["demo.NUMBER"]),            # exists in the pinned version
        _idea(title="Spec again", new_names=["demo.Thing.spec"]),  # already added upstream
    ])
    text = "\n".join(sh.check_ideas(fake, _diff(), AREAS, bad))
    for expected in ["exactly 4 ideas", "same title", "area 'nowhere'", "module 'demo.ghost' does not exist",
                     "must be a dotted name starting with 'demo.'", "'demo.NUMBER' already exists",
                     "'demo.Thing.spec' was already added upstream"]:
        assert expected in text


def test_new_member_of_existing_class_is_allowed(fake):
    ok = sh.IdeasAnswer(ideas=[_idea(title=f"Member idea {i}", new_names=[f"demo.Thing.extra{i}"]) for i in range(4)])
    assert sh.check_ideas(fake, _diff(), AREAS, ok) == []
    clash = sh.IdeasAnswer(ideas=[_idea(title=f"Clash {i}", new_names=["demo.Thing.big"]) for i in range(4)])
    assert "already exists" in "\n".join(sh.check_ideas(fake, _diff(), AREAS, clash))


def _spec(**kw):
    base = dict(title="Secret options", summary="Mark an option as secret so its value never appears in output.",
                new_names=["demo.Secret"],
                requirements=["`demo.Secret` is a type whose repr is the text 'Secret()'.",
                              "A value converted by `demo.Secret` prints as '****' in help output.",
                              "Errors mention '****' instead of the value given on the command line.",
                              "The command still receives the real value unchanged."],
                examples=[sh.Example(description="Help hides the value", code="demo.Secret()", expected="****")])
    base.update(kw)
    return sh.SpecAnswer(**base)


def test_check_spec_accepts_a_clean_spec(fake):
    assert sh.check_spec(fake, _diff(), _idea(), _spec()) == []
    md = sh.render_instruction(_spec())
    assert md.startswith("# Secret options\n") and "\n1. `demo.Secret` is a type" in md and "\n4. " in md
    assert "New public names: `demo.Secret`." in md and "existing tests must keep passing" in md


def test_check_spec_catches_leaks_and_unknown_names(fake):
    leaky = _spec(requirements=["1. Use `demo._util.helper` like in core.py:12 to build `demo.Ghost`.",
                                "See tests/test_core.py::test_make for the expected behaviour here.",
                                "short"])
    text = "\n".join(sh.check_spec(fake, _diff(), _idea(), leaky))
    for expected in ["4 to 15 numbered requirements", "do not number it yourself", "private name '_util'",
                     "file with a line number", "test names or the tests folder",
                     "`demo.Ghost` does not exist", "requirement 3 must be one testable statement"]:
        assert expected in text


def _scored(sid, kind, area, score=0.0, **kw):
    s = opp.ScoredIdea(id=sid, persona=sid.split("-")[0], idea=_idea(kind=kind, area=area, title=sid), score=score)
    return s.model_copy(update=kw)


def test_select_spreads_over_grid_and_keeps_security():
    ideas = [
        _scored("user-1", "value-type", "values", 5),
        _scored("user-2", "value-type", "values", 4.5),          # same cell as user-1
        _scored("qa-1", "security", "engine", -1),               # low score but the only security idea
        _scored("analyst-1", "validation-rules", "engine", 4),
        _scored("analyst-2", "configuration", "entry", 3),
        _scored("architect-1", "interaction", "engine", 2, duplicate_of="analyst-1"),
        _scored("architect-2", "output-format", "entry", 1),
    ]
    choice = opp.select(ideas, n=4)
    assert choice.selected[0] == "qa-1"                          # security quota first
    assert "user-2" not in choice.selected and "architect-1" not in choice.selected + choice.spares
    assert len(set(choice.cells.values())) == len(choice.selected) == 4
    assert choice.spares[0] == "user-2"


def test_score_rewards_gaps_and_penalises_copies():
    s = _scored("user-1", "value-type", "values", gap_backed=True, difficulty="hard", competitor="another team")
    score, why = opp._score(s)
    assert score == 3 + 2 - 2 and any("another team" in w for w in why)              # bigger tasks: +2 (6 Dec)
    assert opp._score(_scored("e-1", "value-type", "values", difficulty="easy"))[0] == -1  # small ones: -1
    assert opp._score(_scored("x-1", "value-type", "values", duplicate_of="y-1"))[0] == -100


def test_seal_detects_any_change(tmp_path):
    task = tmp_path / "t1"
    (task / "tests").mkdir(parents=True)
    (task / "instruction.md").write_bytes(b"# Task\n")
    (task / "tests" / "test.sh").write_bytes(b"echo hi\n")
    first = seal.seal(task)
    assert seal.verify(task) == [] and seal.seal(task) == first      # same files, same fingerprint
    (task / "instruction.md").write_bytes(b"# Task edited by hand\n")
    (task / "extra.txt").write_bytes(b"x")
    (task / "tests" / "test.sh").unlink()
    problems = seal.verify(task)
    assert "t1: changed instruction.md" in problems and "t1: missing tests/test.sh" in problems
    assert "t1: not in the seal extra.txt" in problems
    other = tmp_path / "t2"
    other.mkdir()
    assert seal.verify(other) == ["t2: no MANIFEST.sha256 (not sealed)"]
    seal.seal(other)
    assert seal.combined([task, other]) == seal.combined([other, task])


@pytest.mark.parametrize("title,slug", [("Secret options!", "secret-options"), ("", "task"),
                                        ("A b c d e f g h", "a-b-c-d-e-f")])
def test_slugify(title, slug):
    assert sh.slugify(title) == slug


def test_scoring_dedupes_same_gap_and_ignores_common_words(fake, monkeypatch):
    from evobench.m1_reverse_engineering.reader import Requirement, RequirementList
    from evobench.shared.agent_runner import AgentRecord

    monkeypatch.setattr(opp, "_tests_by_module", lambda target, pmap: {})
    gap = "gap (engine): only the first problem is reported"
    reqs = RequirementList(project="demo", commit="0" * 40, requirements=[
        Requirement(id=f"REQ-{i:04d}", statement="An option shows its default value in the help text.",
                    area="demo.core", cites=["x"]) for i in range(20)])
    rec = AgentRecord(agent="a", provider="p", model="m", accepted=True)
    results = [
        sh.PersonaResult(persona="user", record=rec, ideas=[
            _idea(title="Collect errors", new_names=["demo.Thing.collect"], gap="- " + gap, kind="validation-rules"),
            _idea(title="Show default value in the help text", new_names=["demo.Thing.helpx"])]),
        sh.PersonaResult(persona="qa", record=rec, ideas=[
            _idea(title="Report every error", new_names=["demo.Thing.report_all"], gap=gap, kind="configuration")]),
    ]
    scored = {s.id: s for s in opp.score_ideas(None, fake, _diff(), reqs, results, [gap])}
    assert scored["user-1"].gap_backed and "+3 answers an evidenced gap" in scored["user-1"].reasons
    assert scored["qa-1"].duplicate_of == "user-1"            # same gap, different names: still a duplicate
    assert scored["user-2"].similar_requirements == []        # shares only common words with 20 requirements


def test_harder_tasks_need_ideas_across_several_modules(fake, monkeypatch):
    mods = sorted(m.id for m in fake.modules)
    one = sh.IdeasAnswer(ideas=[_idea(title=f"Small idea {i}", new_names=[f"demo.New{i}"]) for i in range(4)])
    assert sh.check_ideas(fake, _diff(), AREAS, one) == []                          # a normal run: fine
    monkeypatch.setenv("EVOBENCH_DIFFICULTY", "hard")
    assert any("HARDER tasks" in p for p in sh.check_ideas(fake, _diff(), AREAS, one))
    monkeypatch.setattr(sh, "HARD_MODULES", len(mods))
    wide = sh.IdeasAnswer(ideas=[_idea(title=f"Wide idea {i}", modules=mods, new_names=[f"demo.New{i}"])
                                 for i in range(4)])
    assert sh.check_ideas(fake, _diff(), AREAS, wide) == []
    assert "HARDER TASKS" in sh.persona_prompt("user", "context", "grid")


def test_harder_task_texts_need_more_rules(monkeypatch):
    monkeypatch.delenv("EVOBENCH_DIFFICULTY", raising=False)
    assert not sh.harder()
    monkeypatch.setenv("EVOBENCH_DIFFICULTY", "hard")
    assert sh.harder() and sh.HARD_RULES == 8
