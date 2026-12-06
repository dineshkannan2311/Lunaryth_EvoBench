"""Requirement sources: docs split at headings, changelog entries, docstrings and tests, with pointers."""

from evobench.m1_reverse_engineering import req_sources as rs
DOC = """\
(things)=

# Things

A `Thing` has a size. See {func}`make` and {ref}`the guide <guide>`.

```python
# Not a heading: a comment inside a code example
make(3)
```

## Big things

Set {meth}`Thing.big` to grow it. Fixed in {pr}`42`.
"""

CHANGES = """\
## Version 2.0

Unreleased

- Add `make` with a string, which is
  turned into a number. {issue}`7`
- `Thing.size` can be changed.

## Version 1.0

Released 2024-01-02

- First release.
"""


def _add_docs(root):
    (root / "docs").mkdir()
    (root / "docs" / "things.md").write_bytes(DOC.encode("utf-8"))
    (root / "docs" / "license.md").write_bytes(b"# License\n\nBSD.\n")
    (root / "CHANGES.md").write_bytes(CHANGES.encode("utf-8"))


def test_doc_sections_skip_code_fences():
    sections = rs.doc_sections(DOC)
    assert [(line, path) for line, path, _ in sections] == [(3, ["Things"]), (12, ["Things", "Big things"])]
    assert "Not a heading" in sections[0][2]       # kept as text of its section, not a heading


def test_plain_text_and_changelog():
    assert rs._plain("See {func}`make`, {ref}`the guide <guide>` and {pr}`42`.") == "See `make`, the guide and ."
    versions = rs.parse_changelog(CHANGES)
    assert [(v, d) for v, d, _ in versions] == [("2.0", "unreleased"), ("1.0", "2024-01-02")]
    assert versions[0][2] == [(5, "Add `make` with a string, which is turned into a number."),
                              (7, "`Thing.size` can be changed.")]


def test_collect_all_sources(fake, tmp_path):
    _add_docs(tmp_path)
    src = rs.collect(tmp_path, fake)
    by = src.by_id()
    assert src.counts() == {"doc": 2, "changelog": 3, "docstring": 5, "test": 4}

    doc = by["doc:things.md#L3"]
    assert doc.title == "Things" and doc.pointer == "docs/things.md:3"
    assert "make(3)" not in doc.text and "(things)=" not in doc.text   # code and anchors are not promises
    assert doc.objects == ["demo.core:Thing", "demo.core:make"]
    assert by["doc:things.md#L12"].objects == ["demo.core:Thing.big"]
    assert not any(i.pointer.startswith("docs/license.md") for i in src.items)

    entry = by["changelog:2.0#2"]
    assert entry.title == "Version 2.0 (not released yet)" and entry.pointer == "CHANGES.md:7"
    assert entry.objects == ["demo.core:Thing"]   # Thing.size is a stored value, so the link stops at Thing

    assert by["docstring:demo.core:make"].text == "Build a Thing."
    assert by["docstring:demo.core:make"].pointer.startswith("src/demo/core.py:")
    assert "docstring:demo.core:Thing._secret" not in by                # private: not a promise to users

    test = by["test:tests/test_core.py::TestGroup::test_number"]
    assert test.title == "TestGroup: number" and test.objects == ["demo.types:Number"]


def test_name_resolver(fake):
    names = rs._NameResolver(fake)
    assert names.resolve("make()") == "demo.core:make"
    assert names.resolve("demo.Thing.big") == "demo.core:Thing.big"
    assert names.resolve("Number") == "demo.types:Number"          # not exported, but the only one
    assert names.resolve("helper") == "demo._util:helper"
    assert names.resolve("platform_name") == "demo.core:platform_name"  # 2nd copy is a platform branch
    assert names.resolve("str") is None and names.resolve("a b") is None


def test_check_citations(fake, tmp_path):
    _add_docs(tmp_path)
    src = rs.collect(tmp_path, fake)
    assert rs.check_citations(src, ["doc:things.md#L3", "changelog:1.0#1"]) == []
    assert rs.check_citations(src, ["doc:nope.md#L1"]) == ["cites a source that does not exist: doc:nope.md#L1"]


def test_long_text_is_cut():
    text = rs._cut("x" * (rs.MAX_TEXT + 100))
    assert len(text) <= rs.MAX_TEXT and text.endswith("...(cut)")

