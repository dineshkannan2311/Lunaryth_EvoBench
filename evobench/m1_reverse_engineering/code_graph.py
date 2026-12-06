"""Code graph: ONE queryable map of the project, used by the agents AND drawn for people (plain code, no AI).

Before (2 Dec) the scan facts lived in project-map.json and the Mermaid files were pictures only: nothing read
them. M3 gave a developer the whole files of the modules the idea guessed, so code in other files that the feature
must touch was missing (e.g. decorators.option creates Option: "search text appears 0 times in decorators.py").

Nodes: modules, classes, functions/methods (ids as in the scanner: "click.core", "click.core:Option",
"click.core:Option.__init__"). Edges:
  contains   module -> class/function, class -> method
  imports    module -> module                (from the scanner's import edges)
  calls      function -> function            (f(), mod.f(), self.m(), cls.m(), super().m())
  creates    function -> class               (Class(...))
  inherits   class -> class                  (project base classes only)
  uses       function -> class/function      (named but not called right there, e.g. `cls = Option`)
  refers     function -> class/function      (through a list, table or attribute: named_code.py); also
             module -> function              (the file itself runs it: `main()` at the end of a script)
  runs       function -> function            (seen while the project's tests ran, not found in the text: calls_map.py)
Each function node also carries `tests`: how many of the project's tests run it (coverage map, when available).

Built once per commit and saved as code-graph.json next to project-map.json (build takes about a second).
Queries: callers / callees / creators / related(), and context_plan() which chooses what a builder sees.
mermaid_focus() draws the neighbourhood of a task from the same graph.
"""

from __future__ import annotations

import ast
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from evobench.m1_reverse_engineering import calls_map, named_code
from evobench.m1_reverse_engineering.scanner import ProjectMap, _defs, _relative, module_tree
from evobench.shared.textio import read_text, write_text

GRAPH_VERSION = "7"
EdgeKind = Literal["contains", "imports", "calls", "creates", "inherits", "uses", "refers", "runs"]


class Node(BaseModel):
    id: str
    kind: Literal["module", "class", "function"]
    module: str
    path: str
    lineno: int = 1
    end_lineno: int = 1
    public: bool = True
    tests: int = 0


class Edge(BaseModel):
    source: str
    target: str
    kind: EdgeKind
    seen: bool = False      # this link really happened while the project's tests ran


class CodeGraph(BaseModel):
    version: str = GRAPH_VERSION
    project: str
    commit: str
    package: str = ""
    public_api: dict[str, str] = Field(default_factory=dict)   # exported name -> id, e.g. "Option" -> click.core:Option
    nodes: list[Node] = Field(default_factory=list)
    edges: list[Edge] = Field(default_factory=list)

    def model_post_init(self, _ctx) -> None:
        self._by_id = {n.id: n for n in self.nodes}
        self._out: dict[tuple[str, str], list[str]] = defaultdict(list)
        self._in: dict[tuple[str, str], list[str]] = defaultdict(list)
        for e in self.edges:
            self._out[(e.source, e.kind)].append(e.target)
            self._in[(e.target, e.kind)].append(e.source)

    # ------------------------------------------------------------ queries
    def node(self, node_id: str) -> Node | None:
        return self._by_id.get(node_id)

    def out(self, node_id: str, kind: str) -> list[str]:
        return self._out.get((node_id, kind), [])

    def into(self, node_id: str, kind: str) -> list[str]:
        return self._in.get((node_id, kind), [])

    def callers(self, node_id: str) -> list[str]:
        return sorted(set(self.into(node_id, "calls")))

    def callees(self, node_id: str) -> list[str]:
        return sorted(set(self.out(node_id, "calls")))

    def creators(self, class_id: str) -> list[str]:
        """Functions that make objects of the class, directly (Class(...)) or through a name (cls = Class)."""
        return sorted(set(self.into(class_id, "creates")) | set(self.into(class_id, "uses")))

    def members(self, class_id: str) -> list[str]:
        return self.out(class_id, "contains")

    def impact(self, node_id: str, depth: int = 2) -> dict[str, int]:
        """What else can break when this code changes: every function / class that depends on it, directly (1) or
        through others (up to `depth` steps). Found by walking the links backwards; no AI."""
        seen = {node_id: 0}
        edge = [node_id]
        for step in range(1, depth + 1):
            found: list[str] = []
            for x in edge:
                n = self.node(x)
                targets = [x] + ([m for m in self.members(x)] if n and n.kind == "class" and step == 1 else [])
                for t in targets:
                    for kind in ("calls", "creates", "uses", "refers", "runs", "inherits"):
                        found += [s for s in self.into(t, kind) if s not in seen and not s.startswith(node_id + ".")]
                    if t.endswith(".__init__"):     # making an object runs __init__
                        found += [s for s in self.creators(t.removesuffix(".__init__")) if s not in seen]
            edge = list(dict.fromkeys(found))
            seen.update({x: step for x in edge})
        seen.pop(node_id)
        return seen


