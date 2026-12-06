"""The Stakeholder agent: four persona helpers propose feature ideas; a spec writer turns a chosen
idea into the question a solver sees (instruction.md).

Plain code checks every answer: allowed kinds and areas, real module ids, novel public names
(pinned version AND upstream), and for specs: numbered testable requirements, examples, declared
names, and no leaked hints (private names, file paths with line numbers, test names).
"""

from __future__ import annotations

import os
import re
from typing import Literal

from pydantic import BaseModel

from evobench.shared.agent_runner import AgentRecord, ask_checked, load_prompt
from evobench.shared.llm.base import LLMClient
from evobench.m1_reverse_engineering.req_sources import _NameResolver
from evobench.m1_reverse_engineering.scanner import ProjectMap
from evobench.m2_opportunity.upstream import UpstreamDiff, check_idea

# The fixed list of feature kinds (one axis of the variety grid).
KINDS: dict[str, str] = {
    "value-type": "a new or extended parameter type: converting and validating one command-line value",
    "validation-rules": "rules across several parameters: which combinations are allowed, which error wins",
    "configuration": "a new opt-in setting whose default keeps old behaviour, with clear precedence against "
                     "existing sources (command line, environment variable, default_map, default)",
    "output-format": "new help, usage or printed output with exact formatting rules",
    "interaction": "behaviour that must compose correctly with at least two existing features",
    "testing-tooling": "new abilities for the CliRunner testing helpers",
    "security": "protects users: secrets never shown, tamper detection with a signature, safe file paths. "
                "Standard Python library only (hmac, hashlib, secrets); no network, no real credentials; "
                "it must never create or exploit a weakness",
}
Kind = Literal["value-type", "validation-rules", "configuration", "output-format", "interaction",
               "testing-tooling", "security"]

PERSONAS: dict[str, str] = {
    "user": "a developer who writes command-line tools with this library every day. You look for everyday "
            "annoyances and missing conveniences that real users ask for.",
    "analyst": "a business analyst. You look for clear rules: validation, allowed combinations, precedence "
               "between sources of a value, and exact error messages.",
    "architect": "a software architect. You look for clean, general extension points that fit the existing "
                 "design and compose with existing features.",
    "qa": "a QA engineer. You look for robustness: error reporting, edge cases, safe handling of secrets and "
          "files, and abilities that make programs easier to test.",
}

IDEAS_PER_PERSONA = 4

# A PROGRAM (people run it and type: the calculator) gets the same kind ids, said for a program. The texts above stay
# for a library, word for word, so click's saved answers still replay.
PROGRAM_KINDS: dict[str, str] = {
    "value-type": "a new kind of input the program accepts: reading and checking one value the person types",
    "validation-rules": "rules for what the person may type: which inputs are refused, which error wins, the exact "
                        "message",
    "configuration": "a new opt-in setting (a command-line flag or an environment variable) whose default keeps "
                     "today's behaviour",
    "output-format": "new or changed printed output with exact formatting rules (rounding, layout, a summary line)",
    "interaction": "behaviour that must work together with at least two existing features",
    "testing-tooling": "makes the program easier to script and check: exit codes, a quiet mode, output a machine "
                       "can read",
    "security": "protects the person: refuses input that could do harm (huge numbers, very long text, special "
                "values) with a clear message. Standard library only; it must never create or exploit a weakness",
}
PROGRAM_PERSONAS: dict[str, str] = {
    "user": "a person who uses this program every day. You look for everyday annoyances and missing conveniences "
            "that real users ask for.",
    "analyst": PERSONAS["analyst"],
    "architect": "a software architect. You look for clean extensions that fit the existing design and work "
                 "together with existing features.",
    "qa": "a QA engineer. You look for robustness: clear error messages, edge cases (empty, huge, wrong-type "
          "input) and behaviour that is easy to check automatically.",
}


def kinds_for(project: str) -> dict[str, str]:
    return PROGRAM_KINDS if project == "program" else KINDS


def personas_for(project: str) -> dict[str, str]:
    return PROGRAM_PERSONAS if project == "program" else PERSONAS


def harder() -> bool:
    """'Harder tasks' asked for this run (go --harder): bigger features that cross several parts of the project."""
    return os.environ.get("EVOBENCH_DIFFICULTY", "").strip().lower() == "hard"


HARD_MODULES = 3            # a harder task changes at least this many modules
HARD_RULES = 8              # ... and its text has at least this many rules
HARD_IDEAS = ("\n\nHARDER TASKS (asked for this run). Every idea must be a feature that a strong AI coding "
              "assistant can easily get partly wrong: it changes AT LEAST 3 modules (list them all in `modules`), "
              "it combines existing features that interact (for example parsing, help text and shell completion "
              "together, or several commands sharing state), and it has real edge cases (order, conflicts, "
              "empty or repeated values, defaults versus given values). No small one-function helpers. It must "
              "still be ONE clear feature that a user would ask for.")
