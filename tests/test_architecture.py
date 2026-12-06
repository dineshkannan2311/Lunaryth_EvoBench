"""Architecture facts and diagrams: link kinds, the grouping checker, and the Mermaid self-check."""

import pytest

from evobench.m1_reverse_engineering import architecture as arch
from evobench.m1_reverse_engineering import project_map
from evobench.m1_reverse_engineering.architecture import Component


def _good_parts():
    return [
        Component(id="api", name="Public entry", responsibility="What users import.", modules=["demo"]),
        Component(id="engine", name="Engine", responsibility="Builds things.", modules=["demo.core", "demo._util"]),
        Component(id="values", name="Value types", responsibility="Turns text into numbers.", modules=["demo.types"]),
    ]


def test_import_kinds(fake):
    edges = {(m.id, e.target): e.kind for m in fake.modules for e in m.import_edges}
    assert edges[("demo.core", "demo._util")] == "runtime"
    assert edges[("demo.core", "demo.types")] == "runtime"      # "from . import types"
    assert edges[("demo.types", "demo._util")] == "lazy"        # inside a function
    assert edges[("demo.types", "demo.core")] == "types-only"   # inside "if t.TYPE_CHECKING:"
    drawn = arch.module_links(fake)
    assert ("demo.types", "demo.core", "types-only") not in drawn
    assert all(kind in arch.DRAWN_KINDS for *_, kind in drawn)


def test_module_diagram(fake):
    text = arch.mermaid_modules(fake)
    assert arch.check_mermaid(text) == []
    assert "  m_demo_core --> m_demo__util" in text
    assert "  m_demo_types -.-> m_demo__util" in text
    assert "m_demo_types --> m_demo_core" not in text and "m_demo_types -.-> m_demo_core" not in text
    assert 'subgraph grp_private["Private helper modules"]' in text


def test_grouping_checker(fake):
    assert arch.check_components(fake, _good_parts()) == []
    bad = _good_parts()
    bad[1].modules = ["demo.core", "demo.ghost"]          # drops _util, invents ghost
    bad[2].modules.append("demo.core")                    # core twice
    bad.append(Component(id="end", name="", responsibility="", modules=[]))
    problems = "\n".join(arch.check_components(fake, bad))
    for expected in ["module not in any part: demo._util", "does not exist: demo.ghost",
                     "more than one part: demo.core", "part id 'end'", "has no name", "has no modules"]:
        assert expected in problems
    assert "expected 3 to 10 parts, got 1" in arch.check_components(fake, _good_parts()[:1])[0]


def test_component_links_come_from_facts(fake):
    links = {(lk.source, lk.target): lk for lk in arch.component_links(fake, _good_parts())}
    assert set(links) == {("api", "engine"), ("api", "values"), ("engine", "values"), ("values", "engine")}
    assert links[("values", "engine")].kinds == ["lazy"]   # only the lazy link; the type-hint one is not drawn
    assert links[("api", "engine")].links == 1


def test_component_diagram_is_safe(fake):
    parts = _good_parts()
    parts[0].responsibility = 'Says "hi" <script>alert(1)</script> [x] {y}'
    text = arch.mermaid_components(fake, parts)
    assert arch.check_mermaid(text) == []
    assert "<script>" not in text and "#lt;script#gt;" in text
    assert "  values -.->|1 link| engine" in text and "  api -->|1 link| engine" in text
    with pytest.raises(ValueError, match="grouping rejected"):
        arch.mermaid_components(fake, parts[:2])


@pytest.mark.parametrize(("text", "expected"), [
    ("graph LR\n  a[\"A\"]\n", "first line"),
    ("flowchart LR\n  a[\"A\"]\n  a --> b\n", "not declared: b"),
    ("flowchart LR\n  subgraph g[\"G\"]\n  a[\"A\"]\n", "not closed"),
    ("flowchart LR\n  a[\"say \"hi\"\"]\n", "double quote"),
    ("flowchart LR\n  a[\"A\"]\n  a ==> a\n", "not a shape"),
    ("flowchart LR\n  end[\"A\"]\n", "reserved word"),
    ("flowchart LR\n  a[\"A\"]\n  a[\"B\"]\n", "declared twice"),
])
def test_mermaid_check_catches_mistakes(text, expected):
    assert any(expected in p for p in arch.check_mermaid(text))


def test_save_writes_both_diagrams(fake, tmp_path):
    written = project_map.save(fake, components=_good_parts(), cache_dir=tmp_path)
    assert {"modules.mmd", "components.mmd"} <= set(written)
    for name in ("modules.mmd", "components.mmd"):
        assert arch.check_mermaid(written[name].read_text(encoding="utf-8")) == []
    md = written["project-map.md"].read_text(encoding="utf-8")
    assert "- `demo.types` uses inside functions: `demo._util`" in md
