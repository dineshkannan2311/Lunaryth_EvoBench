"""Links that are not plain calls: code that is put in a list, a table or an attribute and used from there later.

    OPERATIONS = {"+": add}              self.ops = {"+": self.add}          HANDLERS.append(save)
    OPERATIONS[op](a, b)                 self.ops[op](a, b)                  for h in HANDLERS: h()

Without this, the graph says "nothing uses add" and "nothing breaks when add changes", and that is false.

`Named` first learns which variables (of a module, a class or an object) hold which project code, over all files.
`refs` then gives, for one function, the code it names itself or reaches through such a variable. The result of a call
is not followed (`total = add(1, 2)` holds a number, not `add`). Code chosen only by a text at run time
(`getattr(self, "do_" + name)`) cannot be found without running the program.
"""

from __future__ import annotations

import ast
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass

_DEFS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
_PUTS_IN = {"append", "add", "update", "setdefault", "extend", "insert", "register"}


@dataclass
class Scope:
    """Where a piece of code stands: which names it knows, and the class around it."""
    names: dict[str, str]                    # local name -> project id or variable id
    cls: str | None = None
    class_body: bool = False                 # in a class body, a bare name can be a method of that class
    hidden: frozenset[str] = frozenset()     # the function's own names: `self.save = save` with a parameter `save`


def statements(body: list[ast.stmt]) -> Iterator[ast.stmt]:
    """The statements that run when a file or class body runs: also inside if / try / with / for, not inside defs."""
    for s in body:
        if isinstance(s, _DEFS):
            continue
        yield s
        for part in ("body", "orelse", "finalbody"):
            yield from statements(getattr(s, part, []))
        for handler in getattr(s, "handlers", []):
            yield from statements(handler.body)


def stores(s: ast.AST) -> list[tuple[ast.AST, list[ast.AST]]]:
    """(variable, values) when a statement puts something in a variable: X = .., X["a"] = .., X += .., X.append(..)."""
    if isinstance(s, ast.Assign):
        pairs = [(t, [s.value]) for t in s.targets]
    elif isinstance(s, (ast.AnnAssign, ast.AugAssign)) and s.value is not None:
        pairs = [(s.target, [s.value])]
    elif (isinstance(s, ast.Expr) and isinstance(s.value, ast.Call) and isinstance(s.value.func, ast.Attribute)
          and s.value.func.attr in _PUTS_IN):
        pairs = [(s.value.func.value, [*s.value.args, *(k.value for k in s.value.keywords)])]
    else:
        return []
    return [(t.value if isinstance(t, ast.Subscript) else t, values) for t, values in pairs]


def _called(node: ast.AST) -> set[int]:
    return {id(n.func) for n in ast.walk(node) if isinstance(n, ast.Call)}


