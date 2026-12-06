"""Station 2, plain-code part: a map of the project ("which parts exist and which tests touch them").

It reads the source with Python's own parser (`ast`); nothing is imported or run. The map holds:
  - every module (file), class, function and method, with signature, docstring line and line range
  - the public API (names exported by the package's __init__.py) and deprecated names
  - every test function, and which project objects it names directly ("static" use)
Dynamic coverage (which tests really execute which lines) is added by coverage_map.py.

Object ids look like  "click.core"  (a module),  "click.core:Context"  (a class) or
"click.core:Context.invoke"  (a method), so they are stable across runs and easy to read.
"""

from __future__ import annotations

import ast
import sys
import warnings
from collections import Counter
from pathlib import Path
from typing import Literal
from collections.abc import Iterator

from pydantic import BaseModel, Field

from evobench.shared.textio import read_text

SCANNER_VERSION = "1.1"


class Function(BaseModel):
    id: str                      # "click.core:Context.invoke"
    module: str                  # "click.core"
    qualname: str                # "Context.invoke"
    kind: Literal["function", "method"]
    is_async: bool = False
    signature: str               # "(self, callback, /, *args, **kwargs) -> V"
    decorators: list[str] = Field(default_factory=list)
    doc: str = ""                # first line of the docstring
    docstring: str = ""          # the whole docstring (requirement source)
    lineno: int
    end_lineno: int
    body_lineno: int             # first line after the docstring (where real code starts)
    public: bool


class Class(BaseModel):
    id: str                      # "click.core:Context"
    module: str
    qualname: str
    bases: list[str] = Field(default_factory=list)
    doc: str = ""
    docstring: str = ""
    lineno: int
    end_lineno: int
    public: bool
    methods: list[str] = Field(default_factory=list)  # function ids


class Constant(BaseModel):
    id: str                      # "click.types:BOOL"
    module: str
    name: str
    annotation: str = ""         # "t.Final[BoolParamType]"
    value: str = ""              # "BoolParamType()" (shortened)
    lineno: int
    public: bool


ImportKind = Literal["runtime", "lazy", "types-only"]
IMPORT_STRENGTH = {"runtime": 3, "lazy": 2, "types-only": 1}


class ImportEdge(BaseModel):
    """This module uses another module of the same package."""
    target: str                  # "click.core"
    kind: ImportKind             # runtime: when the file loads; lazy: only inside a function;
                                 # types-only: only for type hints (has no effect when the program runs)
    lineno: int                  # first line where it happens (of the strongest kind)


class Module(BaseModel):
    id: str                      # "click.core"
    path: str                    # "src/click/core.py" (always "/" separators)
    lines: int
    doc: str = ""
    docstring: str = ""
    public: bool                 # False for private modules such as click._compat
    imports: list[str] = Field(default_factory=list)  # other modules of the package it imports (any kind)
    import_edges: list[ImportEdge] = Field(default_factory=list)
    classes: list[Class] = Field(default_factory=list)
    functions: list[Function] = Field(default_factory=list)  # functions and methods
    constants: list[Constant] = Field(default_factory=list)  # module-level names, e.g. BOOL = BoolParamType()


class ProjectTest(BaseModel):
    id: str                      # pytest node id without parameters: "tests/test_basic.py::test_x"
    file: str
    name: str
    lineno: int
    end_lineno: int
    parametrized: bool = False
    doc: str = ""                # the test's docstring, if it has one
    uses: list[str] = Field(default_factory=list)  # project object ids the test names directly


class ProjectTestFile(BaseModel):
    path: str
    lines: int
    uses: list[str] = Field(default_factory=list)  # ids named anywhere in the file (helpers included)
    tests: list[ProjectTest] = Field(default_factory=list)


