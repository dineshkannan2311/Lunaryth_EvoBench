"""Builds, saves and summarises the "understand the project" results (station 2, plain-code part).

  build()           source checkout -> static scan -> (optional) coverage in Docker
  save()            writes everything to .cache/understand/<name>-<commit12>/ :
                      project-map.json          full map, for code
                      project-map.md            short summary, for the Reader/Analyst agents
                      modules.mmd               Mermaid diagram of every module and real link
                      requirement-sources.json  what the project already promises (docs, changelog, ...)
                      components.mmd            Mermaid overview of the big parts (once a grouping exists)
  feature_areas()   one row per module: size, tests, coverage, and public functions never run by tests
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from evobench.shared.config import CACHE_DIR
from evobench.m1_reverse_engineering import architecture
from evobench.m1_reverse_engineering.req_sources import RequirementSources
from evobench.m1_reverse_engineering.scanner import ProjectMap, scan_target
from evobench.shared.target import Target
from evobench.shared.textio import read_text, write_text


def build(target: Target, *, with_coverage: bool = True, refresh: bool = False) -> ProjectMap:
    pmap = scan_target(target)
    if with_coverage:
        from evobench.m1_reverse_engineering import calls_map
        from evobench.m1_reverse_engineering.coverage_map import measure

        pmap.coverage = measure(target, pmap, refresh=refresh)
        if target.local_path and (why := calls_map.record(target, refresh=refresh)):
            print(f"NOTE: real calls were not recorded, so the graph uses the code text only: {why}")
    return pmap


def out_dir(pmap: ProjectMap, cache_dir: str | Path = CACHE_DIR) -> Path:
    return Path(cache_dir) / "understand" / f"{pmap.project}-{pmap.commit[:12]}"


def _diagram(text: str, name: str) -> str:
    problems = architecture.check_mermaid(text)
    if problems:  # never write a diagram that breaks
        raise ValueError(f"{name} failed the diagram check:\n  " + "\n  ".join(problems))
    return text


def save(pmap: ProjectMap, sources: RequirementSources | None = None,
         components: list[architecture.Component] | None = None,
         cache_dir: str | Path = CACHE_DIR) -> dict[str, Path]:
    """Writes the results; returns {file name: path}. Diagrams are checked before they are written."""
    folder = out_dir(pmap, cache_dir)
    folder.mkdir(parents=True, exist_ok=True)
    files = {
        "project-map.json": pmap.model_dump_json(indent=1),
        "project-map.md": render_markdown(pmap),
        "modules.mmd": _diagram(architecture.mermaid_modules(pmap), "modules.mmd"),
    }
    if sources is not None:
        files["requirement-sources.json"] = sources.model_dump_json(indent=1)
    if components is not None:
        files["components.mmd"] = _diagram(architecture.mermaid_components(pmap, components), "components.mmd")
    written: dict[str, Path] = {}
    for name, text in files.items():
        write_text(folder / name, text)
        written[name] = folder / name
    return written


def load(path: str | Path) -> ProjectMap:
    return ProjectMap.model_validate_json(read_text(path))


@dataclass
class Area:
    module: str
    path: str
    lines: int
    public: bool
    public_classes: int
    public_functions: int
    tests_naming_it: int                     # tests that name something from this module
    line_coverage: float | None              # share of statements run by the suite (None = not measured)
    untested_public: list[str] = field(default_factory=list)  # public functions the test suite never runs


def feature_areas(pmap: ProjectMap) -> list[Area]:
    tests_by_module: dict[str, set[str]] = {}
    for t in pmap.tests():
        for used in t.uses:
            tests_by_module.setdefault(pmap.module_of(used), set()).add(t.id)
    cov = pmap.coverage
    areas: list[Area] = []
    for m in pmap.modules:
        line_cov = None
        untested: list[str] = []
        if cov is not None:
            statements = sum(cov.functions[f.id].statements for f in m.functions if f.id in cov.functions)
            covered = sum(cov.functions[f.id].covered for f in m.functions if f.id in cov.functions)
            line_cov = covered / statements if statements else None
            # "Never run" (not "no test tied to it"): code that only runs while test files load has
            # no test name attached, but it is still exercised.
            untested = [f.id for f in m.functions
                        if f.public and f.id in cov.functions and cov.functions[f.id].covered == 0
                        and cov.functions[f.id].statements > 0]
        areas.append(Area(
            module=m.id, path=m.path, lines=m.lines, public=m.public,
            public_classes=sum(c.public for c in m.classes),
            public_functions=sum(f.public for f in m.functions),
            tests_naming_it=len(tests_by_module.get(m.id, ())),
            line_coverage=line_cov, untested_public=untested,
        ))
    return areas


def _pct(x: float | None) -> str:
    return "n/a" if x is None else f"{100 * x:.0f}%"


def render_markdown(pmap: ProjectMap) -> str:
    """A compact, readable summary of the map: the Reader and Analyst agents read this."""
    fns = list(pmap.functions())
    tests = list(pmap.tests())
    total_lines = sum(m.lines for m in pmap.modules)
    out = [
        f"# Project map: {pmap.project} ({pmap.repository} @ {pmap.commit[:12]})",
        "",
        f"- Source: `{pmap.source_dir}`, {len(pmap.modules)} modules, {total_lines:,} lines; "
        f"{sum(1 for _ in pmap.classes())} classes; "
        f"{len(fns)} functions/methods ({sum(f.public for f in fns)} public).",
        f"- Tests: `{pmap.test_dir}`, {len(tests)} test functions in {len(pmap.test_files)} files "
        f"({sum(t.parametrized for t in tests)} run with several inputs).",
    ]
    cov = pmap.coverage
    if cov is not None:
        out.append(f"- Coverage ({cov.tool}): {_pct(cov.covered / cov.statements if cov.statements else None)} "
                   f"of {cov.statements:,} statements run by the suite; {cov.tests_passed:,} tests passed, "
                   f"{cov.tests_failed} failed.")
    else:
        out.append("- Coverage: not measured (run `evobench scan` with Docker running).")

    out += ["", "## Feature areas", "",
            "| Module | Lines | Public classes | Public functions | Tests naming it | Line coverage "
            "| Public functions never run by the tests |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    areas = feature_areas(pmap)
    for a in areas:
        name = a.module if a.public else f"{a.module} (private)"
        untested = str(len(a.untested_public)) if cov is not None else "n/a"
        out.append(f"| `{name}` | {a.lines:,} | {a.public_classes} | {a.public_functions} | {a.tests_naming_it} "
                   f"| {_pct(a.line_coverage)} | {untested} |")
    gaps = [fid for a in areas if a.public for fid in a.untested_public]
    if gaps:
        out += ["", "Public functions the existing tests never run (candidate areas for new work):", ""]
        out += [f"- `{fid}`" for fid in gaps]

    out += ["", "## How modules use each other", "",
            "On load = imported when the file loads; inside functions = imported only when a function runs. "
            "Imports used only for type hints are left out.", ""]
    for m in pmap.modules:
        on_load = [e.target for e in m.import_edges if e.kind == "runtime"]
        lazy = [e.target for e in m.import_edges if e.kind == "lazy"]
        if on_load or lazy:
            parts = []
            if on_load:
                parts.append("on load: " + ", ".join(f"`{t}`" for t in on_load))
            if lazy:
                parts.append("inside functions: " + ", ".join(f"`{t}`" for t in lazy))
            out.append(f"- `{m.id}` uses {'; '.join(parts)}")

    out += ["", "## Public API", "", f"`import {pmap.package}` gives these names:", ""]
    by_module: dict[str, list[str]] = {}
    for name, oid in pmap.public_api.items():
        by_module.setdefault(pmap.module_of(oid), []).append(name)
    out += [f"- `{mod}`: {', '.join(sorted(names))}" for mod, names in sorted(by_module.items())]
    if pmap.deprecated_api:
        out += ["", f"Deprecated (kept only for old code; do not build on them): {', '.join(pmap.deprecated_api)}"]

    out += ["", "## Modules"]
    for m in pmap.modules:
        if not m.public:
            continue
        out += ["", f"### `{m.id}` ({m.path}, {m.lines:,} lines)"]
        if m.doc:
            out.append(m.doc)
        if m.imports:
            out.append(f"Uses: {', '.join(f'`{i}`' for i in m.imports)}")
        out.append("")
        for c in m.classes:
            if not c.public or "@L" in c.id:  # "@L": alternate definition, shown once
                continue
            bases = f"({', '.join(c.bases)})" if c.bases else ""
            out.append(f"- class `{c.qualname}{bases}`" + (f": {c.doc}" if c.doc else ""))
            method_ids = set(c.methods)
            methods = [f.qualname.split(".")[-1] for f in m.functions if f.id in method_ids and f.public]
            if methods:
                out.append(f"  - methods: {', '.join(methods)}")
        for f in m.functions:
            if f.kind == "function" and f.public and "@L" not in f.id:
                out.append(f"- def `{f.qualname}{f.signature}`" + (f": {f.doc}" if f.doc else ""))
        consts = [c for c in m.constants if c.public and c.name.isupper()]
        if consts:
            out.append(f"- constants: {', '.join(f'`{c.name} = {c.value}`' for c in consts)}")
    private = [m.id for m in pmap.modules if not m.public]
    if private:
        out += ["", f"Private helper modules (not for users): {', '.join(f'`{p}`' for p in private)}"]
    return "\n".join(out) + "\n"