def local_names(fn: ast.AST) -> frozenset[str]:
    """Names a function makes itself: they hide a module variable with the same name."""
    shared = {n for g in ast.walk(fn) if isinstance(g, (ast.Global, ast.Nonlocal)) for n in g.names}
    made = {n.arg for n in ast.walk(fn) if isinstance(n, ast.arg)}
    made |= {n.id for n in ast.walk(fn) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
    return frozenset(made - shared)


class Named:
    def __init__(self, known: set[str], parents: dict[str, list[str]]):
        self.known, self.parents = known, parents
        self.holds: dict[str, set[str]] = {}                 # variable id -> code (or variables) its value names
        self.properties: set[str] = set()                    # read like a value, but they are functions
        self._todo: list[tuple[str, list[ast.AST], Scope]] = []

    # ---------------------------------------------------------------- learning
    def declare(self, var: str) -> None:
        self.holds.setdefault(var, set())

    def learn(self, body: list[ast.stmt], scope: Scope) -> None:
        """Remembers what a file, class or method body stores; `finish` works it out when all files are read."""
        for s in body:
            for target, values in stores(s):
                self._todo.append((ast.unparse(target), values, scope))

    def finish(self) -> None:
        for target, values, scope in self._todo:
            var = self.find(ast.parse(target, mode="eval").body, scope)
            if var in self.holds:
                for v in values:
                    self.holds[var] |= self._names(v, scope) - self.properties - {var}

    # ---------------------------------------------------------------- finding
    def _member(self, owner: str, attr: str) -> str | None:
        todo, seen = [owner], set()
        while todo:
            c = todo.pop(0)
            if f"{c}.{attr}" in self.known or f"{c}.{attr}" in self.holds:
                return f"{c}.{attr}"
            seen.add(c)
            todo += [p for p in self.parents.get(c, []) if p not in seen]
        return None

    def find(self, node: ast.AST, scope: Scope) -> str | None:
        """The project code or variable a name means; None when it is something else."""
        found = None
        if isinstance(node, ast.Name):
            if scope.class_body and scope.cls:
                found = self._member(scope.cls, node.id)
            found = found or scope.names.get(node.id)
        elif isinstance(node, ast.Attribute) and isinstance(node.value, (ast.Name, ast.Attribute)):
            left = ast.unparse(node.value)
            if left in ("self", "cls") and scope.cls:
                found = self._member(scope.cls, node.attr)
            elif left in scope.names:
                at = scope.names[left]
                found = self._member(at, node.attr) if ":" in at else f"{at}:{node.attr}"
        return found if found and ":" in found and (found in self.known or found in self.holds) else None

    def _names(self, node: ast.AST, scope: Scope) -> set[str]:
        called, out = _called(node), set()
        for n in ast.walk(node):
            if isinstance(n, (ast.Name, ast.Attribute)) and isinstance(n.ctx, ast.Load):
                if isinstance(n, ast.Name) and n.id in scope.hidden:
                    continue
                found = self.find(n, scope)
                if found and (id(n) not in called or found in self.holds):
                    out.add(found)
        return out

    def refs(self, node: ast.AST, scope: Scope) -> set[str]:
        """Project code that this function (or statement) names, or reaches through a variable."""
        todo = list(self._names(node, scope))
        seen: set[str] = set()
        while todo:
            x = todo.pop()
            if x not in seen:
                seen.add(x)
                todo += self.holds.get(x, ())
        return seen & self.known

    def run_at_start(self, body: list[ast.stmt], scope: Scope) -> set[str]:
        """Project code that the file itself runs, outside every function: `main()` at the end of a script."""
        out: set[str] = set()
        for s in statements(body):
            if isinstance(s, (ast.If, ast.Try, ast.With, ast.For, ast.While)):
                continue                                     # their inner statements come by themselves
            calls = {self.find(n.func, scope) for n in ast.walk(s) if isinstance(n, ast.Call)}
            out |= {c for c in calls if c} & self.known
            if not stores(s):
                out |= self.refs(s, scope)
        return out


def add_links(named: Named, read: list, defs, known: set[str], aliases_with) -> dict[str, set[str]]:
    """source id -> code it names. `read` = (module, tree) pairs, `defs` lists the functions and classes of a body,
    `aliases_with(module, tree, names)` gives the local names when `names` can be imported too."""
    variables = {f"{m.id}:{t.id}" for m, tree in read for s in statements(tree.body) for t, _ in stores(s)
                 if isinstance(t, ast.Name)} - known
    for v in variables:
        named.declare(v)
    work: list[tuple[str, ast.AST, Scope]] = []

    def visit(m, names, body, prefix: str, cls: str | None) -> None:
        for node in defs(body):
            oid = f"{m.id}:{prefix}{node.name}"
            if isinstance(node, ast.ClassDef):
                inner = oid if oid in known else cls
                for s in statements(node.body):
                    for t, _ in stores(s):
                        if isinstance(t, ast.Name) and f"{inner}.{t.id}" not in known:
                            named.declare(f"{inner}.{t.id}")
                named.learn(list(statements(node.body)), Scope(names, inner, class_body=True))
                visit(m, names, node.body, f"{prefix}{node.name}.", inner)
            elif oid in known:
                if any("property" in ast.unparse(d) for d in node.decorator_list):
                    named.properties.add(oid)
                scope = Scope(names, cls, hidden=local_names(node))
                inside = list(statements(node.body))
                for s in inside:
                    for t, _ in stores(s):
                        if cls and isinstance(t, ast.Attribute) and ast.unparse(t.value) == "self" \
                                and f"{cls}.{t.attr}" not in known:
                            named.declare(f"{cls}.{t.attr}")
                named.learn([s for s in inside if any(isinstance(t, ast.Attribute) for t, _ in stores(s))], scope)
                work.append((oid, node, scope))

    starts = []
    for m, tree in read:
        names = aliases_with(m, tree, known | variables)
        names |= {v.split(":", 1)[1]: v for v in variables if v.startswith(f"{m.id}:")}
        named.learn(list(statements(tree.body)), Scope(names))
        visit(m, names, tree.body, "", None)
        starts.append((m.id, tree.body, Scope(names)))
    named.finish()
    out: dict[str, set[str]] = defaultdict(set)
    for oid, node, scope in work:
        out[oid] = {r for r in named.refs(node, scope) if r != oid and not r.startswith(oid + ".")}
    for mid, body, scope in starts:
        out[mid] = named.run_at_start(body, scope)
    return out
