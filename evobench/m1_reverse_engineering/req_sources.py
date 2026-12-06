"""Existing-requirement sources: everything that says what the project already promises to do.

Plain code only. It collects "source items" from four places, each with a pointer back to
where it came from (file and line) and the project objects it mentions:

  doc        one item per section of the user documentation (docs/*.md), split at headings
  changelog  one item per bullet of CHANGES.md, with its version
  docstring  the full docstring of every public module, class and function
  test       every test function: its name in words, its docstring, the objects it names

The Reader agent (later) turns these into a short list of existing requirements, and must
cite item ids; a checker then confirms every cited id exists. parse_changelog() is also used
for the upstream novelty check (features added in newer versions).
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from evobench.m1_reverse_engineering.scanner import ProjectMap
from evobench.shared.textio import read_text

MAX_TEXT = 4000                       # characters kept per item (longer text is cut and marked)
LITTLE_DOCS = 8000                    # fewer characters of docs than this: the README is read too
CODE_TEXT = 700                       # characters of code shown for a function nobody described
SKIP_DOC_PAGES = {"changes.md", "changelog.md", "history.md", "code_of_conduct.md",
                  "license.md", "contrib.md", "contributing.md"}  # not behaviour

SourceKind = Literal["doc", "changelog", "docstring", "test", "code"]


class SourceItem(BaseModel):
    id: str                           # "doc:options.md#L42", "changelog:8.5.1#3", "docstring:click.core:Option"
    kind: SourceKind
    title: str
    text: str
    pointer: str                      # "docs/options.md:42" (file:line in the project)
    objects: list[str] = Field(default_factory=list)  # project object ids it mentions


class RequirementSources(BaseModel):
    project: str
    commit: str
    items: list[SourceItem] = Field(default_factory=list)

    def counts(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for item in self.items:
            out[item.kind] = out.get(item.kind, 0) + 1
        return out

    def by_id(self) -> dict[str, SourceItem]:
        return {item.id: item for item in self.items}


# ---- text helpers ------------------------------------------------------------------------

# MyST roles such as {func}`option` or {meth}`Option.get_help_spec`; issue/PR links are dropped.
_ROLE = re.compile(r"\{(\w+)\}`([^`]*)`")
_TICKED = re.compile(r"`([^`\n]+)`")
_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_.]*$")


def _plain(text: str) -> str:
    """MyST markup to plain text: {func}`option` -> `option`; {pr}`3805` -> (removed)."""
    def role(m: re.Match) -> str:
        kind, value = m.group(1), m.group(2)
        if kind in {"pr", "issue", "ghsa", "user", "cve"}:
            return ""
        if kind in {"ref", "doc"}:  # cross-references: keep the visible words
            return value.split("<")[0].strip()
        return f"`{value}`"
    text = _ROLE.sub(role, text)
    return re.sub(r"[ \t]+\n", "\n", re.sub(r"[ \t]{2,}", " ", text)).strip()


def _cut(text: str) -> str:
    return text if len(text) <= MAX_TEXT else text[: MAX_TEXT - 15].rstrip() + " ...(cut)"


class _NameResolver:
    """`option`, `click.Option`, `Option.get_help_spec`, `click.types.Choice` -> object ids."""

    def __init__(self, pmap: ProjectMap):
        self.package = pmap.package
        self.api = pmap.public_api
        self.modules = {m.id for m in pmap.modules}
        self.ids = pmap.object_ids()
        # Bare names that are not exported (CliRunner, CompletionItem): accepted only when exactly
        # one top-level class or function in the whole package has that name, so no guessing.
        found: dict[str, set[str]] = {}
        for obj in [*pmap.classes(), *pmap.functions()]:
            if "." not in obj.qualname and "@L" not in obj.id:
                found.setdefault(obj.qualname, set()).add(obj.id)
        self.unique = {name: next(iter(ids)) for name, ids in found.items() if len(ids) == 1}

    def _member(self, base: str, attr: str) -> str | None:
        if base in self.modules:
            if f"{base}.{attr}" in self.modules:
                return f"{base}.{attr}"
            if base == self.package and attr in self.api:
                return self.api[attr]
            cand = f"{base}:{attr}"
            return cand if cand in self.ids else None
        cand = f"{base}.{attr}"
        return cand if cand in self.ids else None

    def resolve(self, name: str) -> str | None:
        name = name.strip().removesuffix("()").lstrip("~.")
        if not _NAME.match(name):
            return None
        parts = name.split(".")
        if parts[0] == self.package:
            parts = parts[1:]
        if not parts:
            return None
        ref = self._member(self.package, parts[0]) or self.unique.get(parts[0])
        if ref is None:
            return None
        for part in parts[1:]:  # Context.default_map -> Context (a stored value is not in the map)
            nxt = self._member(ref, part)
            if nxt is None:
                break
            ref = nxt
        return ref

    def mentions(self, text: str) -> list[str]:
        found = {oid for token in _TICKED.findall(text) if (oid := self.resolve(token))}
        return sorted(found)


# ---- other text styles (reStructuredText) ---------------------------------------------------

_RST_ROLE = re.compile(r":(?:[a-z]+:)?([a-z]+):`([^`]*)`")
_RST_TEXT = {"note", "warning", "tip", "important", "versionadded", "versionchanged", "deprecated", "admonition"}


def rst_to_md(text: str) -> str:
    """reStructuredText to simple Markdown with the SAME line numbers: underlined titles become '#' headings,
    :func:`~x.y` becomes `x.y`, code blocks and technical directives become empty lines."""
    lines, levels, out = text.splitlines(), [], []
    hide: int | None = None                # inside a hidden block: the indent of the line that opened it
    i = 0
    while i < len(lines):
        line, stripped = lines[i], lines[i].strip()
        indent = len(line) - len(line.lstrip())
        if hide is not None and stripped and indent <= hide:
            hide = None
        if hide is not None:
            out.append("")
            i += 1
            continue
        under = lines[i + 1].rstrip() if i + 1 < len(lines) else ""
        if stripped and re.fullmatch(r"([=\-~^\"'*+#`.:_])\1{2,}", under) and len(under) >= len(stripped) - 1 \
                and not re.fullmatch(r"([=\-~^\"'*+#`.:_])\1{2,}", stripped):
            if under[0] not in levels:
                levels.append(under[0])
            out += ["#" * min(levels.index(under[0]) + 1, 6) + " " + stripped, ""]
            i += 2
            continue
        directive = re.match(r"\.\.\s+([\w:-]+)::\s*(.*)$", stripped)
        if directive and directive.group(1) in _RST_TEXT:
            out.append(" " * indent + directive.group(2))
        elif stripped.startswith(".. ") or stripped == "..":
            out.append("")
            hide = indent
        elif re.fullmatch(r"([=\-~^*#])\1{2,}", stripped):
            out.append("")
        else:
            def role(m: re.Match) -> str:
                kind, value = m.groups()
                if kind in {"pr", "issue", "ghsa", "user", "cve"}:
                    return ""
                return value.split("<")[0].strip() if kind in {"ref", "doc"} else f"`{value.lstrip('~.!')}`"
            out.append(re.sub(r"``([^`]+)``", r"`\1`", _RST_ROLE.sub(role, line)).replace("::", ":")
                       if stripped.endswith("::") else re.sub(r"``([^`]+)``", r"`\1`", _RST_ROLE.sub(role, line)))
            if stripped.endswith("::"):
                hide = indent
        i += 1
    return "\n".join(out)


def read_doc(path: Path) -> str:
    text = read_text(path, lenient=True)
    return text if path.suffix == ".md" else rst_to_md(text)


# ---- the four sources ----------------------------------------------------------------------

def doc_sections(text: str) -> list[tuple[int, list[str], str]]:
    """(line, heading path, section text) for each section of a Markdown page.

    Lines inside ``` fences are kept as text but never read as headings (code comments start with #).
    """
    sections: list[tuple[int, list[str], list[str]]] = []
    path: list[str] = []
    fence: str | None = None
    current: tuple[int, list[str], list[str]] | None = None
    for n, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if fence is None and stripped.startswith(("```", "~~~")):
            fence = stripped[:3]
        elif fence is not None and stripped.startswith(fence):
            fence = None
        elif fence is None and (m := re.match(r"^(#{1,6})\s+(.*?)\s*#*\s*$", line)):
            level, title = len(m.group(1)), _plain(m.group(2))
            path = path[: level - 1] + [title]
            current = (n, list(path), [])
            sections.append(current)
            continue
        if current is not None:
            current[2].append(line)
    return [(n, p, "\n".join(body).strip()) for n, p, body in sections]