# ---------------------------------------------------------------- building

def _aliases(tree: ast.Module, module_id: str, is_package: bool, known: set[str],
             reexports: dict[str, str]) -> dict[str, str]:
    """Local name -> project id, from the module's own definitions and its imports of project code."""
    names: dict[str, str] = {}
    tops = {k.split(":")[0].split(".")[0] for k in known}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names[node.name] = f"{module_id}:{node.name}"
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            mod = _relative(node, module_id, is_package)     # also: from .core import Option / from . import types
            if mod.split(".")[0] not in tops:
                continue
            for a in node.names:
                local = a.asname or a.name
                if f"{mod}.{a.name}" in known:              # a submodule: from . import types
                    names[local] = f"{mod}.{a.name}"
                elif f"{mod}:{a.name}" in known:
                    names[local] = f"{mod}:{a.name}"
                elif reexports.get(f"{mod}:{a.name}") in known:
                    names[local] = reexports[f"{mod}:{a.name}"]
        elif isinstance(node, ast.Import):
            for a in node.names:
                if a.name in known:
                    names[a.asname or a.name] = a.name
    return names


def _class_of(value: ast.AST | None, aliases: dict[str, str], known: set[str]) -> str | None:
    """The project class an expression or type hint means: Option(...), "Option", Option | None, t.Optional[X]."""
    if isinstance(value, ast.Call):
        value = value.func
    if isinstance(value, ast.Constant) and isinstance(value.value, str):
        try:
            value = ast.parse(value.value, mode="eval").body
        except SyntaxError:
            return None
    if isinstance(value, ast.BinOp):
        return _class_of(value.left, aliases, known) or _class_of(value.right, aliases, known)
    if isinstance(value, ast.Subscript) and ast.unparse(value.value).split(".")[-1] == "Optional":
        value = value.slice
    name = ast.unparse(value) if isinstance(value, (ast.Name, ast.Attribute)) else ""
    head, _, rest = name.partition(".")
    found = aliases.get(name) or (f"{aliases[head]}:{rest}" if rest and head in aliases else "")
    local = found.split(":", 1)[1] if ":" in found else ""
    return found if found in known and local[:1].isupper() and "." not in local else None


def _types_in(fn: ast.AST, aliases: dict[str, str], known: set[str]) -> dict[str, str]:
    """Variable -> project class, when the code says so: `x = Option()`, `x: Option`, `self.x = Option()`."""
    out: dict[str, str] = {}
    for node in ast.walk(fn):
        pairs: list[tuple[ast.AST, ast.AST | None]] = []
        if isinstance(node, ast.arg):
            if c := _class_of(node.annotation, aliases, known):
                out[node.arg] = c
        elif isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
            pairs = [(t, node.value) for t in node.targets]
        elif isinstance(node, ast.AnnAssign):
            pairs = [(node.target, node.annotation)]
        elif isinstance(node, (ast.With, ast.AsyncWith)):
            pairs = [(i.optional_vars, i.context_expr) for i in node.items if i.optional_vars]
        for target, value in pairs:
            if isinstance(target, (ast.Name, ast.Attribute)) and (c := _class_of(value, aliases, known)):
                out[ast.unparse(target)] = c
    return out


