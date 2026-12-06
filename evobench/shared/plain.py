# ruff: noqa: E501  (one easy sentence per line is easier to read and change)
"""Simple words for the story (user, 3 Dec 2026: no technical words while it is working).

The story file keeps the exact sentences (evidence, and the rules that read them). This module only says them in easy
English for the screen and the live page. Known sentences have their own easy sentence (RULES, first match wins); every
other sentence gets its hard words replaced (WORDS). Standard library only: the live page server uses it too.
EVOBENCH_WORDS=exact shows the exact sentences on the screen; the live page has its own switch.
"""

from __future__ import annotations

import re

WHO = {"developer": "Writer 1", "alt_developer": "Writer 2", "tester": "Test maker", "reader": "Reader",
       "analyst": "Planner", "reviewer": "Checker", "stakeholder": "Idea maker", "repair": "Fixer",
       "mutator": "Mistake planter", "escalation": "Stronger helper", "embedding": "Search"}
STAGE = {"map": "Read", "M1": "Understand", "M2": "Ideas", "M3": "Write", "M4": "Check", "M5": "Fix", "M6": "Save"}

RULES: list[tuple[str, str]] = [
    # the whole run
    (r"evobench go: (\S+).*", r"Start: the project \1"),
    (r"step (\d+) of (\d+): map the code.*", r"Part \1 of \2: read the project"),
    (r"step (\d+) of (\d+): M1 .*", r"Part \1 of \2: understand what the program does today"),
    (r"step (\d+) of (\d+): M2 .*", r"Part \1 of \2: find new ideas and write them as tasks"),
    (r"step (\d+) of (\d+): M3-M6.*", r"Part \1 of \2: for each task, write the answer, check it, fix it, save it"),
    (r"start from first: .*", "Start from first. The old results are safe in a backup folder."),
    (r"go on: what was made.*", "Go on from last time. Finished work is used again, for free."),
    (r"step \d+ finished with gaps.*", "This part is done, but some things are missing. The next part uses what is there."),
    (r"waiting for Claude Code: step (\d+) .*", r"Part \1 is waiting for Claude Code. When Claude Code has done its part, 'Go on' continues from here."),
    (r"waiting for Claude Code: \S+ left work.*", "This task is waiting for Claude Code to do its part."),
    (r"waiting for Claude Code: a question", "Waiting for Claude Code to answer a question"),
    (r"waiting for Claude Code: (\S+) for (\S+)", r"Waiting for Claude Code: the \1 of task \2"),
    (r"Claude Code mode: nothing is waiting.*", "Claude Code has finished its part. Run the same command again to go on."),
    (r"step (\d+) stopped \(exit \d+\).*", r"Part \1 stopped. The red lines above say why. 'Go on' continues from here."),
    (r"finished: every task reached its end; (\d+) packed; about (\S+) spent", r"All done. Finished tasks: \1. Cost: about \2."),
    (r"finished: about (\S+) spent.*", r"All done. Cost: about \1."),
    (r"the run ended, but not every task finished \((\d+) packed\).*about (\S+) spent.*",
     r"The run ended. Finished tasks: \1. Some tasks did not finish; the red lines say why. Cost: about \2."),
    (r"the run stopped because of an error in the factory: .*", "The run stopped because of a mistake in the factory. Open the details to see it."),
    (r"run \S+: (\d+) task.*, (\d+) at the same time.*", r"Working on \1 tasks, up to \2 at the same time"),
    (r"tasks in this run: (\d+) \((\d+) new, (\d+) from earlier runs\)",
     r"This run works on \1 tasks: \2 new and \3 from earlier runs"),
    (r"tasks in this run: (\d+) \((\d+) new\)", r"This run works on \1 tasks, all new"),
    (r"run finished", "All tasks reached their end"),
    # read the project
    (r"map the code of (\S+):.*", r"Reading the project \1"),
    (r"reading every Python file.*", "Reading every code file, then running the project's own tests"),
    (r"read (\S+): (\d+) lines, (\d+) functions.*", r"Read the file \1: \2 lines"),
    (r"found (\d+) test file\(s\) with (\d+) tests", r"The project has \2 tests of its own"),
    (r"ran the project's own tests: (\d+) passed, (\d+) failed.*", r"Ran the project's own tests: \1 are OK, \2 failed"),
    (r"(?:\S+: )?([\d,]+) code file\(s\), ([\d,]+) lines.*", r"Files with code: \1. Lines: \2."),
    (r"this is a (\w+) project.*", r"This is a \1 project, so I work like this:"),
    (r"collecting what the project promises.*", "Reading the project's help texts and notes"),
    (r"requirement sources: .*", "Found the places that say what the program must do"),
    (r"building the map.*", "Finding how the parts of the code work together"),
    (r"the map is built: (\d+) .*", r"Now I know how the \1 parts of the code fit together"),
    # understand
    (r"M1 understand (.+?): what does.*", r"What does \1 do today?"),
    (r"small project: the AI reads ALL.*", "The project is small, so the AI reads all of it at once"),
    (r"big project: the AI reads.*", "The project is big, so the AI reads it part by part"),
    (r"(\d+) AI helpers work at the same time", r"\1 AI helpers work at the same time"),
    (r"checking (\d+) statements.*", r"Checking \1 sentences against the real code"),
    (r"(\d+) parts, \d+ links.*", r"Main parts of the program: \1"),
    (r"(\d+) capabilities.*", r"Found \1 things the program can do"),
    (r"final list .*?: (\d+) .*", r"The list is ready: the program does \1 things"),
    (r"(\d+) requirements; .*", r"Found \1 things the program does"),
    (r"(\d+) true, (\d+) corrected, (\d+) not shown.*", r"Checked: \1 are right, \2 corrected, \3 without proof"),
    (r"feature graph: (\d+) .*", r"Found the code line for \1 things"),
    (r"What the project does: (\d+) requirements \((\d+) proved.*", r"The program does \1 things; \2 are proved by the code"),
    (r"AI cost: .*price unknown.*", "The price of this AI is not known. The money limit counts it like gpt-5."),
    (r"AI cost: .*about (\$[\d.]+).*", r"AI cost of this part: about \1"),
    # ideas
    (r"M2 ideas for (\S+).*", r"What can \1 not do yet?"),
    (r"project kind: .*", "The task writer reads the code first"),
    (r"(\d+) missing thing\(s\).*", r"Found \1 things that are missing"),
    (r"(\d+) personas .*|stakeholders \(.*", "4 AI helpers think of new ideas, each alone"),
    (r"atlas: closest existing.*", "Compared the ideas with what the program can do already"),
    (r"(\d+) ideas; (\d+) repeat.*so (\d+) .*", r"\1 ideas. \2 are the same as another one. \3 are left."),
    (r"chosen: (\d+) idea.*", r"Chose the \1 best ideas, all different"),
    (r"ideas: (\d+) proposed, (\d+) duplicates; selected (\d+).*", r"\1 ideas, \3 chosen"),
    (r"idea check: (.+) -> missing", r"New idea, good: \1"),
    (r"idea check: (.+) -> \w+ \(dropped\)", r"Not new, so not used: \1"),
    (r"idea check: (.+) -> \w+", r"Partly new: \1"),
    (r"spec kept: ([\w-]+) .*", r"The task text was ready: \1"),
    (r"task text written: (.*)", r"Wrote the task: \1"),
    (r"the task text for '(.*)' never passed.*", r"The task '\1' did not get a good text. Another idea takes its place."),
    # write the answers
    (r"next step: build.*", "Next: write 2 answers and the tests. The helpers cannot see each other's work."),
    (r"(\d+) builders work at the same time.*", r"\1 AI helpers write at the same time"),
    (r"writing answer code ([12]).*", r"Writes answer \1 and sees nothing of the other helpers"),
    (r"writing the hidden tests.*", "Writes the secret tests and never sees an answer"),
    (r"(\d+) hidden tests, \d+ probe inputs, (\d+) point.*", r"The secret tests are ready: \1 tests. Unclear points in the task: \2."),
    (r"answer ready, changes (.*?); its own.*", r"The answer is ready. It changes: \1"),
    (r"its answer was built and checked.*", "This answer was made earlier, so it is used again"),
    (r"no answer passed the checks", "No good answer after all tries"),
    (r"looks at the project first.*", "Looks at the project first, before it answers"),
    (r"knows enough after.*|used all \d+ rounds.*", "Knows enough now and writes its answer"),
    (r"no look-up questions.*", "Looking at the project first is switched off"),
    (r"the look-up questions were not usable.*", "Its questions were not clear, so it answers with what it knows"),
    (r".*: asked before, the answer is already known", "Already knows this, so it does not look again"),
    # check
    (r"next step: evaluate.*", "Next: check the new work"),
    (r"M4 check:.*", "Do the answers work? Does everything old still work?"),
    (r"(\d+) hidden tests; 0 of them already.*", r"\1 secret tests are ready to use"),
    (r"(\d+) hidden tests; (\d+) of them already.*", r"\1 secret tests. \2 are too easy: they pass with no answer at all."),
    (r"(\d+)/(\d+) hidden tests pass; (\d+) old tests kept, (\d+) broken", r"\1 of \2 secret tests pass. Old tests: \3 still OK, \4 broken."),
    (r"probes: (\d+) of (\d+) inputs.*", r"Tried both answers \2 times. They said the same \1 times."),
    (r"(\d+) hidden test\(s\) fail with BOTH.*", r"\1 tests fail with both answers, so the tests are probably wrong, not the answers"),
    (r"(\d+) problem\(s\) only one answer has.*", r"One answer has \1 mistakes; the other one does not"),
    (r"(\d+) point\(s\) the task text does not settle.*", r"The task text is not clear at \1 points. It needs better words."),
    (r"(\d+) input\(s\) where the two answers.*", r"The 2 answers are different \1 times and no test checks it, so new tests are needed"),
    (r"the two answers are too alike.*", "The 2 answers look very much the same, so they are weaker proof"),
    (r"verdict: strong.*", "This task is good. Next: save it."),
    (r"verdict: evolve.*", "Not good yet. Next: fix the wrong part, then check again."),
    (r"verdict: rejected.*", "This task is not good enough. It stops here."),
    # fix and save
    (r"next step: repair.*", "Next: fix the part that is wrong"),
    (r"next step: judge.*", "Next: the task is good, so save it"),
    (r"M5 repair, round (\d+).*", r"Fixing, try \1"),
    (r"M5 repair: round (\d+) had added rules.*", r"Try \1 had added new rules by mistake. They are taken back"),
    (r"tester: (\d+) unclear point.*", r"Made \1 unclear points of the task text clear, before anyone writes an answer"),
    (r"M5 repair: nothing blocks.*", "Nothing is wrong any more"),
    (r"M5 repair: still blocked after (\d+).*", r"Not fixed after \1 tries, so this task is thrown away"),
    (r"(\d+) point\(s\) for the task text, (\d+) for the tests", r"To fix: \1 in the task text, \2 in the tests"),
    (r"repair \(wording\).*|\(wording\).*", "Makes the task text clearer. The meaning stays the same."),
    (r"repair \(tests\).*|\(tests\).*", "Fixes the tests and never sees the answers"),
    (r"task text updated \((\d+).*", r"The task text is clearer now (\1 changes)"),
    (r"tests updated \((\d+).*", r"The tests are fixed (\1 changes). Next: check again."),
    (r"the repaired tests did not pass.*", "The fixed tests are still not right"),
    (r"task finished: packed \(already packed in an earlier run.*",
     "Already finished in an earlier run: kept as it is (no AI, free)"),
    (r"task finished: packed", "This task is finished and saved"),
    (r"task finished: discarded", "This task was thrown away"),
    (r"task stopped: money limit.*", "This task stopped: the money limit is reached"),
    (r"task stopped: no internet.*", "This task stopped: no internet. Check the connection, then click New run and Go on."),
    (r"task stopped: .*? at build", "This task stopped while the answers were written"),
    (r"task stopped: .*", "This task stopped. Open the details to see why."),
    # every AI answer
    (r"plain code refused answer (\d+) of (\d+) \((\d+) .*", r"Try \1 of \2 has mistakes (\3). They must be fixed."),
    (r"asking again, with these.*", "Asks the AI again and shows it the mistakes"),
    (r"answer (\d+) passes every check, accepted", r"Answer \1 is right"),
    (r"no answer passed in (\d+) tries.*", r"No right answer after \1 tries. This part stops."),
    (r"an earlier saved answer still.*", "Uses a saved answer (free)"),
]
TOOLS = {"find": "Searched the code for: {}", "show": "Opened {}", "outline": "Looked at the parts of {}",
         "who_uses": "Checked what uses {}", "run_code": "Tried a small program to see what really happens",
         "run_test": "Ran a test of the project"}
