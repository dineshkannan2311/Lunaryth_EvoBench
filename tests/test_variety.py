"""Variety (6 Dec): tasks must differ from the start; copies refused, near ones ranked down; easy ones capped."""
from evobench.m2_opportunity import opportunity as opp
from evobench.m2_opportunity import stakeholder as sh
from evobench.shared import variety


def test_verdicts_words_meaning_and_names():
    a = "Secret options never show their value in help. New public names: `click.Option.secret`."
    assert variety.compare(a, a)["verdict"] == "copy"                                   # same words
    assert variety.compare("alpha beta gamma", "delta epsilon zeta", [1, 0], [0.99, 0.1])["verdict"] == "copy"
    assert variety.compare("alpha beta gamma", "delta epsilon zeta", [1, 0], [0.8, 0.6])["verdict"] == "near"
    assert variety.compare("alpha beta gamma", "delta epsilon zeta", [1, 0], [0, 1])["verdict"] == "different"
    other = "Path values must stay inside a folder. - New public names: `click.Path.within`."
    assert variety.compare("totally unrelated words here", other, None, None, {"click.Path.within"})["names"]
    assert variety.compare(a, other)["verdict"] == "different"     # mentioning click names is not the same feature
    assert variety.added_names(other) == {"click.Path.within"}


def test_changed_code_places():
    patch = "+++ b/src/click/core.py\n@@ -1,2 +1,3 @@ class Option(Parameter):\n+x\n"
    assert variety.changed_code(patch) == {"core.py:Option"}


def _s(i, difficulty, area, kind, score):
    idea = sh.Idea(title=f"Idea {i} title", problem="Users need this feature badly today.", behaviour="It does a "
                   "clear new thing for users, described in two sentences. Plain code checks it.", kind=kind,
                   area=area, modules=["m"], new_names=[f"click.N{i}"])
    return opp.ScoredIdea(id=f"p-{i}", persona="user", idea=idea, difficulty=difficulty, score=score)


def test_at_most_one_easy_task_in_every_three():
    pool = [_s(1, "easy", "a1", "value-type", 9), _s(2, "easy", "a2", "interaction", 8),
            _s(3, "medium", "a3", "output-format", 1), _s(4, "hard", "a4", "configuration", 0),
            _s(5, "easy", "a5", "security", 0)]
    chosen = opp.select(pool, 3).selected
    assert sum(1 for i in chosen if i in {"p-1", "p-2", "p-5"}) == 1 and {"p-3", "p-4"} <= set(chosen)


def test_an_idea_close_to_a_chosen_one_is_skipped():
    pool = [_s(1, "medium", "a1", "value-type", 9), _s(2, "medium", "a2", "interaction", 8),
            _s(3, "medium", "a3", "output-format", 1)]
    chosen = opp.select(pool, 2, close=lambda a, b: {a.id, b.id} == {"p-1", "p-2"}).selected
    assert chosen == ["p-1", "p-3"]


def _spec(folder, slug, text, mtime):
    import os
    d = folder / "specs" / slug
    d.mkdir(parents=True)
    (d / "spec.json").write_text("{}", encoding="utf-8")
    (d / "instruction.md").write_text(text, encoding="utf-8")
    os.utime(d / "spec.json", (mtime, mtime))


def test_an_idea_that_is_already_an_earlier_task_is_not_new(tmp_path, monkeypatch):
    # Lesson (6 Dec): yesterday's idea came back, its own folder was skipped, and it counted as the 'new' task.
    old = _s(1, "medium", "a1", "value-type", 5)
    _spec(tmp_path, sh.slugify(old.idea.title), "# Old task\n\nSomething unrelated.", mtime=1000)
    monkeypatch.setenv("EVOBENCH_REQUEST_SINCE", "5000")                  # this request started later
    settings = type("S", (), {"embedding": None})()
    opp._variety(settings, tmp_path, [old], {}, lambda m: None)
    assert old.duplicate_of.startswith("earlier task") and old.score == -100


def test_a_text_written_earlier_in_this_request_still_counts(tmp_path, monkeypatch):
    mine = _s(2, "medium", "a2", "interaction", 5)
    _spec(tmp_path, sh.slugify(mine.idea.title), "# Mine\n\nWritten in round 1.", mtime=9000)
    monkeypatch.setenv("EVOBENCH_REQUEST_SINCE", "5000")
    settings = type("S", (), {"embedding": None})()
    opp._variety(settings, tmp_path, [mine], {}, lambda m: None)
    assert not mine.duplicate_of                                          # a later Claude Code round keeps it
    assert opp.made_now(tmp_path / "specs" / sh.slugify(mine.idea.title) / "spec.json")


def test_already_packed_tasks_are_told_with_their_stage(tmp_path, monkeypatch):
    from evobench import orchestrator
    told = []
    monkeypatch.setattr(orchestrator, "_tell", lambda kind, text, slug, more="", stage="": told.append((text, stage)))
    monkeypatch.setattr(orchestrator, "next_step", lambda a, b: "packed")
    orchestrator._run_task("t1", tmp_path, tmp_path, [], {}, tmp_path / "log.txt", False)
    assert told == [("task finished: packed (already packed in an earlier run; kept as it is, no AI)", "M6")]
    from evobench.shared import plain
    assert "earlier run" in plain.say({"kind": "done", "text": told[0][0]})