def _calls_in(fn: ast.AST, aliases: dict[str, str], cls_id: str | None, bases: list[str],
              known: set[str], types: dict[str, str], parents: dict[str, list[str]]
              ) -> tuple[set[str], set[str], set[str]]:
    calls, creates, uses = set(), set(), set()
    types = types | _types_in(fn, aliases, known)
    own = named_code.local_names(fn)         # an input called `save` is not the project function `save`
    aliases = {k: v for k, v in aliases.items() if k not in own}
    called = {id(n.func) for n in ast.walk(fn) if isinstance(n, ast.Call)}
    for node in ast.walk(fn):  # names of project code that are not called right there: `cls = Option`
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load) and id(node) not in called \
                and node.id in aliases and ":" in aliases[node.id] and aliases[node.id] in known:
            uses.add(aliases[node.id])

    def resolve(target: str) -> None:
        if target not in known:
            return
        if ":" in target and target.split(":", 1)[1][:1].isupper() and "." not in target.split(":", 1)[1]:
            creates.add(target)                                    # Class(...)
        else:
            calls.add(target)

    for node in ast.walk(fn):
        if not isinstance(node, ast.Call):
            continue
        f = node.func
        if isinstance(f, ast.Name) and f.id in aliases:
            resolve(aliases[f.id])
        elif isinstance(f, ast.Attribute):
            v = f.value
            if isinstance(v, ast.Name) and v.id in aliases and ":" not in aliases[v.id]:
                resolve(f"{aliases[v.id]}:{f.attr}")               # types.convert_type(...)
            elif isinstance(v, ast.Name) and v.id in aliases:
                resolve(f"{aliases[v.id]}.{f.attr}")               # Context.invoke / Option.x
            elif isinstance(v, ast.Name) and v.id in ("self", "cls") and cls_id:
                for owner in [cls_id, *bases]:
                    if f"{owner}.{f.attr}" in known:
                        calls.add(f"{owner}.{f.attr}")
                        break
            elif isinstance(v, (ast.Name, ast.Attribute)) and ast.unparse(v) in types:   # x = Option(); x.check()
                todo, seen = [types[ast.unparse(v)]], set()
                while todo:
                    owner = todo.pop(0)
                    if f"{owner}.{f.attr}" in known:
                        calls.add(f"{owner}.{f.attr}")
                        break
                    seen.add(owner)
                    todo += [p for p in parents.get(owner, []) if p not in seen]
            elif isinstance(v, ast.Attribute) and ast.unparse(v) in aliases:             # import a.b; a.b.run()
                resolve(f"{aliases[ast.unparse(v)]}:{f.attr}")
            elif (isinstance(v, ast.Call) and isinstance(v.func, ast.Name) and v.func.id == "super"):
                for owner in bases:
                    if f"{owner}.{f.attr}" in known:
                        calls.add(f"{owner}.{f.attr}")
                        break
    return calls, creates, uses - creates - calls


