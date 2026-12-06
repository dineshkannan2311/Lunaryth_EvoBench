"""How a builder's edits find their place in a file (plain code, no AI).

Lessons of the 3 Dec rejection audit (reports/rejection-audit.md): DeepSeek's search text missed about 1 edit in 5,
gpt-5's about 1 in 20; every miss cost a full retry, and the retry carried the WHOLE file (up to 60k characters).
Other tools avoid this: Aider matches loosely and answers "did you mean these lines?", Agentless and SWE-agent
point at a function and show only its lines. So, in this order:

  1. exact text, once in the file                       (as before)
  2. loose: the same lines, ignoring spaces at line ends, or the whole block shifted left/right
  3. by name: `symbol` = "Class.method" or "function" replaces that whole definition (decorators included)
  4. no match: the problem names the NEAREST real lines (about 30, with line numbers), not the whole file;
     a search that matches the ORIGINAL file but not the edited one is reported as an overlap with an earlier edit.
"""

from __future__ import annotations

import ast
import difflib
import textwrap


def _indent(line: str) -> str:
    return line[: len(line) - len(line.lstrip())]


def loose_span(text: str, search: str) -> tuple[int, int, int] | None:
    """(first line, end line, indent shift) of the ONE block that equals `search` line by line, ignoring spaces at
    line ends and one common indent shift. None if there is no such block or more than one."""
    want = [x.rstrip() for x in search.strip("\n").split("\n")]
    if not want or not any(w.strip() for w in want):
        return None
    lines = [x.rstrip() for x in text.split("\n")]
    n, hits = len(want), []
    first = next(w for w in want if w.strip())
    for i in range(len(lines) - n + 1):
        block = lines[i:i + n]
        if [b.strip() for b in block] != [w.strip() for w in want]:
            continue
        j = want.index(first)
        shift = len(_indent(block[j])) - len(_indent(first))
        same = all(not w.strip() or len(_indent(b)) - len(_indent(w)) == shift
                   for b, w in zip(block, want, strict=True))
        if same:
            hits.append((i, i + n, shift))
            if len(hits) > 1:
                return None
    return hits[0] if hits else None


def shift_block(block: str, shift: int) -> str:
    if shift == 0:
        return block
    out = []
    for line in block.split("\n"):
        if not line.strip():
            out.append(line)
        elif shift > 0:
            out.append(" " * shift + line)
        else:
            cut = min(-shift, len(_indent(line)))
            out.append(line[cut:])
    return "\n".join(out)


def symbol_span(text: str, symbol: str) -> tuple[int, int] | str:
    """(first line index, end line index) of the definition `symbol` ("Class.method", "Class", "func"),
    decorators included. A problem text if it is not found exactly once or the file does not parse."""
    try:
        tree = ast.parse(text)
    except SyntaxError as err:
        return f"the file does not parse (line {err.lineno}), so `{symbol}` cannot be found by name"
    parts = symbol.split(".")
    scope: list[ast.stmt] = tree.body
    node = None
    for k, name in enumerate(parts):
        found = [n for n in scope if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                 and n.name == name]
        if len(found) != 1:
            where = ".".join(parts[:k]) or "the module level"
            return f"`{name}` is defined {len(found)} times in {where}; give a symbol that is defined exactly once"
        node = found[0]
        scope = node.body if isinstance(node, ast.ClassDef) else []
    start = min([node.lineno] + [d.lineno for d in node.decorator_list])
    return start - 1, node.end_lineno


def _add_to_class(text: str, symbol: str, new_code: str) -> str | None:
    """A NEW method: "Class.method" where the class exists once and has no such method, and the new code
    defines exactly that method. It is added at the end of the class (e.g. an override of a base-class method).
    Lesson (3 Dec test build): DeepSeek used symbol edits for all 6 changes; 5 applied, the 6th overrode
    Parameter.type_cast_value in Option and was refused only because the method was new there."""
    parts = symbol.split(".")
    if len(parts) < 2:
        return None
    cls_span = symbol_span(text, ".".join(parts[:-1]))
    if isinstance(cls_span, str):
        return None
    try:
        new_tree = ast.parse(textwrap.dedent(new_code.strip("\n")))
    except SyntaxError:
        return None
    defs = [n for n in new_tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    if len(defs) != 1 or defs[0].name != parts[-1] or len(new_tree.body) != 1:
        return None
    a, b = cls_span
    lines = text.split("\n")
    head = next(i for i in range(a, b) if lines[i].lstrip().startswith("class "))
    body_indent = next((_indent(x) for x in lines[head + 1:b] if x.strip()), _indent(lines[head]) + "    ")
    body = textwrap.indent(textwrap.dedent(new_code.strip("\n")), body_indent)
    body = "\n".join(x if x.strip() else "" for x in body.split("\n"))
    return "\n".join(lines[:b] + [""] + body.split("\n") + lines[b:])


def replace_symbol(text: str, symbol: str, new_code: str) -> tuple[str, str]:
    """(new text, "") or (text, problem). The new code is re-indented to the old definition's indent."""
    span = symbol_span(text, symbol)
    if isinstance(span, str):
        added = _add_to_class(text, symbol, new_code)
        return (added, "") if added is not None else (text, span)
    a, b = span
    lines = text.split("\n")
    indent = _indent(lines[a])
    body = textwrap.indent(textwrap.dedent(new_code.strip("\n")), indent)
    body = "\n".join(x if x.strip() else "" for x in body.split("\n"))
    return "\n".join(lines[:a] + body.split("\n") + lines[b:]), ""


def nearest_lines(text: str, search: str, context: int = 6, max_lines: int = 40) -> str:
    """The real lines of the file that look most like `search`, with line numbers (for the retry message)."""
    want = [x.strip() for x in search.strip("\n").split("\n") if x.strip()]
    lines = text.split("\n")
    if not want or not lines:
        return ""
    wanted = set(want)
    hit = [1 if x.strip() in wanted else 0 for x in lines]
    n = len(want)
    best, best_i, run = 0, 0, sum(hit[:n])
    for i in range(len(lines) - n + 1):
        if i:
            run += hit[i + n - 1] - hit[i - 1]
        if run > best:
            best, best_i = run, i
    if best == 0:   # nothing equal: the line most like the first searched line
        close = difflib.get_close_matches(want[0], [x.strip() for x in lines], n=1, cutoff=0.5)
        if not close:
            return ""
        best_i = [x.strip() for x in lines].index(close[0])
    a = max(0, best_i - context)
    b = min(len(lines), best_i + n + context, a + max_lines)
    return "\n".join(f"{k + 1:5}| {lines[k]}" for k in range(a, b))
