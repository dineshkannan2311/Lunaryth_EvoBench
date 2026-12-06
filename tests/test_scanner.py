"""Station 2 (plain code): the scanner, the coverage mapping and the summary, on a tiny fake project."""

from evobench.m1_reverse_engineering import project_map
from evobench.m1_reverse_engineering.coverage_map import _base_test, build_coverage


def test_modules_classes_functions(fake):
    assert [m.id for m in fake.modules] == ["demo", "demo._util", "demo.core", "demo.types"]
    core = next(m for m in fake.modules if m.id == "demo.core")
    assert core.path == "src/demo/core.py"
    assert core.doc == "Core objects."
    assert core.imports == ["demo._util", "demo.types"]
    fn_ids = [f.id for f in core.functions]
    # overload stubs skipped; setter and the second platform branch get unique ids
    assert fn_ids.count("demo.core:make") == 1
    assert "demo.core:Thing.big" in fn_ids and any(i.startswith("demo.core:Thing.big@L") for i in fn_ids)
    assert "demo.core:platform_name" in fn_ids and any(i.startswith("demo.core:platform_name@L") for i in fn_ids)
    init = next(f for f in core.functions if f.id == "demo.core:Thing.__init__")
    assert init.signature == "(self, size: int=1) -> None"
    assert init.doc == "Make it."
    assert init.body_lineno == init.lineno + 2  # first line after the docstring
    assert init.public and init.kind == "method"
    assert not next(f for f in core.functions if f.id == "demo.core:Thing._secret").public
    assert next(m for m in fake.modules if m.id == "demo._util").public is False


def test_public_api_constants_and_deprecated(fake):
    assert fake.public_api == {"NUMBER": "demo.types:NUMBER", "Thing": "demo.core:Thing", "make": "demo.core:make"}
    assert all(oid in fake.object_ids() for oid in fake.public_api.values())
    assert fake.deprecated_api == ["OldThing"]
    consts = {c.name: c for c in fake.constants()}
    assert consts["NUMBER"].annotation == "t.Final[Number]" and consts["NUMBER"].value == "Number()"
    assert consts["NUMBER"].public and not consts["_hidden"].public


def test_tests_found_with_static_uses(fake):
    tests = {t.id: t for t in fake.tests()}
    assert sorted(tests) == [
        "tests/sub/test_number.py::test_constant",
        "tests/test_core.py::TestGroup::test_number",
        "tests/test_core.py::test_make",
        "tests/test_core.py::test_thing_big",
    ]  # typing_example.py and helper_not_a_test are not tests
    assert tests["tests/test_core.py::test_make"].uses == ["demo.core:make"]
    assert tests["tests/test_core.py::test_thing_big"].uses == ["demo.core:Thing"]
    # demo.types.Number().convert -> the class (the call breaks the chain), not the module as well
    assert tests["tests/test_core.py::TestGroup::test_number"].uses == ["demo.types:Number"]
    assert tests["tests/test_core.py::TestGroup::test_number"].parametrized
    assert tests["tests/sub/test_number.py::test_constant"].uses == ["demo.types:NUMBER"]


def test_base_test_id():
    assert _base_test("tests/test_x.py::test_y[a-b]|run") == "tests/test_x.py::test_y"
    assert _base_test("tests/test_x.py::TestA::test_y|setup") == "tests/test_x.py::TestA::test_y"
    assert _base_test("") is None


def test_build_coverage_maps_lines_to_functions(fake):
    core = next(m for m in fake.modules if m.id == "demo.core")
    make = next(f for f in core.functions if f.id == "demo.core:make")
    init = next(f for f in core.functions if f.id == "demo.core:Thing.__init__")
    secret = next(f for f in core.functions if f.id == "demo.core:Thing._secret")
    cov_json = {"files": {
        "src/demo/core.py": {
            "executed_lines": [make.body_lineno, init.body_lineno],
            "missing_lines": [secret.body_lineno],
            "contexts": {
                str(make.body_lineno): ["", "tests/test_core.py::test_make|run"],
                str(init.body_lineno): ["tests/test_core.py::test_make|run",
                                        "tests/test_core.py::test_thing_big|run",
                                        "tests/test_core.py::TestGroup::test_number[1]|run"],
            },
        },
    }}
    outcomes = {"tests/test_core.py::test_make": "passed", "tests/test_core.py::test_thing_big": "failed"}
    summary, full = build_coverage(fake, cov_json, outcomes)
    assert summary.tests_passed == 1 and summary.tests_failed == 1
    assert summary.statements == 3 and summary.covered == 2
    assert summary.functions["demo.core:make"].tests == 1
    assert summary.functions["demo.core:Thing._secret"].statements == 1
    assert summary.functions["demo.core:Thing._secret"].covered == 0
    assert full["demo.core:Thing.__init__"] == [
        "tests/test_core.py::TestGroup::test_number",
        "tests/test_core.py::test_make",
        "tests/test_core.py::test_thing_big",
    ]
    # most focused tests first: test_make touches 2 functions, the others only 1
    assert summary.functions["demo.core:Thing.__init__"].sample_tests[-1] == "tests/test_core.py::test_make"


def test_feature_areas_and_markdown(fake, tmp_path):
    md = project_map.render_markdown(fake)
    assert "# Project map: demo (me/demo @ 000000000000)" in md
    assert "Coverage: not measured" in md
    assert "Deprecated (kept only for old code; do not build on them): OldThing" in md
    assert "- def `make(x)`: Build a Thing." in md
    assert "`demo._util`" in md and "### `demo._util`" not in md  # private: named, not detailed
    areas = {a.module: a for a in project_map.feature_areas(fake)}
    assert areas["demo.core"].tests_naming_it == 2 and areas["demo.types"].tests_naming_it == 2
    written = project_map.save(fake, cache_dir=tmp_path / "out")
    assert sorted(written) == ["modules.mmd", "project-map.json", "project-map.md"]
    assert written["project-map.json"].parent == tmp_path / "out" / "understand" / "demo-000000000000"
    assert project_map.load(written["project-map.json"]) == fake
    assert all(p.read_bytes().count(b"\r\n") == 0 for p in written.values())
