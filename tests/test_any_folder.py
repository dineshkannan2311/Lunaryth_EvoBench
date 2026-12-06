"""M1 takes any folder of Python code (packages, loose scripts, apps), or says clearly what is wrong."""

from pathlib import Path

import pytest

from evobench.m1_reverse_engineering import code_graph, detect, feature_index, graph_view, req_sources
from evobench.m1_reverse_engineering.reader import RequirementList
from evobench.m1_reverse_engineering.scanner import scan_target
from evobench.shared.llm.embeddings import Embedder
from evobench.shared.config import ModelChoice
from evobench.shared.textio import read_text, write_text


def make(root: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        write_text(root / name, text)
    return root


def read(root: Path):
    target = detect.detect(root)
    pmap = scan_target(target)
    return target, pmap, code_graph.build(pmap, root)


def test_loose_scripts_next_to_each_other(tmp_path):
    root = make(
        tmp_path,
        {
            "main.py": "import helper\n\n\ndef run():\n    return helper.add(1, 2)\n",
            "helper.py": "def add(a, b):\n    return a + b\n",
        },
    )
    _, pmap, graph = read(root)
    assert [m.id for m in pmap.modules] == ["helper", "main"]
    assert graph.callers("helper:add") == ["main:run"]
    assert graph.impact("helper:add") == {"main:run": 1}


def test_app_folder_without_init_files(tmp_path):
    root = make(
        tmp_path,
        {
            "backend/main.py": "from services.store import Store\n\n\ndef run():\n    s = Store()\n"
            "    return s.save()\n",
            "backend/services/store.py": "class Store:\n    def save(self):\n        return 1\n",
        },
    )
    _, _, graph = read(root)
    assert graph.callers("backend.services.store:Store.save") == ["backend.main:run"]


def test_several_packages_are_all_read(tmp_path):
    root = make(
        tmp_path,
        {
            "src/alpha/__init__.py": "from .core import go\n",
            "src/alpha/core.py": "def go():\n    pass\n",
            "src/beta/__init__.py": "",
            "src/beta/use.py": "from alpha import go\n\n\ndef f():\n    go()\n",
            "tests/test_a.py": "from alpha import go\n\n\ndef test_go():\n    go()\n",
            "pyproject.toml": '[project]\nname = "alpha"\nversion = "1.2"\n',
        },
    )
    target, pmap, graph = read(root)
    assert (target.name, target.base_tag, target.test_dir) == ("alpha", "1.2", "tests")
    assert graph.callers("alpha.core:go") == ["beta.use:f"]  # followed through alpha/__init__.py
    assert pmap.public_api["go"] == "alpha.core:go"
    assert next(pmap.tests()).uses == ["alpha.core:go"]


def test_a_broken_file_is_left_out_and_named(tmp_path):
    root = make(tmp_path, {"good.py": "def f():\n    pass\n", "old.py": "print 'python 2'\n"})
    _, pmap, _ = read(root)
    assert [m.id for m in pmap.modules] == ["good"]
    assert pmap.skipped == ["old.py: SyntaxError"]


def test_code_without_descriptions_still_gives_the_reader_something(tmp_path):
    root = make(tmp_path, {"tool.py": "def area(w, h):\n    return w * h\n"})
    _, pmap, _ = read(root)
    items = req_sources.collect(root, pmap).items
    assert [i.id for i in items] == ["code:tool:area"] and "w * h" in items[0].text


@pytest.mark.parametrize("files, words", [({"index.js": "let a"}, "no Python code"), ({}, "no Python code")])
def test_clear_message_when_there_is_no_python(tmp_path, files, words):
    with pytest.raises(detect.DetectError, match=words):
        detect.detect(make(tmp_path, files))


def test_same_files_same_id_and_a_changed_file_a_new_id(tmp_path):
    root = make(tmp_path, {"a.py": "x = 1\n"})
    first = detect.detect(root).base_commit
    assert detect.detect(root).base_commit == first and len(first) == 40
    write_text(root / "a.py", "x = 2\n")
    assert detect.detect(root).base_commit != first


def test_changelogs_and_docs_in_other_styles():
    md = "# Changelog\n\n## [1.2.0] - 2024-05-01\n\n### Added\n\n- `go` is faster\n\n## 1.1\n\n- First\n"
    assert [(v, d, len(e)) for v, d, e in req_sources.parse_changelog(md)] == [
        ("1.2.0", "2024-05-01", 1),
        ("1.1", "", 1),
    ]
    rst = "Version 2.0\n-----------\n\n-   Use :func:`~pkg.go`. :pr:`3`\n\n"
    rst += ".. code-block:: python\n\n    hidden()\n\nText\n"
    out = req_sources.rst_to_md(rst)
    assert out.splitlines()[0] == "# Version 2.0" and "`pkg.go`" in out and "hidden" not in out and "Text" in out
    assert len(out.splitlines()) == len(rst.splitlines())  # line numbers stay right


def test_features_are_linked_to_their_lines_and_embeddings_are_paid_once(tmp_path):
    root = make(
        tmp_path, {"shop.py": 'def price(x):\n    """Adds tax."""\n    return x\n\n\ndef stock():\n    return 1\n'}
    )
    _, pmap, graph = read(root)
    sources = req_sources.collect(root, pmap)
    reqs = RequirementList(
        project="shop",
        commit="0" * 40,
        batches=1,
        records=[],
        requirements=[
            {
                "id": "REQ-0001",
                "statement": "price adds tax to a number.",
                "area": "shop",
                "cites": ["docstring:shop:price"],
            }
        ],
    )
    calls = []

    def fake(texts):
        calls.append(len(texts))
        return [[float("tax" in t.lower()), 0.5] for t in texts], len(texts)

    emb = Embedder(ModelChoice(provider="deepseek", model="fake"), tmp_path / "llm.sqlite", call=fake, mode="live")
    index = feature_index.FeatureIndex(graph, root, reqs, sources, embedder=emb)
    place = index.features["REQ-0001"].places[0]
    assert (place.node, place.path, place.line, place.how) == ("shop:price", "shop.py", 1, "docstring")
    assert index.search_code("add the tax")[0].id == "shop:price"
    before = len(calls)
    feature_index.FeatureIndex(graph, root, reqs, sources, embedder=emb)
    assert len(calls) == before  # every text was saved: nothing paid again
    index.save(tmp_path / "feature-graph.json")
    page = read_text(graph_view.save(graph, tmp_path))
    assert "price adds tax" in page and "__DATA__" not in page


def test_tests_next_to_the_code(tmp_path):
    root = make(
        tmp_path,
        {
            "calc.py": "def add(a, b):\n    return a + b\n",
            "test_calc.py": "from calc import add\n\n\ndef test_add():\n    assert add(1, 2) == 3\n",
        },
    )
    target, pmap, _ = read(root)
    assert target.test_dir == "." and [m.id for m in pmap.modules] == ["calc"]
    assert next(pmap.tests()).uses == ["calc:add"]


def test_the_reviewer_corrects_a_false_feature_and_must_show_the_line(tmp_path):
    import json

    from evobench.m1_reverse_engineering import feature_check
    from test_agents import FakeAI

    code = "class Calc:\n    def div(self, a, b):\n        if b == 0:\n            return None\n        return a / b\n"
    root = make(tmp_path, {"calc.py": code + "\n\ndef add(a, b):\n    return a + b\n"})
    _, pmap, graph = read(root)
    said = [("add adds two numbers.", "calc:add"), ("div raises an error for zero.", "calc:Calc")]
    reqs = RequirementList(project="p", commit="0" * 40, requirements=[
        {"id": f"REQ-000{n}", "statement": s, "area": "calc", "cites": [f"docstring:{c}"]}
        for n, (s, c) in enumerate(said, start=1)])  # fmt: skip
    sources = req_sources.collect(root, pmap)
    checker = feature_check.Checker(feature_index.FeatureIndex(graph, root, reqs, sources), root)
    (batch,) = checker.batches()
    first = {"id": "REQ-0001", "verdict": "true", "proofs": ["return a + b", "return a +  b"]}
    wrong = {"id": "REQ-0002", "verdict": "wrong", "correction": "div gives None when the second number is zero."}
    ai = FakeAI({"reviews": [first, wrong | {"proofs": ["raise ValueError"]}]},
                {"reviews": [first, wrong | {"proofs": ["return  None", "if b == 0:"]}]})  # fmt: skip
    reviews = checker.ask(ai, batch)
    assert "is not in the code shown" in ai.prompts[1]  # a made-up proof is rejected
    assert [(r.where, r.node) for r in reviews] == [("calc.py:9", "calc:add"), ("calc.py:4", "calc:Calc.div")]
    assert reviews[0].more == [] and [m.where for m in reviews[1].more] == ["calc.py:3"]  # one line counts once
    feature_check.apply(reviews, reqs, None)
    fixed = reqs.requirements[1]
    assert (fixed.statement, fixed.original, fixed.checked) == (wrong["correction"], said[1][0], "corrected")
    place = feature_index.FeatureIndex(graph, root, reqs, sources).features["REQ-0002"].places[0]
    assert (place.node, place.line, place.how) == ("calc:Calc.div", 2, "checked")
    assert json.loads(reqs.model_dump_json())["requirements"][0]["checked"] == "true"


def test_the_final_list_loses_nothing_and_the_reviewer_drops_claims_without_support(tmp_path):
    import json

    from evobench.m1_reverse_engineering import atlas, feature_check, final_list, report
    from evobench.m1_reverse_engineering.reader import ReaderSummary
    from test_agents import FakeAI

    code = "def show_all(items):\n    if not items:\n        return 'Nothing <yet>.'\n    return items\n"
    readme = "# App\n\nShows things.\n\nNeeds Python 3 to run. Nothing is saved.\n"
    root = make(tmp_path / "p", {"app.py": code, "README.md": readme})
    _, pmap, graph = read(root)
    sources = req_sources.collect(root, pmap)
    assert final_list.fits(graph, root, sources)
    doc = next(i.id for i in sources.items if i.kind == "doc")
    ids = {i.id for i in sources.items}
    good = {"kind": "program", "summary": ["It shows items.", "It is loved by banks."], "items": [
        {"text": "You see all the items.", "sources": sorted(ids - {doc})},
        {"text": "The app needs Python 3.", "sources": [doc]},
        {"text": "An empty list gives a message."},
        {"text": "Nothing is saved.", "sources": [doc]}]}
    bad = good | {"items": [{"text": "It runs show_all for you.", "sources": sorted(ids - {doc})}]}
    ai = FakeAI(bad, good)
    saved = final_list.write(ai, graph, root, sources)
    assert f"{doc} is lost" in ai.prompts[1] and "does not know show_all" in ai.prompts[1]  # documents must be used
    quoted = good | {"items": [{"text": 'You see "no show_all" then.', "sources": sorted(ids)}]}
    assert not final_list.problems(final_list.FinalList(**quoted), ids, {"show_all"})  # a message may say it
    dropped = quoted | {"items": [{"text": "You see the items.", "sources": [doc]}],
                        "left_out": [{"id": i, "why": "Already covered by the first item."} for i in ids]}
    assert "is no reason to leave it out" in "".join(final_list.problems(final_list.FinalList(**dropped), ids, set()))
    reqs = final_list.requirements(saved, sources, "p", "0" * 40)
    assert [r.id for r in reqs.requirements] == ["REQ-0001", "REQ-0002", "REQ-0003", "REQ-0004"]
    assert (reqs.requirements[0].area, reqs.requirements[2].area) == ("app", "general")

    summary = ReaderSummary(purpose=" ".join(saved.answer.summary), capabilities=[])
    checker = feature_check.Checker(feature_index.FeatureIndex(graph, root, reqs, sources), root, summary)
    (batch,) = checker.batches()
    assert batch.whole and [c.id for c in batch.claims] == ["REQ-0001", "REQ-0002", "REQ-0003", "REQ-0004",
                                                            "SUM-1", "SUM-2"]
    no_proof = {"id": "REQ-0001", "verdict": "true", "proofs": []}
    rest = [{"id": "REQ-0002", "verdict": "unclear"},
            {"id": "REQ-0003", "verdict": "true", "proofs": ["if not items:\n return 'Nothing <yet>.'"]},
            {"id": "REQ-0004", "verdict": "true", "proofs": []},
            {"id": "SUM-1", "verdict": "true", "proofs": ["return items"]}, {"id": "SUM-2", "verdict": "unclear"}]
    ai = FakeAI({"reviews": [no_proof, *rest]}, {"reviews": [no_proof | {"proofs": ["return items"]}, *rest]})
    reviews = checker.ask(ai, batch)
    said = ai.prompts[1].split("rejected by an automatic checker")[1]
    assert "REQ-0001: give 1 to" in said and "REQ-0004" not in said  # only "nothing ..." may have no proof
    assert (reviews[2].where, reviews[2].proof) == ("app.py:2", "if not items:\n    return 'Nothing <yet>.'")
    assert checker.find("def show_all(items):", batch, []) is None  # a name proves nothing
    feature_check.apply(reviews, reqs, summary, sources, root)
    assert summary.purpose == "It shows items."
    _, second, third, fourth = reqs.requirements
    assert (second.checked, reviews[1].where) == ("documented", "README.md:5")
    assert (third.checked, third.area, third.cites) == ("true", "app", ["code:app:show_all"])
    assert (fourth.checked, reviews[3].where) == ("true", "README.md:5")  # "nothing is saved": README proves it
    assert feature_check.description_lines('"""Says it."""\n# so\nx = 1\n') == {1, 2}
    heads = "def f(a):\n    pass\ndef g(a=1):\n    pass\nclass E(Exception):\n    x = 1\n"
    assert feature_check.description_lines(heads) == {1}

    folder = tmp_path / "out"
    folder.mkdir()
    feature_index.FeatureIndex(graph, root, reqs, sources).save(folder / "feature-graph.json")
    done = feature_check.FeatureCheck(reviews=reviews)
    write_text(folder / "feature-check.json", done.model_dump_json())
    write_text(folder / "requirements.json", reqs.model_dump_json())
    write_text(folder / "project-map.json", json.dumps({"project": "p"}))
    atlas.save(graph, root, folder, {})
    page = read_text(report.save(folder))
    assert page.count("An empty list gives a message.") == 1 and "Nothing &lt;yet&gt;" in page
    assert "  ✓ An empty list gives a message.  [app.py:2]" in report.text(folder).splitlines()