HARD_SPEC = ("\n\nHARDER TASK (asked for this run): write 8 to 15 requirements. Cover how the parts work together and "
             "the edge cases (order, conflicts, empty or repeated values, defaults versus given values), each one "
             "exact and testable. Still only NEW behaviour.")


class Idea(BaseModel):
    title: str
    problem: str                        # who has the problem and why it matters (1-3 sentences)
    behaviour: str                      # what the feature does, concretely (2-5 sentences)
    kind: Kind
    area: str                           # architecture component id (from architecture.json)
    modules: list[str]                  # module ids it would most likely change
    new_names: list[str]                # new public names, e.g. ["click.Secret"] or ["click.Option.secret"]
    gap: str = ""                       # the gap / untested function it answers, if any (copied exactly)


class IdeasAnswer(BaseModel):
    ideas: list[Idea]


class Example(BaseModel):
    description: str
    code: str                           # a short usage snippet (a command and how it is run)
    expected: str                       # exact expected output / result / error


class SpecAnswer(BaseModel):
    title: str
    summary: str
    new_names: list[str]
    requirements: list[str]
    examples: list[Example]


class PersonaResult(BaseModel):
    persona: str
    ideas: list[Idea]
    record: AgentRecord


class SpecResult(BaseModel):
    slug: str
    spec: SpecAnswer
    record: AgentRecord


# ---- checks -------------------------------------------------------------------------------

_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)*$")


def check_ideas(pmap: ProjectMap, diff: UpstreamDiff, areas: set[str], answer: IdeasAnswer,
                expected: int = IDEAS_PER_PERSONA, project: str = "library") -> list[str]:
    """project "program": an idea may add no code name at all (only what the person types and sees)."""
    modules = {m.id for m in pmap.modules}
    problems: list[str] = []
    if len(answer.ideas) != expected:
        problems.append(f"give exactly {expected} ideas, got {len(answer.ideas)}")
    titles = [i.title.strip().lower() for i in answer.ideas]
    if len(set(titles)) != len(titles):
        problems.append("two ideas have the same title")
    for n, idea in enumerate(answer.ideas, start=1):
        tag = f"idea {n} ({idea.title[:40]!r})"
        if not 5 <= len(idea.title) <= 80:
            problems.append(f"{tag}: title must be 5 to 80 characters")
        if not 30 <= len(idea.problem) <= 600:
            problems.append(f"{tag}: problem must be 1 to 3 sentences (30 to 600 characters)")
        if not 60 <= len(idea.behaviour) <= 1200:
            problems.append(f"{tag}: behaviour must be 2 to 5 sentences (60 to 1200 characters)")
        if idea.area not in areas:
            problems.append(f"{tag}: area {idea.area!r} is not one of {sorted(areas)}")
        if not idea.modules:
            problems.append(f"{tag}: name at least one module it would change")
        problems += [f"{tag}: module {m!r} does not exist" for m in idea.modules if m not in modules]
        if harder() and len({m for m in idea.modules if m in modules}) < HARD_MODULES:
            problems.append(f"{tag}: this run asks for HARDER tasks: the idea must change at least {HARD_MODULES} "
                            f"modules (it names {len(set(idea.modules))}); combine features that interact")
        if not idea.new_names and project != "program":
            problems.append(f"{tag}: name the new public names it adds (e.g. click.Secret)")
        for name in idea.new_names:
            if not _NAME.match(name) or not name.startswith(f"{pmap.package}."):
                problems.append(f"{tag}: new name {name!r} must be a dotted name starting with '{pmap.package}.'")
        problems += [f"{tag}: {p}" for p in name_problems(idea.new_names, pmap, diff)]
    return problems


def name_problems(names: list[str], pmap: ProjectMap, diff: UpstreamDiff) -> list[str]:
    """Novelty of proposed public names.

    A new member of an existing class (click.Option.secret) is checked as that exact member, in the
    pinned version and upstream; any other name is checked by check_idea (pinned + upstream names).
    """
    ids = pmap.object_ids()
    upstream = set(diff.new_objects)
    resolver = _NameResolver(pmap)
    problems, others = [], []
    for name in names:
        parts = name.split(".")
        parent = resolver.resolve(".".join(parts[:-1])) if len(parts) > 2 else None
        if parent and parent != pmap.package and parent in ids:
            member = f"{parent}.{parts[-1]}"
            if member in ids:
                problems.append(f"'{name}' already exists in the pinned version")
            elif member in upstream:
                problems.append(f"'{name}' was already added upstream ({diff.upstream_ref})")
        else:
            others.append(name)
    return problems + check_idea(diff, pmap, "", others).problems