class ProjectMap(BaseModel):
    scanner_version: str = SCANNER_VERSION
    project: str
    repository: str
    commit: str
    package: str                 # "click"
    source_dir: str              # "src/click"
    test_dir: str                # "tests"
    public_api: dict[str, str] = Field(default_factory=dict)   # exported name -> object id
    deprecated_api: list[str] = Field(default_factory=list)    # names kept only for old code
    reexports: dict[str, str] = Field(default_factory=dict)    # all_code only: "app.api:run" -> "app.api.core:run"
    skipped: list[str] = Field(default_factory=list)           # files that are not valid Python 3 (path: reason)
    all_code: bool = False                                     # every package and script, not only `package`
    modules: list[Module] = Field(default_factory=list)
    test_files: list[ProjectTestFile] = Field(default_factory=list)
    # Filled by coverage_map.attach(); None when coverage was not measured.
    coverage: CoverageSummary | None = None

    # ---- convenient views -------------------------------------------------------------
    def functions(self) -> Iterator[Function]:
        for m in self.modules:
            yield from m.functions

    def classes(self) -> Iterator[Class]:
        for m in self.modules:
            yield from m.classes

    def tests(self) -> Iterator[ProjectTest]:
        for f in self.test_files:
            yield from f.tests

    def constants(self) -> Iterator[Constant]:
        for m in self.modules:
            yield from m.constants

    def object_ids(self) -> set[str]:
        ids = {m.id for m in self.modules}
        ids |= {c.id for c in self.classes()}
        ids |= {f.id for f in self.functions()}
        ids |= {c.id for c in self.constants()}
        return ids

    def module_of(self, object_id: str) -> str:
        return object_id.split(":", 1)[0]


class FunctionCoverage(BaseModel):
    statements: int              # lines of real code in the function body
    covered: int                 # how many of them ran during the test suite
    tests: int                   # how many test functions ran at least one of its lines
    sample_tests: list[str] = Field(default_factory=list)  # the most focused of those tests


class CoverageSummary(BaseModel):
    tool: str                    # e.g. "coverage 7.18.0 + pytest-cov 7.1.0"
    tests_passed: int
    tests_failed: int
    statements: int
    covered: int
    functions: dict[str, FunctionCoverage] = Field(default_factory=dict)  # function id -> numbers


ProjectMap.model_rebuild()


# ---- scanning --------------------------------------------------------------------------

def _parse(path: Path) -> ast.Module:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # e.g. SyntaxWarning for "\d" in old test strings
        return ast.parse(read_text(path).removeprefix("\ufeff"), filename=str(path))


def _first_line(node: ast.AST) -> str:
    doc = ast.get_docstring(node, clean=True) if isinstance(
        node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) else None
    if not doc:
        return ""
    line = next((ln.strip() for ln in doc.splitlines() if ln.strip()), "")
    return line[:200]


def _full_doc(node: ast.AST) -> str:
    return (ast.get_docstring(node, clean=True) or "").strip()


_TYPE_CHECKING = {"TYPE_CHECKING", "t.TYPE_CHECKING", "typing.TYPE_CHECKING"}


def _import_sites(tree: ast.Module) -> Iterator[tuple[ast.Import | ast.ImportFrom, str]]:
    """Every import statement with its kind: runtime, lazy (inside a function) or types-only."""

    def visit(body: list, kind: str) -> Iterator[tuple[ast.Import | ast.ImportFrom, str]]:
        for stmt in body:
            if isinstance(stmt, (ast.Import, ast.ImportFrom)):
                yield stmt, kind
            elif isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
                yield from visit(stmt.body, "types-only" if kind == "types-only" else "lazy")
            elif isinstance(stmt, ast.If) and ast.unparse(stmt.test) in _TYPE_CHECKING:
                yield from visit(stmt.body, "types-only")
                yield from visit(stmt.orelse, kind)
            else:  # class bodies, if/try/with/for/while/match blocks keep the current kind
                for field in ("body", "orelse", "finalbody"):
                    yield from visit(getattr(stmt, field, None) or [], kind)
                for handler in getattr(stmt, "handlers", None) or []:
                    yield from visit(handler.body, kind)
                for case in getattr(stmt, "cases", None) or []:
                    yield from visit(case.body, kind)

    yield from visit(tree.body, "runtime")


