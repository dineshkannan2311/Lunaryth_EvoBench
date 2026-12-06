"""How big is the project, and so HOW the factory works on it (one decision, used by every module).

A careful engineer works differently on 60 lines and on 12,000 lines. So does the factory:

    small   all the code fits in one AI request (<= 60,000 characters, about 15k tokens):
            read ALL of it at once; builders see all of it and ask a few questions (2 rounds)
    medium  up to 400,000 characters: read in parts; builders get the files the task names plus the code linked to
            them on the map, and ask more questions (3 rounds)
    big     more: build the map (the tree of files, functions and links) first, then read part by part, follow the
            names from file to file, and ask the most questions (5 rounds)

The decision and its reasons are told in the story (the live page shows them), so a person sees WHY it works this way.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

SMALL_CHARS = 60_000          # the same limit M1 uses to show the whole code (final_list.WHOLE_CHARS)
MEDIUM_CHARS = 400_000

PLAN = {
    "small": ["M1 understand: reads ALL the code in one AI call, then checks every feature against its code line",
              "M2 ideas: the task writer sees ALL the code, so names and messages are exact",
              "M3 build: every builder sees all the code it needs and asks up to 2 rounds of questions"],
    "medium": ["M1 understand: reads the code and documents in parts, then checks the features against the code",
               "M2 ideas: the task writer gets the code the idea names, found on the map",
               "M3 build: builders get the files the task names plus the code linked to them on the map, and ask up "
               "to 3 rounds of questions"],
    "big": ["M1 understand: builds the map (files, functions, links, tests) first, then reads part by part",
            "M2 ideas: ideas and task texts use the map to find the right code",
            "M3 build: builders start from the map, follow the names from file to file, and ask up to 5 rounds of "
            "questions"],
}
ROUNDS = {"small": 2, "medium": 3, "big": 5}


@dataclass
class Size:
    files: int
    lines: int
    chars: int
    functions: int
    classes: int
    test_files: int
    tests: int
    kind: str = ""
    plan: list[str] = field(default_factory=list)

    @property
    def lookup_rounds(self) -> int:
        return ROUNDS[self.kind]

    @property
    def why(self) -> str:
        size = f"{self.lines:,} lines of code in {self.files} file(s) ({self.chars:,} characters)"
        if self.kind == "small":
            return f"{size}: all of it fits in one AI request, so it is read whole, like a person reads a short file"
        if self.kind == "medium":
            return f"{size}: too much for one request, so it is read in parts, with the map to find the right part"
        return (f"{size}: far too much to read at once, so the map (the tree) is built first, and each step reads "
                "only the parts it needs and follows the names, the way an engineer explores a big project")


def measure(pmap, root: str | Path) -> Size:
    """From the project map (scan): every code file M1 reads, its lines and characters."""
    root = Path(root)
    chars = 0
    for m in pmap.modules:
        path = root / m.path
        if path.exists():
            chars += path.stat().st_size
    size = Size(files=len(pmap.modules), lines=sum(m.lines for m in pmap.modules), chars=chars,
                functions=sum(len(m.functions) for m in pmap.modules),
                classes=sum(len(m.classes) for m in pmap.modules), test_files=len(pmap.test_files),
                tests=sum(len(f.tests) for f in pmap.test_files))
    size.kind = "small" if chars <= SMALL_CHARS else "medium" if chars <= MEDIUM_CHARS else "big"
    size.plan = PLAN[size.kind]
    return size


_cache: dict[str, Size] = {}


def for_target(target) -> Size | None:
    """The size of a target's project (scan results), or None when it has not been scanned yet."""
    from evobench.m1_reverse_engineering.scanner import scan_target
    from evobench.m1_reverse_engineering.source import checkout

    key = f"{target.name}:{target.base_commit or target.local_path}"
    if key not in _cache:
        try:
            _cache[key] = measure(scan_target(target), checkout(target))
        except Exception:  # noqa: BLE001 - the size helps; it never stops a step
            return None
    return _cache[key]


def tell(size: Size, project: str = "") -> None:
    """The decision, with its reasons, in the story."""
    from evobench.shared import story

    story.tell("found", f"{project + ': ' if project else ''}{size.files} code file(s), {size.lines:,} lines, "
                        f"{size.functions} functions, {size.classes} classes; {size.test_files} test file(s) with "
                        f"{size.tests} tests")
    story.tell("decide", f"this is a {size.kind.upper()} project, so this is how the factory works on it",
               note=size.why, more="\n".join(size.plan))