# Lesson (3 Dec): an unclear task text made the two blind developers disagree on 14 of 28 probes (secure-path),
# found only in M4 and paid for again in M5. Only words that are vague in ANY requirement are listed here.
VAGUE = ("appropriate", "appropriately", "as appropriate", "properly", "gracefully", "reasonable", "reasonably",
         "sensible", "sensibly", "as needed", "if possible", "etc.", "and so on", "user-friendly", "suitable",
         "suitably", "nicely")

def vague_words(text: str) -> list[str]:
    return sorted({w for w in VAGUE if re.search(rf"(?<![\w-]){re.escape(w)}(?![\w-])", text, re.IGNORECASE)})


# (fewest rules, most rules, most words in all rules). Lesson (3 Dec, calculator): texts of 620-760 words with 10-14
# rules, most of them old behaviour, so the one new feature was hard to find.
SPEC_SIZE = {"program": (3, 8, 240), "library": (4, 15, 420)}

_TICK = re.compile(r"`([^`\n]+)`")
_FILE_LINE = re.compile(r"[\w/\\.-]+\.py:\d+")


def check_spec(pmap: ProjectMap, diff: UpstreamDiff, idea: Idea, spec: SpecAnswer,
               project: str = "library") -> list[str]:
    problems: list[str] = []
    if not 5 <= len(spec.title) <= 80:
        problems.append("title must be 5 to 80 characters")
    if not 40 <= len(spec.summary) <= 800:
        problems.append("summary must be 1 short paragraph (40 to 800 characters)")
    low, high, most = SPEC_SIZE["program" if project == "program" else "library"]
    if harder():                          # more rules, and room for them
        low, high, most = max(low, HARD_RULES), max(high, 15), int(most * 1.6)
    if not low <= len(spec.requirements) <= high:
        problems.append(f"give {low} to {high} numbered requirements, got {len(spec.requirements)}")
    count = sum(len(r.split()) for r in spec.requirements)
    if count > most:
        problems.append(f"the requirements have {count} words, the limit is {most}: keep only what is NEW; "
                        "take out every sentence that describes what the project does today")
    for n, r in enumerate(spec.requirements, start=1):
        if not 20 <= len(r) <= 500:
            problems.append(f"requirement {n} must be one testable statement (20 to 500 characters)")
        if re.match(r"^\s*\d+[.)]", r):
            problems.append(f"requirement {n}: do not number it yourself; the list is numbered for you")
        # Lesson (2 Dec): a JSON "\b" or "\n" meant as visible text became a real backspace / line break.
        if any(ord(c) < 32 for c in r):
            problems.append(f"requirement {n} contains a line break or control character; write escape sequences "
                            "as visible text (in JSON: \"\\\\n\", \"\\\\b\")")
        vague = vague_words(r)
        if vague:
            problems.append(f"requirement {n} uses vague words ({', '.join(vague)}); say exactly what happens: "
                            "the input, the result or error type, and the message")
    if not 1 <= len(spec.examples) <= 5:
        problems.append(f"give 1 to 5 examples, got {len(spec.examples)}")
    if not spec.new_names and project != "program":
        problems.append("list the new public names")
    text = "\n".join([spec.summary, *spec.requirements, *(e.description + "\n" + e.code + "\n" + e.expected
                                                         for e in spec.examples)])
    for name in spec.new_names:
        last = name.split(".")[-1]
        if last not in text:
            problems.append(f"new name {name!r} is declared but never used in the requirements or examples")
    problems += name_problems(spec.new_names, pmap, diff)
    # Every `click.X` mentioned must exist in the pinned version or be one of the declared new names.
    resolver = _NameResolver(pmap)
    declared = set(spec.new_names)
    for token in set(_TICK.findall(text)):
        token = token.strip().removesuffix("()")
        if not token.startswith(f"{pmap.package}.") or not _NAME.match(token):
            continue
        if any(token == d or token.startswith(d + ".") for d in declared):
            continue
        if resolver.resolve(token) is None:
            problems.append(f"`{token}` does not exist in the pinned version and is not declared as new")
        elif token.count(".") == 1 and token.split(".")[1] not in pmap.public_api and token.split(".")[1] not in {
                m.id.split(".")[-1] for m in pmap.modules}:
            # Lesson (2 Dec): `click.measure_table` "resolved" to a helper in click.formatting, but a short
            # `click.X` name must be part of the public API (what `import click` really offers).
            problems.append(f"`{token}` is not a public name of {pmap.package} (it is not exported at the top level)")
    # Leaks: hints about HOW to implement or WHICH tests check it.
    private = {m.id.split(".")[-1] for m in pmap.modules if not m.public}
    private |= {f.qualname.split(".")[-1] for f in pmap.functions() if f.qualname.split(".")[-1].startswith("_")
                and not f.qualname.split(".")[-1].startswith("__")}
    for word in sorted(private):
        if re.search(rf"(?<!\w){re.escape(word)}\b", text):  # also after a dot: click._compat
            problems.append(f"mentions the private name {word!r} (an implementation hint); describe behaviour only")
    if _FILE_LINE.search(text):
        problems.append("mentions a file with a line number (an implementation hint)")
    if re.search(r"\btest_\w+|tests/", text):
        problems.append("mentions test names or the tests folder; the solver must not see the tests")
    return problems


