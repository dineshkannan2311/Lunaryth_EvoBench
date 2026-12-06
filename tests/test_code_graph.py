"""The code graph: links found in a tiny fake project, and what a builder gets to see."""

from pathlib import Path

from evobench.m1_reverse_engineering import code_graph as cg
from evobench.m1_reverse_engineering.scanner import scan

CORE = '''
class Parameter:
    def __init__(self, name):
        self.name = name


class Option(Parameter):
    def __init__(self, name, secret=False):
        super().__init__(name)
        self.secret = secret
        self.check()

    def check(self):
        return True
'''

DECORATORS = '''
from .core import Option


def option(name, cls=None):
    if cls is None:
        cls = Option
    return cls(name)


def make():
    return Option("x")
'''

INIT = '''
from .core import Option as Option
from .decorators import option as option
'''


def _project(tmp_path: Path):
    pkg = tmp_path / "src" / "demo"
    pkg.mkdir(parents=True)
    (pkg / "__init__.py").write_text(INIT, encoding="utf-8")
    (pkg / "core.py").write_text(CORE, encoding="utf-8")
    (pkg / "decorators.py").write_text(DECORATORS, encoding="utf-8")
    (tmp_path / "tests").mkdir()
    pmap = scan(tmp_path, project="demo", repository="x/demo", commit="0" * 40, package="demo")
    return pmap, cg.build(pmap, tmp_path, {"demo.core:Option.__init__": ["t1", "t2"]})


def test_graph_links(tmp_path):
    _, g = _project(tmp_path)
    assert g.out("demo.core:Option", "inherits") == ["demo.core:Parameter"]
    assert "demo.core:Parameter.__init__" in g.callees("demo.core:Option.__init__")   # super().__init__
    assert "demo.core:Option.check" in g.callees("demo.core:Option.__init__")         # self.check()
    assert g.creators("demo.core:Option") == ["demo.decorators:make", "demo.decorators:option"]  # cls = Option
    assert g.node("demo.core:Option.__init__").tests == 2


def test_context_plan_adds_connected_code_from_other_files(tmp_path):
    _, g = _project(tmp_path)
    text = "Add a `secret` flag to `click.Option`... no: to `demo.Option`.\n```python\ndemo.option('x')\n```"
    seeds = cg.seeds_from_text(g, text)
    assert seeds == ["demo.core:Option"]                 # the example code is not a seed
    plan = cg.context_plan(g, seeds, ["demo.core"], "demo")
    assert plan.full_modules == ["demo.core"]
    assert "demo.decorators:option" in plan.excerpts     # who creates Option, from another file
    assert "created by" in plan.code_map and "run by 2 existing tests" in plan.code_map
    assert "def option" in cg.excerpt_text(tmp_path, g, "demo.decorators:option")
    assert "flowchart LR" in cg.mermaid_focus(g, plan)


def test_big_module_view_is_outline_plus_focus(tmp_path):
    _, g = _project(tmp_path)
    focus = cg.focus_in_module(g, "demo.core", ["demo.core:Option"])
    assert focus[0] == "demo.core:Option" and "demo.core:Option.check" not in focus   # shown with its class
    view = cg.module_view(tmp_path, g, "demo.core", focus)
    assert "class Parameter:" in view.split("Exact text")[0]          # outline names every class
    assert "Exact text of `demo.core:Option`" in view and "self.check()" in view
    assert "self.name = name" not in view.split("Exact text")[1]     # Parameter body is not in the focus


def test_general_requirements_are_placed_by_the_names_they_mention():
    from evobench.m1_reverse_engineering.reader import Requirement, RequirementList, place_general

    texts = {"demo.core": "class Option:\n    def __init__(self, flag_value=None, envvar=None):\n        pass\n",
             "demo.testing": "class CliRunner:\n    pass\n"}

    def req(i, s):
        return Requirement(id=f"REQ-{i}", statement=s, area="general", cites=["x"])

    reqs = RequirementList(project="demo", commit="0", requirements=[
        req(1, "A flag passes `flag_value` to the function."),
        req(2, "The `demo.testing` module invokes commands in tests."),
        req(3, "Install with `pip install -e` during development."),
    ])
    assert place_general(reqs, texts, "demo") == 2
    assert [r.area for r in reqs.requirements] == ["demo.core", "demo.testing", "general"]