def _is_public(name: str) -> bool:
    return not name.startswith("_") or (name.startswith("__") and name.endswith("__"))


def _body_start(node: ast.FunctionDef | ast.AsyncFunctionDef) -> int:
    body = node.body
    has_doc = (body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant)
               and isinstance(body[0].value.value, str))
    if has_doc and len(body) > 1:
        return body[1].lineno
    return body[0].lineno


def _signature(node: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    sig = f"({ast.unparse(node.args)})"
    if node.returns is not None:
        sig += f" -> {ast.unparse(node.returns)}"
    return sig


def _defs(body: list[ast.stmt]) -> Iterator[ast.stmt]:
    """Definitions at this level, also inside module-level if/try/with blocks (platform branches)."""
    for stmt in body:
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            yield stmt
        elif isinstance(stmt, ast.If):
            yield from _defs(stmt.body)
            yield from _defs(stmt.orelse)
        elif isinstance(stmt, ast.Try) or (hasattr(ast, "TryStar") and isinstance(stmt, ast.TryStar)):
            yield from _defs(stmt.body)
            for h in stmt.handlers:
                yield from _defs(h.body)
            yield from _defs(stmt.orelse)
            yield from _defs(stmt.finalbody)
        elif isinstance(stmt, (ast.With, ast.AsyncWith)):
            yield from _defs(stmt.body)


def _assigns(body: list[ast.stmt]) -> Iterator[ast.Assign | ast.AnnAssign]:
    """Module-level assignments, also inside if/try blocks (like _defs, but for values)."""
    for stmt in body:
        if isinstance(stmt, (ast.Assign, ast.AnnAssign)):
            yield stmt
        elif isinstance(stmt, ast.If):
            yield from _assigns(stmt.body)
            yield from _assigns(stmt.orelse)
        elif isinstance(stmt, ast.Try) or (hasattr(ast, "TryStar") and isinstance(stmt, ast.TryStar)):
            yield from _assigns(stmt.body)
            for h in stmt.handlers:
                yield from _assigns(h.body)
            yield from _assigns(stmt.orelse)
            yield from _assigns(stmt.finalbody)


def _is_overload(node: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    return any(ast.unparse(d).split(".")[-1] == "overload" for d in node.decorator_list)


class _ModuleScanner:
    def __init__(self, module_id: str, rel_path: str, tree: ast.Module, lines: int, tops: set[str]):
        self.module = Module(id=module_id, path=rel_path, lines=lines, doc=_first_line(tree),
                             docstring=_full_doc(tree), public=all(_is_public(p) for p in module_id.split(".")[1:]))
        self.tops = tops                 # first names of the project's own modules: {"click"}
        self.seen: Counter[str] = Counter()
        self.tree = tree

    def _unique(self, base: str, lineno: int) -> str:
        self.seen[base] += 1
        return base if self.seen[base] == 1 else f"{base}@L{lineno}"  # e.g. a property setter

    def scan(self) -> Module:
        self._scan_body(self.tree.body, prefix="", in_class=None, public=True)
        self._scan_constants()
        edges = self._internal_imports()
        self.module.imports = sorted(edges)
        self.module.import_edges = [ImportEdge(target=t, kind=k, lineno=ln) for t, (k, ln) in sorted(edges.items())]
        return self.module

    def _scan_constants(self) -> None:
        for node in _assigns(self.tree.body):
            if isinstance(node, ast.AnnAssign):
                targets, annotation = [node.target], ast.unparse(node.annotation)
            else:
                targets, annotation = node.targets, ""
            value = ast.unparse(node.value) if node.value is not None else ""
            if len(value) > 120:
                value = value[:117] + "..."
            for target in targets:
                if not isinstance(target, ast.Name) or target.id == "__all__":
                    continue
                self.module.constants.append(Constant(
                    id=self._unique(f"{self.module.id}:{target.id}", node.lineno), module=self.module.id,
                    name=target.id, annotation=annotation, value=value, lineno=node.lineno,
                    public=self.module.public and _is_public(target.id)))

    def _scan_body(self, body: list[ast.stmt], prefix: str, in_class: Class | None, public: bool) -> None:
        for node in _defs(body):
            qual = f"{prefix}{node.name}"
            node_public = public and _is_public(node.name)
            if isinstance(node, ast.ClassDef):
                cls = Class(id=self._unique(f"{self.module.id}:{qual}", node.lineno), module=self.module.id,
                            qualname=qual, bases=[ast.unparse(b) for b in node.bases], doc=_first_line(node),
                            docstring=_full_doc(node), lineno=node.lineno,
                            end_lineno=node.end_lineno or node.lineno, public=node_public)
                self.module.classes.append(cls)
                self._scan_body(node.body, prefix=f"{qual}.", in_class=cls, public=node_public)
            elif not _is_overload(node):  # @overload stubs only describe types; the real one follows
                fn = Function(
                    id=self._unique(f"{self.module.id}:{qual}", node.lineno), module=self.module.id,
                    qualname=qual, kind="method" if in_class else "function",
                    is_async=isinstance(node, ast.AsyncFunctionDef), signature=_signature(node),
                    decorators=[ast.unparse(d) for d in node.decorator_list], doc=_first_line(node),
                    docstring=_full_doc(node), lineno=node.lineno, end_lineno=node.end_lineno or node.lineno,
                    body_lineno=_body_start(node), public=node_public,
                )
                self.module.functions.append(fn)
                if in_class is not None:
                    in_class.methods.append(fn.id)

    def _internal_imports(self) -> dict[str, tuple[str, int]]:
        """Other modules of the package this one imports -> (strongest kind, first line of that kind)."""
        out: dict[str, tuple[str, int]] = {}
        parts = self.module.id.split(".")
        is_pkg = self.module.path.endswith("__init__.py")

        def add(target: str, kind: str, lineno: int) -> None:
            if target == self.module.id:
                return
            old = out.get(target)
            if (old is None or IMPORT_STRENGTH[kind] > IMPORT_STRENGTH[old[0]]
                    or (kind == old[0] and lineno < old[1])):
                out[target] = (kind, lineno)

        for node, kind in _import_sites(self.tree):
            if isinstance(node, ast.Import):
                for a in node.names:
                    if a.name.split(".")[0] in self.tops:
                        add(a.name, kind, node.lineno)
                continue
            if node.level:
                keep = len(parts) - node.level + (1 if is_pkg else 0)
                base = ".".join(parts[:keep] + ([node.module] if node.module else []))
            else:
                base = node.module or ""
            if base.split(".")[0] not in self.tops:
                continue
            if node.module:
                add(base, kind, node.lineno)
            else:  # "from . import types" imports modules by name
                for a in node.names:
                    add(f"{base}.{a.name}", kind, node.lineno)
        return out


def _find_package(root: Path, package: str) -> Path:
    for cand in (root / "src" / package, root / package):
        if (cand / "__init__.py").exists():
            return cand
    for cand in (root / "src" / f"{package}.py", root / f"{package}.py"):   # a project that is one single file
        if cand.exists():
            return cand
    raise FileNotFoundError(f"package '{package}' not found under {root} (looked in src/ and the top level)")


def _module_id(pkg_dir: Path, path: Path, package: str) -> str:
    rel = path.relative_to(pkg_dir).with_suffix("")
    parts = [package, *rel.parts] if pkg_dir != path else [package]
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def _public_api(init_tree: ast.Module, package: str) -> tuple[dict[str, str], list[str]]:
    """Names the package exports (from .x import Y as Y) and names only kept for old code."""
    api: dict[str, str] = {}
    for node in init_tree.body:
        if isinstance(node, ast.ImportFrom) and node.level == 1 and node.module:
            for a in node.names:
                exported = a.asname or a.name
                if _is_public(exported) and a.name != "*":
                    api[exported] = f"{package}.{node.module}:{a.name}"
    deprecated: list[str] = []
    for node in init_tree.body:  # module __getattr__ that warns: `if name == "BaseCommand": ...`
        if isinstance(node, ast.FunctionDef) and node.name == "__getattr__":
            for cmp in ast.walk(node):
                if (isinstance(cmp, ast.Compare) and len(cmp.comparators) == 1
                        and isinstance(cmp.comparators[0], ast.Constant)
                        and isinstance(cmp.comparators[0].value, str)):
                    deprecated.append(cmp.comparators[0].value)
    return dict(sorted(api.items())), sorted(set(deprecated))


# ---- tests ------------------------------------------------------------------------------

def _test_files(test_root: Path) -> Iterator[Path]:
    from evobench.m1_reverse_engineering.detect import SKIP

    for path in sorted(test_root.rglob("*.py")):
        inside = path.relative_to(test_root).parts  # only folders inside tests/ (the checkout sits in .cache/)
        if any(part.startswith(".") or part in SKIP for part in inside[:-1]):
            continue
        if path.name.startswith("test_") or path.name.endswith("_test.py"):
            yield path


class _Resolver:
    """Turns names written in a test (click.Option, CliRunner, click.types.Choice) into object ids."""

    def __init__(self, pmap: ProjectMap):
        self.package = pmap.package
        self.api = pmap.public_api
        self.modules = {m.id for m in pmap.modules}
        self.tops = {m.split(".")[0] for m in self.modules}
        self.ids = pmap.object_ids()
        self.reexports = pmap.reexports

    def member(self, base: str, attr: str) -> str | None:
        """The id for `base.attr`, where base is a module id or an object id."""
        if base in self.modules:
            if f"{base}.{attr}" in self.modules:
                return f"{base}.{attr}"
            if base == self.package and attr in self.api:
                return self.api[attr]
            cand = f"{base}:{attr}"
            cand = self.reexports.get(cand, cand)
            return cand if cand in self.ids else None
        cand = f"{base}.{attr}"  # Class.method
        return cand if cand in self.ids else None

    def aliases(self, tree: ast.Module) -> dict[str, str]:
        """Local name -> id, from the file's import lines (wherever they are)."""
        names: dict[str, str] = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for a in node.names:
                    top = a.name.split(".")[0]
                    if top not in self.tops:
                        continue
                    if a.asname:
                        if a.name in self.modules:
                            names[a.asname] = a.name
                    else:
                        names[top] = top  # "import click.testing" binds "click"
            elif isinstance(node, ast.ImportFrom) and not node.level and node.module:
                if node.module.split(".")[0] not in self.tops:
                    continue
                for a in node.names:
                    target = self.member(node.module, a.name)
                    if target:
                        names[a.asname or a.name] = target
        return names

    def uses(self, node: ast.AST, aliases: dict[str, str]) -> list[str]:
        found: set[str] = set()
        inner: set[int] = set()  # parts of a chain already handled (ast.walk visits outer nodes first)
        for sub in ast.walk(node):
            if id(sub) in inner:
                continue
            if isinstance(sub, ast.Attribute):
                chain: list[str] = []
                cur: ast.AST = sub
                while isinstance(cur, ast.Attribute):
                    inner.add(id(cur))
                    chain.append(cur.attr)
                    cur = cur.value
                if isinstance(cur, ast.Name):
                    inner.add(id(cur))
                if isinstance(cur, ast.Name) and cur.id in aliases:
                    ref = aliases[cur.id]
                    for attr in reversed(chain):
                        nxt = self.member(ref, attr)
                        if nxt is None:
                            break
                        ref = nxt
                    found.add(ref)
            elif isinstance(sub, ast.Name) and sub.id in aliases:
                found.add(aliases[sub.id])
        found -= self.tops  # "click" alone says nothing about what is used
        return sorted(found)


def _scan_tests(pmap: ProjectMap, root: Path, test_root: Path) -> list[ProjectTestFile]:
    resolver = _Resolver(pmap)
    files: list[ProjectTestFile] = []
    for path in _test_files(test_root):
        rel = path.relative_to(root).as_posix()
        try:
            tree = _parse(path)
        except (SyntaxError, ValueError):      # e.g. a broken file that a test uses as its input
            continue
        if pmap.all_code:
            full_imports(tree, rel[:-3].replace("/", "."), resolver.modules, root, pmap)
        aliases = resolver.aliases(tree)
        tfile = ProjectTestFile(path=rel, lines=len(read_text(path).splitlines()), uses=resolver.uses(tree, aliases))
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test"):
                tfile.tests.append(_test_case(rel, node, node.name, resolver, aliases))
            elif isinstance(node, ast.ClassDef) and (node.name.startswith("Test") or any(
                    ast.unparse(b).endswith("TestCase") for b in node.bases)):      # unittest style
                for item in node.body:
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name.startswith("test"):
                        tfile.tests.append(_test_case(rel, item, f"{node.name}::{item.name}", resolver, aliases,
                                                      class_node=node))
        files.append(tfile)
    return files


def _test_case(rel: str, node: ast.FunctionDef | ast.AsyncFunctionDef, name: str, resolver: _Resolver,
               aliases: dict[str, str], class_node: ast.ClassDef | None = None) -> ProjectTest:
    decorators = [ast.unparse(d) for d in node.decorator_list]
    if class_node is not None:
        decorators += [ast.unparse(d) for d in class_node.decorator_list]
    return ProjectTest(id=f"{rel}::{name}", file=rel, name=name, lineno=node.lineno,
                    end_lineno=node.end_lineno or node.lineno,
                    parametrized=any("parametrize" in d for d in decorators),
                    doc=_full_doc(node), uses=resolver.uses(node, aliases))


# ---- entry point -----------------------------------------------------------------------

def _relative(node: ast.ImportFrom, module_id: str, is_package: bool) -> str:
    """The full name of the module in `from ... import`, also for `from . import x` / `from ..a import x`."""
    if not node.level:
        return node.module or ""
    parts = module_id.split(".")
    keep = parts[:len(parts) - node.level + is_package]
    return ".".join(keep + ([node.module] if node.module else []))


def full_imports(tree: ast.Module, module_id: str, ids: set[str], root: Path, pmap: ProjectMap) -> None:
    """Scripts import the file next to them by its short name (`import utils`). Here such imports get their full name
    (`import tools.utils as utils`), so every later step can follow them. Real packages are left alone: there Python
    itself does not allow the short name."""
    if not hasattr(pmap, "_loose"):
        loose: dict[str, list[str]] = {}
        for m in pmap.modules:
            if not (root / m.path).parent.joinpath("__init__.py").exists():
                parts = m.id.split(".")
                for n in range(2, len(parts) + 1):
                    loose.setdefault(parts[n - 1], []).append(".".join(parts[:n]))
        object.__setattr__(pmap, "_loose", {k: sorted(set(v)) for k, v in loose.items()})
    tops = {i.split(".")[0] for i in ids}
    folder = module_id.rpartition(".")[0]

    def full(name: str) -> str | None:
        top, _, rest = name.partition(".")
        if top in tops or top in sys.stdlib_module_names:
            return None
        options = pmap._loose.get(top, [])
        beside = f"{folder}.{top}" if folder else top
        found = beside if beside in options else options[0] if len(options) == 1 else None
        return found + (f".{rest}" if rest else "") if found else None

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and not node.level and node.module and (new := full(node.module)):
            node.module = new
        elif isinstance(node, ast.Import):
            for a in node.names:
                if new := full(a.name):
                    if a.asname is None:
                        a.asname, new = a.name.split(".")[0], full(a.name.split(".")[0])
                    a.name = new


def module_tree(pmap: ProjectMap, root: Path, module: Module) -> ast.Module:
    """One module's code, read the same way as during the scan (used by the code graph)."""
    tree = _parse(root / module.path)
    if pmap.all_code:
        full_imports(tree, module.id, {m.id for m in pmap.modules}, root, pmap)
    return tree


def _scan_all(root: Path, pmap: ProjectMap) -> None:
    """Every package and script of the project (see detect.code_files), each with its full import name."""
    from evobench.m1_reverse_engineering.detect import code_files

    trees: dict[str, ast.Module] = {}
    for module_id, path in code_files(root, pmap.test_dir):
        rel = path.relative_to(root).as_posix()
        try:
            trees[module_id] = _parse(path)
        except (SyntaxError, ValueError) as err:
            pmap.skipped.append(f"{rel}: {err.__class__.__name__}")
            continue
        pmap.modules.append(Module(id=module_id, path=rel, lines=len(read_text(path).splitlines()), doc="",
                                   public=True))
    ids = {m.id for m in pmap.modules}
    tops = {i.split(".")[0] for i in ids}
    done = []
    for m in pmap.modules:
        tree = trees[m.id]
        full_imports(tree, m.id, ids, root, pmap)
        is_package = m.path.endswith("__init__.py")
        done.append(_ModuleScanner(m.id, m.path, tree, m.lines, tops).scan())
        if is_package:
            for node in tree.body:
                if isinstance(node, ast.ImportFrom) and (src := _relative(node, m.id, True)).split(".")[0] in tops:
                    for a in node.names:
                        if a.name != "*" and f"{src}.{a.name}" not in ids:
                            pmap.reexports[f"{m.id}:{a.asname or a.name}"] = f"{src}:{a.name}"
    pmap.modules = done
    for name, target in list(pmap.reexports.items()):      # re-exported twice: follow to where it really is
        for _ in range(5):
            target = pmap.reexports.get(target, target)
        pmap.reexports[name] = target
    if pmap.package in trees:
        api, pmap.deprecated_api = _public_api(trees[pmap.package], pmap.package)
        objects = pmap.object_ids()
        own = next(m for m in pmap.modules if m.id == pmap.package)
        api |= {o.qualname: o.id for o in [*own.classes, *own.functions] if o.public and "." not in o.qualname
                and "@L" not in o.id}
        api |= {k.split(":")[1]: v for k, v in pmap.reexports.items()
                if k.startswith(f"{pmap.package}:") and v in objects and _is_public(k.split(":")[1])}
        pmap.public_api = dict(sorted(api.items()))


def scan(root: str | Path, *, project: str, repository: str, commit: str, package: str,
         test_dir: str = "tests", all_code: bool = False) -> ProjectMap:
    """Builds the static map of a source checkout (see source.checkout)."""
    root = Path(root)
    if all_code:
        pmap = ProjectMap(project=project, repository=repository, commit=commit, package=package, source_dir=".",
                          test_dir=test_dir, all_code=True)
        _scan_all(root, pmap)
        if test_dir and (root / test_dir).is_dir():
            pmap.test_files = _scan_tests(pmap, root, root / test_dir)
        return pmap
    pkg_dir = _find_package(root, package)
    pmap = ProjectMap(project=project, repository=repository, commit=commit, package=package,
                      source_dir=pkg_dir.relative_to(root).as_posix(), test_dir=test_dir)
    tests_inside = root / test_dir if test_dir else None     # some projects keep tests inside the package
    for path in [pkg_dir] if pkg_dir.is_file() else sorted(pkg_dir.rglob("*.py")):
        if "__pycache__" in path.parts or (tests_inside and path.is_relative_to(tests_inside)):
            continue
        tree = _parse(path)
        module_id = _module_id(pkg_dir, path, package)
        lines = len(read_text(path).splitlines())
        pmap.modules.append(_ModuleScanner(module_id, path.relative_to(root).as_posix(), tree, lines, {package}).scan())
        if module_id == package:
            pmap.public_api, pmap.deprecated_api = _public_api(tree, package)
    test_root = root / test_dir
    if test_dir and test_root.is_dir():
        pmap.test_files = _scan_tests(pmap, root, test_root)
    return pmap


def scan_target(target, commit: str | None = None) -> ProjectMap:
    """Checks out the project (default: the pinned commit) and scans it."""
    from evobench.m1_reverse_engineering.source import checkout

    commit = commit or target.base_commit
    root = checkout(target, commit)
    return scan(root, project=target.name, repository=target.repository, commit=commit,
                package=target.import_name, test_dir=target.test_dir, all_code=target.all_code)