def build(pmap: ProjectMap, root: Path, tests_map: dict[str, list[str]] | None = None,
          real_calls: list | None = None) -> CodeGraph:
    nodes: list[Node] = []
    edges: list[Edge] = []
    tests_map = tests_map or {}
    known: set[str] = set()
    for m in pmap.modules:
        known.add(m.id)
        known.update(c.id for c in m.classes)
        known.update(f.id for f in m.functions)

    for m in pmap.modules:
        nodes.append(Node(id=m.id, kind="module", module=m.id, path=m.path, lineno=1, end_lineno=m.lines,
                          public=m.public))
        for e in m.import_edges:
            if e.kind != "types-only" and e.target in known:
                edges.append(Edge(source=m.id, target=e.target, kind="imports"))
        for c in m.classes:
            nodes.append(Node(id=c.id, kind="class", module=m.id, path=m.path, lineno=c.lineno,
                              end_lineno=c.end_lineno, public=c.public))
            edges.append(Edge(source=m.id if "." not in c.qualname else c.id.rsplit(".", 1)[0],
                              target=c.id, kind="contains"))
        for f in m.functions:
            nodes.append(Node(id=f.id, kind="function", module=m.id, path=m.path, lineno=f.lineno,
                              end_lineno=f.end_lineno, public=f.public, tests=len(tests_map.get(f.id, []))))
            owner = f.id.rsplit(".", 1)[0] if "." in f.qualname else m.id
            edges.append(Edge(source=owner if owner in known else m.id, target=f.id, kind="contains"))

    parents: dict[str, list[str]] = {}          # class -> its project base classes, over all modules
    read: list = []
    for m in pmap.modules:
        if not (root / m.path).exists():
            continue
        tree = module_tree(pmap, root, m)
        aliases = _aliases(tree, m.id, m.path.endswith("__init__.py"), known, pmap.reexports)
        class_bases: dict[str, list[str]] = {}
        for c in m.classes:
            resolved = []
            for b in c.bases:
                head, _, rest = b.partition(".")
                cand = aliases.get(b) or (f"{aliases[head]}:{rest}" if head in aliases and rest else "")
                if cand in known:
                    resolved.append(cand)
                    edges.append(Edge(source=c.id, target=cand, kind="inherits"))
            class_bases[c.id] = resolved
        parents.update(class_bases)
        read.append((m, tree, aliases, class_bases))

    for m, tree, aliases, class_bases in read:
        def visit(body, prefix: str, cls_id: str | None, m=m, aliases=aliases, class_bases=class_bases):
            own = {k: v for k, v in _types_in(ast.Module(body, []), aliases, known).items() if k.startswith("self.")} \
                if cls_id else {}
            for node in _defs(body):
                if isinstance(node, ast.ClassDef):
                    cid = f"{m.id}:{prefix}{node.name}"
                    visit(node.body, f"{prefix}{node.name}.", cid if cid in known else cls_id)
                elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    fid = f"{m.id}:{prefix}{node.name}"
                    if fid not in known:
                        continue
                    calls, creates, uses = _calls_in(node, aliases, cls_id, class_bases.get(cls_id or "", []),
                                                     known, own, parents)
                    edges.extend(Edge(source=fid, target=t, kind="calls") for t in sorted(calls) if t != fid)
                    edges.extend(Edge(source=fid, target=t, kind="creates") for t in sorted(creates))
                    edges.extend(Edge(source=fid, target=t, kind="uses") for t in sorted(uses) if t != fid)

        visit(tree.body, "", None)

    linked = {(e.source, e.target) for e in edges}
    refers = named_code.add_links(
        named_code.Named(known, parents), [(m, tree) for m, tree, *_ in read], _defs, known,
        lambda m, tree, names: _aliases(tree, m.id, m.path.endswith("__init__.py"), names, pmap.reexports))
    edges += [Edge(source=s, target=t, kind="refers") for s, ts in refers.items() for t in sorted(ts)
              if (s, t) not in linked or ":" not in s]
    linked = {(e.source, e.target) for e in edges if e.kind != "contains"}
    real = calls_map.links(real_calls or [], nodes)
    for e in edges:
        e.seen = e.kind in ("calls", "creates", "uses", "refers") and (
            (e.source, e.target) in real or (e.source, e.target + ".__init__") in real)
    edges += [Edge(source=s, target=t, kind="runs", seen=True) for s, t in sorted(real)
              if (s, t) not in linked and (s, t.removesuffix(".__init__")) not in linked]
    unique = list({(e.source, e.target, e.kind): e for e in edges}.values())
    return CodeGraph(project=pmap.project, commit=pmap.commit, package=pmap.package, public_api=pmap.public_api,
                     nodes=nodes, edges=unique)


def graph_path(pmap: ProjectMap, cache_dir: Path) -> Path:
    return Path(cache_dir) / "understand" / f"{pmap.project}-{pmap.commit[:12]}" / "code-graph.json"


def load_tests_map(target, cache_dir: Path) -> dict[str, list[str]]:
    """Function id -> the existing tests that run it (measured by `scan`); empty when it was never measured."""
    path = next(iter(sorted(Path(cache_dir).glob(
        f"coverage-tests-{target.name}-{target.base_commit[:12]}*.json"))), None)
    return json.loads(read_text(path)) if path else {}


def load_or_build(target, cache_dir: Path | None = None, refresh: bool = False) -> CodeGraph:
    """The saved graph of the target's base commit; built (about a second) and saved the first time."""
    from evobench.m1_reverse_engineering import project_map
    from evobench.m1_reverse_engineering.scanner import scan_target
    from evobench.m1_reverse_engineering.source import checkout
    from evobench.shared.config import CACHE_DIR

    cache_dir = Path(cache_dir or CACHE_DIR)
    pmap = scan_target(target)
    path = graph_path(pmap, cache_dir)
    if path.exists() and not refresh:
        g = CodeGraph.model_validate_json(read_text(path))
        if g.version == GRAPH_VERSION and g.commit == pmap.commit:
            return g
    saved = project_map.out_dir(pmap, cache_dir) / "project-map.json"
    if saved.exists():
        pmap = project_map.load(saved)
    g = build(pmap, checkout(target, target.base_commit), load_tests_map(target, cache_dir),
              calls_map.load(target, cache_dir))
    write_text(path, g.model_dump_json())
    return g


# ---------------------------------------------------------------- queries for the factory

def _dotted(package: str) -> re.Pattern:
    return re.compile(rf"`([A-Za-z_][\w.]*)(?:\(\))?`|\b({re.escape(package)}\.[A-Za-z_][\w.]*)")