def _prose(section: str) -> str:
    """Section text without code blocks and MyST directives (examples are code, not promises)."""
    out, fence = [], None
    for line in section.splitlines():
        stripped = line.strip()
        if fence is None and stripped.startswith(("```", "~~~")):
            fence = stripped[:3]
            continue
        if fence is not None:
            if stripped.startswith(fence):
                fence = None
            continue
        if re.match(r"^\(\S+\)=$", stripped):  # MyST anchor such as (options)=
            continue
        out.append(line)
    return _plain("\n".join(out))


# "## Version 8.5.0"  or  "## [1.2.4] - 2026-10-01", "## 1.2", "# v2.0 (2024-01-01)", "## Unreleased"
_VERSION = re.compile(r"^#{1,3}\s+(?:Version\s+(\S+)|v?\[?(\d+\.\d[\w.]*|Unreleased)\]?(?![\w.]))(.*)$")


def parse_changelog(text: str) -> list[tuple[str, str, list[tuple[int, str]]]]:
    """(version, release date or '', [(line, entry text)]) for each '## Version x' section."""
    versions: list[tuple[str, str, list[tuple[int, str]]]] = []
    current: tuple[str, str, list[tuple[int, str]]] | None = None
    entry: list[str] = []
    entry_line = 0

    def close_entry() -> None:
        nonlocal entry
        if current is not None and entry:
            current[2].append((entry_line, _plain(" ".join(s.strip() for s in entry))))
        entry = []

    for n, line in enumerate(text.splitlines(), start=1):
        if m := _VERSION.match(line):
            close_entry()
            date = re.search(r"\d{4}-\d\d-\d\d", m.group(3) or "")
            current = (m.group(1) or m.group(2), date.group() if date else "", [])
            versions.append(current)
        elif line.startswith("#"):                    # "### Fixed" inside a version
            close_entry()
        elif current is None:
            continue
        elif (m := re.match(r"^(Released|Unreleased)\b[:\s]*(.*)$", line)) and not current[1]:
            date = m.group(2).strip() if m.group(1) == "Released" else "unreleased"
            versions[-1] = current = (current[0], date, current[2])
        elif re.match(r"^\s{0,3}[-*]\s+", line):
            close_entry()
            entry, entry_line = [re.sub(r"^\s{0,3}[-*]\s+", "", line)], n
        elif line.strip() and entry:
            entry.append(line)
        elif not line.strip():
            close_entry()
    close_entry()
    return versions