def _graph(tmp_path, files):
    from evobench.m1_reverse_engineering import detect
    from evobench.m1_reverse_engineering.scanner import scan_target

    for name, text in files.items():
        (tmp_path / name).write_text(text, encoding="utf-8")
    return cg.build(scan_target(detect.detect(tmp_path)), tmp_path)


def test_functions_used_through_a_table_are_linked(tmp_path):
    g = _graph(tmp_path, {
        "ops.py": "def add(a, b):\n    return a + b\n\n\ndef power(a, b):\n    return a ** b\n\n\n"
                  "def unused():\n    pass\n\n\nTOTAL = add(1, 2)\nOPS = {'+': add}\nOPS['^'] = power\n",
        "app.py": "from ops import OPS, TOTAL\nimport ops\n\n\ndef main(op):\n    return OPS[op](1, 2)\n\n\n"
                  "def other(op):\n    return ops.OPS.get(op)\n\n\ndef number():\n    return TOTAL\n\n\n"
                  "def hidden(OPS):\n    return OPS\n\n\nif __name__ == '__main__':\n    main('+')\n",
    })
    assert g.into("ops:add", "refers") == ["app:main", "app:other", "ops"]      # ops itself runs add at the start
    assert set(g.impact("ops:power")) == {"app:main", "app:other", "app"}
    assert g.impact("ops:unused") == {}
    assert g.impact("app:main") == {"app": 1}                                   # the script runs it


def test_methods_used_through_an_attribute_are_linked(tmp_path):
    g = _graph(tmp_path, {"calc.py": (
        "class Base:\n    def __init__(self):\n        self.ops = {'+': self.add}\n\n"
        "    def add(self, a, b):\n        return a + b\n\n    def sub(self, a, b):\n        return a - b\n\n"
        "    table = {'-': sub}\n\n\nclass Calc(Base):\n    def run(self, op):\n        return self.ops[op](1, 2)\n\n"
        "    def run2(self, op):\n        return self.table[op](self, 1, 2)\n")})
    assert set(g.into("calc:Base.add", "refers")) == {"calc:Base.__init__", "calc:Calc.run"}
    assert g.into("calc:Base.sub", "refers") == ["calc:Calc.run2"]


def test_an_input_with_the_name_of_a_function_is_not_that_function(tmp_path):
    g = _graph(tmp_path, {"a.py": (
        "def save():\n    pass\n\n\nclass Job:\n    def __init__(self, save):\n        self.save = save\n\n"
        "    def run(self):\n        return self.save\n")})
    assert g.impact("a:save") == {}


def test_real_calls_add_links_the_text_does_not_show(tmp_path):
    import json
    import os
    import subprocess
    import sys

    from evobench.m1_reverse_engineering import calls_map, detect
    from evobench.m1_reverse_engineering.scanner import scan_target

    root = tmp_path / "project"
    root.mkdir()
    (root / "shop.py").write_text(
        "def call(x, name):\n    return getattr(x, 'do_' + name)()\n\n\nclass Shop:\n    @property\n"
        "    def do_buy(self):\n        return lambda: self.pay()\n\n    def pay(self):\n        return 1\n\n"
        "    def do_sort(self):\n        return sorted([2, 1], key=price)\n\n\ndef price(x):\n    return x\n",
        encoding="utf-8")
    (root / "test_shop.py").write_text(
        "from shop import Shop, call\n\n\ndef test_it():\n    assert call(Shop(), 'buy') == 1\n"
        "    assert call(Shop(), 'sort') == [1, 2]\n", encoding="utf-8")
    out = tmp_path / "calls.json"
    subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "calls_plugin"], cwd=root,
                   env={**os.environ, "EVOBENCH_ROOT": str(root), "EVOBENCH_CALLS": str(out),
                        "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
                        "PYTHONPATH": str(calls_map.PLUGIN.parent)}, check=True, capture_output=True)
    pmap = scan_target(detect.detect(root))
    calls = [tuple(c) for c in json.loads(out.read_text(encoding="utf-8"))]
    g = cg.build(pmap, root, real_calls=calls)
    assert set(g.out("shop:call", "runs")) == {"shop:Shop.do_buy", "shop:Shop.do_sort"}   # only seen by running
    assert "shop:call" in g.impact("shop:price") and g.out("shop:Shop.do_sort", "runs") == []   # already known