WORDS: list[tuple[str, str]] = [
    (r"\bhidden test", "secret test"), (r"\bprobe inputs?\b", "try-outs"), (r"\bprobes?\b", "try-outs"),
    (r"\bplain code\b", "the checker"), (r"\banswer key\b", "answer"), (r"\brepositor(?:y|ies)\b|\brepo\b", "project"),
    (r"(?<![.\w])stdout\b", "the screen"), (r"(?<![.\w])stdin\b", "the keyboard"),
    (r"\bREPL\b|\brepl\b", "repeat mode"), (r"\bCLI\b", "command line"),
    (r"\bedge cases\b", "special cases"), (r"\bambiguit(?:y|ies)\b", "unclear points"), (r"\bimplements\b", "has"), (r"\bimplemented\b", "made"),
    (r"\bimplement\b", "make"), (r"\bimplementation\b", "code"),
    (r"\bwork orders?\b", "fix list"), (r"\bspecs?\b", "task text"), (r"\bpersonas?\b", "idea makers"),
    (r"\brequirements?\b", "rules"), (r"\bbatch(?:es|\(es\))?\b", "groups"), (r"\bthe atlas\b|\batlas\b", "the map"),
    (r"\bdocstrings?\b", "notes in the code"), (r"\bM1 understand\b", "Understand"), (r"\bM2 ideas\b", "Ideas"),
    (r"\bM3 build\b", "Write the answers"), (r"\bin one AI (?:call|request)\b", "at once"),
    (r"\bproof line\b|\bcode line\b", "line of code"), (r"\brounds? of questions\b", "rounds of looking things up"),
    (r"\(s\)", "s"),
]
SLUG = re.compile(r"\b[a-z0-9]+(?:-[a-z0-9]+){2,}\b")       # a task's file name: shown as words
_RULES = [(re.compile(p, re.S), r) for p, r in RULES]
_WORDS = [(re.compile(p), r) for p, r in WORDS]