def _docs(root: Path, pmap: ProjectMap, names: _NameResolver) -> list[SourceItem]:
    items: list[SourceItem] = []

    def add(page: Path, base: Path) -> None:
        for line, heading, body in doc_sections(read_doc(page)):
            text = _prose(body)
            if text:
                items.append(SourceItem(
                    id=f"doc:{page.relative_to(base).as_posix()}#L{line}", kind="doc",
                    title=" > ".join(heading), text=_cut(text), pointer=f"{page.relative_to(root).as_posix()}:{line}",
                    objects=names.mentions(body)))

    docs = next((d for d in (root / "docs", root / "doc") if d.is_dir()), None)
    for page in sorted(p for p in docs.rglob("*") if p.suffix in (".md", ".rst")) if docs else []:
        if f"{page.stem.lower()}.md" not in SKIP_DOC_PAGES:
            add(page, docs)
    if sum(len(i.text) for i in items) < LITTLE_DOCS:      # a small project explains itself in its README
        readme = next((p for n in ("README.md", "README.rst", "README.txt", "README") if (p := root / n).exists()),
                      None)
        if readme:
            add(readme, root)
    return items


def _changelog(root: Path, names: _NameResolver) -> list[SourceItem]:
    path = next((p for n in ("CHANGES", "CHANGELOG", "HISTORY", "NEWS") for end in (".md", ".rst", ".txt", "")
                 if (p := root / f"{n}{end}").is_file()), None)
    if path is None:
        return []
    items: list[SourceItem] = []
    seen: Counter[str] = Counter()               # the same version twice in one file: keep counting, ids stay unique
    for version, released, entries in parse_changelog(read_doc(path)):
        for line, text in entries:
            seen[version] += 1
            i = seen[version]
            when = {"": "", "unreleased": " (not released yet)"}.get(released, f" (released {released})")
            title = f"Version {version}{when}"
            items.append(SourceItem(id=f"changelog:{version}#{i}", kind="changelog", title=title,
                                    text=_cut(text), pointer=f"{path.name}:{line}", objects=names.mentions(text)))
    return items