_FENCE = re.compile(r"```.*?```", re.S)
COMMON_FANIN = 10   # a node used by more places than this is everyday plumbing (echo, command): never expanded


def seeds_from_text(graph: CodeGraph, text: str) -> list[str]:
    """Project ids named in a task text: `click.Option`, `Option.prompt`, `CliRunner.invoke`, `click.prompt`.
    Code examples are left out: they name everyday helpers (click.echo, @click.command) in every task."""
    public_api, package = graph.public_api, graph.package
    text = _FENCE.sub(" ", text)
    by_qual: dict[str, list[str]] = defaultdict(list)
    for n in graph.nodes:
        if n.kind != "module":
            by_qual[n.id.split(":", 1)[1]].append(n.id)
    found: list[str] = []
    for m in _dotted(package).finditer(text):
        name = (m.group(1) or m.group(2) or "").removeprefix(f"{package}.")
        head, _, rest = name.partition(".")
        cands = []
        if head in public_api:
            base = public_api[head]
            cands.append(f"{base}.{rest}" if rest else base)
        cands += by_qual.get(name, [])
        for c in cands:
            if graph.node(c) and c not in found:
                found.append(c)
    return found


class ContextPlan(BaseModel):
    seeds: list[str]
    full_modules: list[str]                 # whole files to show
    excerpts: list[str]                     # node ids shown as exact text from other files
    code_map: str                           # short text: who calls / creates / tests what


def context_plan(graph: CodeGraph, seeds: list[str], idea_modules: list[str], package: str,
                 max_excerpts: int = 10, max_full: int = 3) -> ContextPlan:
    """What a builder needs to see for a feature that touches `seeds`:
    the modules of the seeds (and the idea's modules) in full, plus the exact text of connected code elsewhere:
    who creates a seed class, who calls a seed function, what a seed calls, and the methods of base classes."""
    seed_nodes = [graph.node(s) for s in seeds if graph.node(s)]

    def fanin(n: Node) -> int:
        target = n.id + ".__init__" if n.kind == "class" else n.id
        return len(set(graph.callers(target)) | set(graph.creators(n.id) if n.kind == "class" else []))

    specific = [n for n in seed_nodes if fanin(n) <= COMMON_FANIN]
    weight: dict[str, int] = defaultdict(int)
    for m in list(idea_modules):
        weight[m] += 3
    for n in specific:
        weight[n.module] += 2
    full = [m for m, _ in sorted(weight.items(), key=lambda kv: (-kv[1], kv[0])) if graph.node(m)][:max_full]

    related: dict[str, int] = defaultdict(int)
    for s in specific:
        targets = [s.id] + ([s.id + ".__init__"] if s.kind == "class" else [])
        for t in targets:
            for c in graph.creators(t) + graph.callers(t):
                related[c] += 3
            for c in graph.callees(t):
                related[c] += 1
        if s.kind == "class":
            for base in graph.out(s.id, "inherits"):
                related[base + ".__init__"] += 1
    excerpts = [nid for nid, _ in sorted(related.items(), key=lambda kv: (-kv[1], kv[0]))
                if graph.node(nid) and graph.node(nid).module not in full and graph.node(nid).kind != "module"]
    excerpts = excerpts[:max_excerpts]

    lines = []
    for s in seed_nodes[:12]:
        parts = [f"- `{s.id}` ({s.kind}, {s.path}:{s.lineno})"]
        target = s.id + ".__init__" if s.kind == "class" else s.id
        if s.kind == "class" and graph.creators(s.id):
            parts.append(f"created by: {', '.join(graph.creators(s.id)[:6])}")
        if graph.callers(target):
            parts.append(f"called by: {', '.join(graph.callers(target)[:6])}")
        if graph.callees(target):
            parts.append(f"calls: {', '.join(graph.callees(target)[:6])}")
        tn = graph.node(target)
        if tn and tn.tests:
            parts.append(f"run by {tn.tests} existing tests (they must keep passing)")
        lines.append("; ".join(parts))
    return ContextPlan(seeds=[n.id for n in seed_nodes], full_modules=full, excerpts=excerpts,
                       code_map="\n".join(lines))


def excerpt_text(repo: Path, graph: CodeGraph, node_id: str, max_lines: int = 120) -> str:
    n = graph.node(node_id)
    lines = read_text(repo / n.path).splitlines()
    end = min(n.end_lineno, n.lineno - 1 + max_lines)
    return "\n".join(lines[n.lineno - 1:end])