def who(agent: str) -> str:
    return WHO.get(agent.split(":")[0], agent.replace("_", " "))


def task(slug: str) -> str:
    words = slug.replace("-", " ").strip()
    return words[:1].upper() + words[1:]


def words(text: str) -> str:
    """Hard words out, the sentence stays."""
    for p, r in _WORDS:
        text = p.sub(r, text)
    return text


def tool(label: str) -> str:
    name, _, arg = label.partition(" ")
    return TOOLS[name].format(re.sub(r":\d+-\d+$", "", arg) or "the project") if name in TOOLS else words(label)


def say(event: dict) -> str:
    """One story event in easy words (without who says it)."""
    text, agent = event.get("text", ""), event.get("agent", "")
    if event.get("kind") == "tool":
        return tool(text)
    asks = re.fullmatch(r"[\w:]+ asks: (.*)", text, re.S)          # older stories
    if asks:
        return tool(asks.group(1))
    if event.get("kind") == "ai":
        return text                          # the page and the screen draw AI calls themselves
    for a in (agent, *WHO):                  # "repair: asking again" -> "asking again"
        if a and re.match(rf"{re.escape(a)}(:\w+)?: ", text):
            text = text.split(": ", 1)[1]
            break
    if event.get("kind") != "think" or not event.get("note", "").startswith("round"):   # not the AI's own thoughts
        for p, r in _RULES:
            m = p.fullmatch(text)
            if m:
                return SLUG.sub(lambda s: s.group().replace("-", " "), m.expand(r))
    return words(text)


AI_LINE = re.compile(r"AI call (started|done|failed):\s+(.+?) \(([^)]+)\)(?:(?: in| after) (\d+) s)?.*?(?:about \$([\d.]+) \||$)", re.S)


def ai(text: str) -> str:
    """An AI call line for the screen: who, how long, how much."""
    if text.startswith("saved answer used"):
        return "used a saved AI answer (free)"
    m = AI_LINE.match(text)
    if not m:
        return words(text)
    what, name, model, secs, usd = m.groups()
    name = who(name.split()[0])
    if what == "started":
        return f"{name} asks the AI ({model}) ..."
    if what == "failed":
        return f"{name}: the AI ({model}) did not answer"
    return f"{name} got its answer" + (f" after {secs} s" if secs else "") + (f", about ${usd}" if usd else "")