def test_the_atlas_answers_questions_without_ai(tmp_path):
    import json

    from evobench.m1_reverse_engineering import atlas

    root = tmp_path / "project"
    root.mkdir()
    g = _graph(root, {"calc.py": "def add(a, b):\n    return a + b\n\n\ndef divide(a, b):\n    return a / b\n\n\n"
                                 "OPS = {'+': add, '/': divide}\n\n\ndef main(op):\n    return OPS[op](1, 2)\n"})
    feature = {"id": "REQ-0001", "statement": "The tool can divide two numbers.", "area": "calc", "checked": "true",
               "places": [{"node": "calc:divide", "path": "calc.py", "line": 5, "how": "checked"}]}
    review = {"id": "REQ-0001", "node": "calc:divide", "proof": "return a / b", "where": "calc.py:6"}
    (tmp_path / "feature-graph.json").write_text(json.dumps([feature]), encoding="utf-8")
    (tmp_path / "feature-check.json").write_text(json.dumps({"reviews": [review]}), encoding="utf-8")
    for _ in range(2):      # writing it again replaces everything
        path = atlas.save(g, root, tmp_path, {"calc:add": ["t::one"], "calc:divide": ["t::one", "t::two"],
                                                      "calc:main": []})
    book = atlas.Atlas(path)
    card = book.answer("divide")
    assert "used by: calc:main [read in the code]" in card and "proof, line 6: return a / b" in card
    assert "calc:add" in book.answer("what breaks if I change add?").splitlines()[0]
    assert "divide two numbers" in book.answer("which code does division")
    assert {r["id"]: r["risk"] for r in book.rows("SELECT id, risk FROM code WHERE kind = 'function'")} == {
        "calc:add": "low", "calc:divide": "low", "calc:main": "high"}
    assert [r["id"] for r in book.riskiest()] == ["calc:main"]
    book.close()


def test_new_ideas_and_embeddings_join_the_graph(tmp_path):
    import json
    from types import SimpleNamespace

    from evobench.m1_reverse_engineering import atlas, graph_view

    root, folder = tmp_path / "project", tmp_path / "understand" / "calc-1"
    folder.mkdir(parents=True)
    root.mkdir()
    (tmp_path / "opportunity" / "calc-1").mkdir(parents=True)
    g = _graph(root, {"calc.py": "def times(a, b):\n    return a * b\n\n\ndef show(x):\n    print(x)\n"})
    gaps = {"gaps": [{"component": "calc", "description": "Raise a number to a power <x>."}], "gap_reviews": []}
    (tmp_path / "opportunity/calc-1/missing-features.json").write_text(json.dumps(gaps), encoding="utf-8")
    asked = []

    class Fake:
        choice = SimpleNamespace(model="fake")

        def embed(self, texts):
            asked.extend(texts)
            return [atlas.array("f", [1.0, 0.0] if "times" in t or "power" in t else [0.0, 1.0]) for t in texts]

    path = atlas.save(g, root, folder, {}, Fake())
    for _ in range(2):
        book = atlas.Atlas(path)
        edges = {(r["source"], r["target"]) for r in book.rows("SELECT * FROM edge WHERE type = 'close to'")}
        assert ("NEW-1", "calc:times") in edges and len(book.rows("SELECT * FROM embedding")) == 3
        assert "new idea close to it: Raise a number" in book.card("calc:times")
        assert "not built yet" in book.answer("power of numbers", atlas.array("f", [1.0, 0.0]))
        book.close()
        atlas.save(g, root, folder, {})          # without an embedder: the saved vectors stay, nothing is asked
    assert len(asked) == 3
    page = graph_view.save(g, folder).read_text(encoding="utf-8")
    assert "Raise a number to a power" in page and "power <x>" not in page