def _docstrings(pmap: ProjectMap, names: _NameResolver) -> list[SourceItem]:
    items: list[SourceItem] = []
    for m in pmap.modules:
        if not m.public:
            continue
        if m.docstring:
            items.append(SourceItem(id=f"docstring:{m.id}", kind="docstring", title=f"module {m.id}",
                                    text=_cut(_plain(m.docstring)), pointer=f"{m.path}:1", objects=[m.id]))
        for obj, kind in [(c, "class") for c in m.classes] + [(f, f.kind) for f in m.functions]:
            if not obj.public or not obj.docstring or "@L" in obj.id:
                continue
            mentioned = set(names.mentions(obj.docstring)) | {obj.id}
            items.append(SourceItem(id=f"docstring:{obj.id}", kind="docstring", title=f"{kind} {obj.id}",
                                    text=_cut(_plain(obj.docstring)), pointer=f"{m.path}:{obj.lineno}",
                                    objects=sorted(mentioned)))
    return items


def _humanize(test_name: str) -> str:
    """'TestGroup::test_multiple_default_help' -> 'TestGroup: multiple default help'."""
    parts = test_name.split("::")
    words = re.sub(r"^test_?", "", parts[-1]).replace("_", " ").strip() or parts[-1]
    return (f"{parts[0]}: " if len(parts) > 1 else "") + words


def _tests(pmap: ProjectMap) -> list[SourceItem]:
    return [SourceItem(id=f"test:{t.id}", kind="test", title=_humanize(t.name), text=_cut(_plain(t.doc)),
                       pointer=f"{t.file}:{t.lineno}", objects=list(t.uses))
            for t in pmap.tests()]


def _undescribed(root: Path, pmap: ProjectMap, items: list[SourceItem]) -> list[SourceItem]:
    """The code itself, for every public function or class that no document, docstring or test talks about.
    Without this the Reader never hears of it, and its feature looks missing."""
    known = {o for i in items for o in i.objects}
    out: list[SourceItem] = []
    for m in pmap.modules:
        lines = read_text(root / m.path).splitlines()
        if not m.classes and not m.functions and any(ln.strip() for ln in lines) and not m.path.endswith("__init__.py"):
            out.append(SourceItem(id=f"code:{m.id}", kind="code", title=f"script {m.id}", pointer=f"{m.path}:1",
                                  text="\n".join(lines)[:2 * CODE_TEXT], objects=[m.id]))
        out += [SourceItem(id=f"code:{o.id}", kind="code", title=f"code of {o.id}", pointer=f"{m.path}:{o.lineno}",
                           text="\n".join(lines[o.lineno - 1:o.end_lineno])[:CODE_TEXT], objects=[o.id])
                for o in [*m.classes, *m.functions]
                if o.public and o.id not in known and "@L" not in o.id and not o.qualname.endswith("__")]
    return out


def collect(root: str | Path, pmap: ProjectMap) -> RequirementSources:
    """All requirement sources of a checkout (root) whose map is pmap."""
    root = Path(root)
    names = _NameResolver(pmap)
    items = _docs(root, pmap, names) + _changelog(root, names) + _docstrings(pmap, names) + _tests(pmap)
    if pmap.all_code:
        items += _undescribed(root, pmap, items)
    dupes = sorted(i for i, n in Counter(item.id for item in items).items() if n > 1)
    if dupes:  # ids are what the Reader cites, so they must be unique
        raise ValueError(f"duplicate source ids: {dupes[:5]}")
    return RequirementSources(project=pmap.project, commit=pmap.commit, items=items)


def check_citations(sources: RequirementSources, cited: list[str]) -> list[str]:
    """Problems with ids an agent cites (empty list = every id exists)."""
    known = sources.by_id()
    return [f"cites a source that does not exist: {c}" for c in cited if c not in known]
