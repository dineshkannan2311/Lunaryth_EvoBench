"""M2 and M3 ask the atlas (M1's one-file map): closest features for the idea check, code cards for specs, builders."""

import sqlite3
from array import array
from contextlib import closing
from types import SimpleNamespace

from evobench.m1_reverse_engineering import atlas
from evobench.m2_opportunity import atlas_facts, gap_verify, idea_verify
from evobench.m2_opportunity.stakeholder import Idea
from evobench.m3_forward_engineering import station


def _vec(*xs: float) -> bytes:
    return array("f", xs).tobytes()


def _atlas(tmp_path):
    path = tmp_path / atlas.FILE
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript(atlas._SCHEMA)
        db.executemany("INSERT INTO code VALUES (?,?,?,?,?,?,?,?,?,?,?)", [
            ("app", "app", "module", "app.py", 1, 40, 1, 0, 0, "", ""),
            ("app:Path", "Path", "class", "app.py", 3, 20, 1, 2, 4, "low", "a path value"),
            ("app:prompt", "prompt", "function", "app.py", 22, 30, 1, 1, 0, "high", "asks the user")])
        db.executemany("INSERT INTO feature VALUES (?,?,?,?)", [
            ("REQ-0001", "Short options can be combined into one argument.", "app", ""),
            ("REQ-0002", "Path type works correctly.", "app", ""),
            ("REQ-0003", "The prompt asks again after a wrong value.", "app", "")])
        db.executemany("INSERT INTO feature_code VALUES (?,?,?,?,?,?)", [
            ("REQ-0001", "app:Path", "app.py", 5, "cited", "x = y"),
            ("REQ-0002", "app:Path", "app.py", 3, "cited", ""),
            ("REQ-0003", "app:prompt", "app.py", 25, "cited", "")])
        db.executemany("INSERT INTO test VALUES (?,?)", [("app:Path", "tests/test_app.py::test_path")])
        db.executemany("INSERT INTO embedding VALUES (?,?,?,?)", [
            ("REQ-0001", "m", "h", _vec(1, 0)), ("REQ-0002", "m", "h", _vec(0.6, 0.8)),
            ("REQ-0003", "m", "h", _vec(0, 1)), ("app:Path", "m", "h", _vec(1, 0)),
            ("app:prompt", "m", "h", _vec(0, 1)), ("app", "m", "h", _vec(1, 0))])
        db.execute(f"PRAGMA user_version = {atlas.VERSION}")
    return atlas.Atlas(path)


def _idea(title: str, behaviour: str = "It does a thing.") -> Idea:
    return Idea(title=title, problem="People need it.", behaviour=behaviour, kind="value-type", area="core",
                modules=["app"], new_names=[])


def test_cards_and_meaning(tmp_path):
    at = _atlas(tmp_path)
    card = at.cards(["REQ-0001", "app:Path", "app:Path"])          # a feature id is no code: skipped; repeats once
    assert card.count("app:Path  (class, app.py:3)") == 1
    assert "does: Short options can be combined" in card and "works correctly" not in card   # vague left out
    assert "[proof, line 5: x = y]" in card and "tests/test_app.py::test_path" in card
    assert at.cards(["app:Path", "app:prompt"], max_chars=10).strip() == ""
    assert at.closest(array("f", [1, 0]), "feature", 2) == [("REQ-0001", 1.0), ("REQ-0002", 0.6)]
    assert [i for i, _ in at.closest(array("f", [0, 1]), "code", 5)] == ["app:prompt", "app:Path"]  # no modules


def test_m2_closest_features_and_code_facts(tmp_path):
    at = _atlas(tmp_path)
    ideas = [_idea("Combined flags"), _idea("Ask again", "The prompt asks again after a wrong value.")]
    hits = atlas_facts.closest_features(at, ideas, [array("f", [1, 0]), None], limit=1)
    assert hits[0] == [("REQ-0001", 1.0)]                         # by meaning
    assert hits[1] == [("REQ-0003", 0.0)]                         # no meaning: by shared words
    shown = atlas_facts.shown(at, hits[0] + hits[1])
    assert shown[0] == "REQ-0001 (1.00): Short options can be combined into one argument. -> app.py:5"
    assert shown[1].startswith("REQ-0003 (shared words)")

    named = _idea("Safe path", "Adds `app.Path(within=...)` and `Path.within`; see `not a name!`.")
    assert atlas_facts.names_in(named, "app") == ["Path", "Path.within"]
    facts = atlas_facts.code_facts(at, named, array("f", [0, 1]), "app", limit=2)
    assert facts.index("app:Path ") < facts.index("app:prompt ")  # the named code first, then by meaning
    assert atlas_facts.meanings(["a"], None) == [None]

    class Broken:
        def embed(self, texts):
            raise RuntimeError("no key")

    assert atlas_facts.meanings(["a", "b"], Broken()) == [None, None]   # never stops M2


def test_idea_check_shows_atlas_features_first(monkeypatch):
    reqs = SimpleNamespace(requirements=[SimpleNamespace(id=f"REQ-{n}", statement=f"s{n}") for n in range(1, 5)])
    word_found = [reqs.requirements[0], reqs.requirements[1]]
    monkeypatch.setattr(gap_verify, "candidates", lambda twin, r, p: [(word_found, ["app:Path"])])
    twin = SimpleNamespace(model_copy=lambda update: None)
    ((rs, names),) = idea_verify._cands(twin, [_idea("x")], reqs, None, [["REQ-3", "REQ-1", "REQ-404"]])
    assert [r.id for r in rs] == ["REQ-3", "REQ-1", "REQ-2"] and names == ["app:Path"]
    ((rs, _),) = idea_verify._cands(twin, [_idea("x")], reqs, None)
    assert [r.id for r in rs] == ["REQ-1", "REQ-2"]                     # without the atlas: as before


def test_m3_builder_sees_cards(tmp_path, monkeypatch):
    assert station.atlas_facts(None, None) == ""
    monkeypatch.setattr(atlas, "try_load", lambda target: _atlas(tmp_path))
    plan = SimpleNamespace(seeds=["app:prompt"])
    assert station.atlas_facts(None, plan).startswith("app:prompt  (function, app.py:22)")
    monkeypatch.setattr(atlas, "try_load", lambda target: None)
    assert station.atlas_facts(None, plan) == ""                       # no atlas: the build goes on as before