def mermaid_focus(graph: CodeGraph, plan: ContextPlan) -> str:
    """The task's neighbourhood, drawn from the same graph (for people: proof sheet, deck)."""
    def nid(x: str) -> str:
        return "n_" + re.sub(r"\W", "_", x)

    shown = list(dict.fromkeys(plan.seeds + plan.excerpts))
    out = ["flowchart LR"]
    for x in shown:
        n = graph.node(x)
        label = x.split(":", 1)[-1] + f"<br/><i>{n.module}</i>" + (f"<br/>{n.tests} tests" if n.tests else "")
        out.append(f'  {nid(x)}["{label}"]' + (":::seed" if x in plan.seeds else ""))
    keep = set(shown) | {s + ".__init__" for s in plan.seeds}
    for e in graph.edges:
        if e.kind in ("calls", "creates") and e.source in keep and e.target in keep:
            src = e.source if e.source in shown else e.source.rsplit(".", 1)[0]
            dst = e.target if e.target in shown else e.target.rsplit(".", 1)[0]
            if src in shown and dst in shown and src != dst:
                out.append(f"  {nid(src)} -->|{e.kind}| {nid(dst)}")
    out.append("  classDef seed fill:#fff4cc,stroke:#b38f00")
    return "\n".join(dict.fromkeys(out)) + "\n"


# ---------------------------------------------------------------- big files: outline + focus (3 Dec)

BIG_LINES = 1200          # a module longer than this is shown as outline + focus, not in full
FOCUS_MAX_LINES = 1100    # one focus definition is shown whole up to this many lines
FOCUS_BUDGET = 2600       # all focus lines of one module together


def focus_in_module(graph: CodeGraph, module: str, seeds: list[str], limit: int = 12) -> list[str]:
    """Definitions of `module` a builder must see whole: the seeds in it, then the code in the same file that
    creates, calls or is called by a seed (most connected first)."""
    in_mod = [s for s in seeds if (n := graph.node(s)) and n.module == module and n.kind != "module"]
    score: dict[str, int] = defaultdict(int)
    for s in seeds:
        n = graph.node(s)
        if n is None:
            continue
        targets = [s] + ([s + ".__init__"] if n.kind == "class" else [])
        for t in targets:
            for c in graph.callers(t) + (graph.creators(s) if n.kind == "class" else []):
                score[c] += 2
            for c in graph.callees(t):
                score[c] += 1
    near = [nid for nid, _ in sorted(score.items(), key=lambda kv: (-kv[1], kv[0]))
            if (m := graph.node(nid)) and m.module == module and m.kind != "module"]
    out = list(dict.fromkeys(in_mod + near))
    # a method inside a focus class is already shown with its class
    classes = [x for x in out if graph.node(x).kind == "class"]
    out = [x for x in out if not any(x.startswith(c + ".") for c in classes)]
    return out[:limit]


def module_view(repo: Path, graph: CodeGraph, module: str, focus: list[str]) -> str:
    """Outline of a big module (every class / def line, with its line number) plus the exact text of the focus
    definitions. Edits on the focus text apply exactly; other code can be changed by "symbol" name."""
    nodes = sorted((n for n in graph.nodes if n.module == module and n.kind != "module"), key=lambda n: n.lineno)
    if not nodes:
        return ""
    lines = read_text(repo / nodes[0].path).splitlines()
    outline = []
    for n in nodes:
        head = lines[n.lineno - 1].rstrip() if n.lineno - 1 < len(lines) else n.id
        outline.append(f"{n.lineno:5}| {head}")
    parts = ["Outline (every class and def; line numbers of the original file):\n```\n" + "\n".join(outline)
             + "\n```"]
    used = 0
    for nid in focus:
        n = graph.node(nid)
        if n is None:
            continue
        size = n.end_lineno - n.lineno + 1
        if size > FOCUS_MAX_LINES or used + size > FOCUS_BUDGET:
            continue
        start = n.lineno
        while start > 1 and lines[start - 2].lstrip().startswith("@"):   # decorators belong to the definition
            start -= 1
        parts.append(f"Exact text of `{nid}` (lines {start}-{n.end_lineno}):\n```python\n"
                     + "\n".join(lines[start - 1:n.end_lineno]) + "\n```")
        used += size
    return "\n\n".join(parts)