# ---- running the agents ------------------------------------------------------------------

def persona_prompt(persona: str, context: str, grid_note: str, n: int = IDEAS_PER_PERSONA,
                   taken: tuple[str, ...] = (), project: str = "library") -> str:
    more = ""
    if taken:  # a further round: the earlier ideas are known, ask for different ones
        more = ("\n\nALREADY TAKEN (proposed earlier; do NOT propose these again, nor close variants of them; "
                "find DIFFERENT user-visible behaviour):\n" + "\n".join(f"- {t}" for t in taken))
    return (f"You are {personas_for(project)[persona]}\n\n{context}\n\n{grid_note}{more}"
            + (HARD_IDEAS if harder() else "") + f"\n\nPropose exactly {n} feature ideas.")


def run_persona(client: LLMClient, persona: str, pmap: ProjectMap, diff: UpstreamDiff, areas: set[str],
                context: str, grid_note: str, *, n: int = IDEAS_PER_PERSONA,
                taken: tuple[str, ...] = (), project: str = "library") -> PersonaResult:
    system = load_prompt("stakeholder_ideas" + ("_program" if project == "program" else ""))
    answer = ask_checked(client, agent=f"stakeholder:{persona}", system=system,
                         prompt=persona_prompt(persona, context, grid_note, n, taken, project), schema=IdeasAnswer,
                         check=lambda a: check_ideas(pmap, diff, areas, a, expected=n, project=project))
    return PersonaResult(persona=persona, ideas=answer.value.ideas, record=answer.record)


def run_spec(client: LLMClient, slug: str, idea: Idea, pmap: ProjectMap, diff: UpstreamDiff,
             context: str, project: str = "library") -> SpecResult:
    prompt = (f"{context}\n\nTHE CHOSEN IDEA:\n{idea.model_dump_json(indent=1)}\n\n"
              "Write the task specification for this idea." + (HARD_SPEC if harder() else ""))
    system = load_prompt("stakeholder_spec" + ("_program" if project == "program" else ""))
    answer = ask_checked(client, agent="stakeholder:spec", system=system, prompt=prompt, schema=SpecAnswer,
                         check=lambda s: check_spec(pmap, diff, idea, s, project))
    return SpecResult(slug=slug, spec=answer.value, record=answer.record)


def render_instruction(spec: SpecAnswer, project: str = "library") -> str:
    """instruction.md is written by code from the checked answer, so its format is always the same. A program's
    examples are what the person types and sees (no Python fence), and it may add no code names."""
    out = [f"# {spec.title}", "", spec.summary.strip(), "", "## What to build", ""]
    out += [f"{n}. {r.strip()}" for n, r in enumerate(spec.requirements, start=1)]
    out += ["", "## Examples", ""]
    for e in spec.examples:
        fence = "```text" if project == "program" else "```python"
        out += [e.description.strip(), "", fence, e.code.strip("\n"), "```", "",
                "Expected:", "", "```", e.expected.strip("\n"), "```", ""]
    names = ["- New public names: " + ", ".join(f"`{n}`" for n in spec.new_names) + "."] if spec.new_names else []
    out += ["## Notes", "", *names,
            "- Do not change the behaviour of any existing feature. All existing tests must keep passing."]
    return "\n".join(out) + "\n"


def slugify(title: str) -> str:
    words = re.findall(r"[a-z0-9]+", title.lower())
    return "-".join(words[:6]) or "task"


__all__ = ["KINDS", "PERSONAS", "Idea", "IdeasAnswer", "SpecAnswer", "Example", "PersonaResult", "SpecResult",
           "check_ideas", "check_spec", "kinds_for", "personas_for", "PROGRAM_KINDS",
           "run_persona", "run_spec", "render_instruction", "slugify",
           "IDEAS_PER_PERSONA", "name_problems"]
