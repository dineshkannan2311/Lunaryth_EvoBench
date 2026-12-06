"""Ask an agent, check its answer with plain code, and ask again with the problems if needed.

The AI never has the last word: `check` (plain code) decides whether an answer is accepted.
Every attempt is recorded, so a run can show exactly what was rejected and why.
"""

from __future__ import annotations

import json

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Generic, TypeVar

from pydantic import BaseModel, Field

from evobench.shared.llm.base import LLMClient, StructuredOutputError, ask_structured, extract_json
from evobench.shared.textio import read_text

T = TypeVar("T", bound=BaseModel)

# Each module keeps its own prompts in <module>/prompts/; names are unique across modules.
PROMPT_DIRS = sorted(Path(__file__).resolve().parent.parent.glob("*/prompts"))
MAX_ATTEMPTS = 3


class Attempt(BaseModel):
    number: int
    problems: list[str] = Field(default_factory=list)  # empty = accepted
    cached: bool = False                               # answer came from the replay cache
    input_tokens: int = 0
    output_tokens: int = 0
    reused: bool = False                               # a saved answer of an earlier try, passed today's checks


class AgentRecord(BaseModel):
    """What one agent call did: which model, how many tries, what was rejected."""
    agent: str
    provider: str
    model: str
    accepted: bool
    attempts: list[Attempt] = Field(default_factory=list)


@dataclass
class CheckedAnswer(Generic[T]):
    value: T                      # the accepted answer
    record: AgentRecord


class AgentRejectedError(RuntimeError):
    def __init__(self, record: AgentRecord):
        last = record.attempts[-1].problems if record.attempts else []
        super().__init__(f"{record.agent}: no acceptable answer after {len(record.attempts)} attempts; "
                         f"last problems: {last[:5]}")
        self.record = record


def load_prompt(name: str) -> str:
    for folder in PROMPT_DIRS:
        if (folder / f"{name}.md").exists():
            return read_text(folder / f"{name}.md")
    raise FileNotFoundError(f"No prompt named {name}.md in any module prompts folder")


def family_of(client, system: str, prompt: str, schema: type[BaseModel]) -> str:
    """The job's id: the cache key of its FIRST try (same text as ask_structured sends)."""
    json_schema = schema.model_json_schema()
    first = prompt + "\n\nReply with ONE JSON object only, matching this JSON Schema:\n" + json.dumps(json_schema)
    return client._key(first, system, json_schema)


def _reuse_saved(client, agent, system, prompt, schema, check, record):
    """Before any new call: a saved answer from an earlier try of the same job that passes TODAY's checks is used
    (free). Its record says so (reused=True), so the evidence stays honest."""
    if not hasattr(client, "family_answers"):
        return None
    client.family = family_of(client, system, prompt, schema)
    for saved in client.family_answers(client.family):
        try:
            value = schema.model_validate_json(extract_json(saved.text))
        except Exception:  # noqa: BLE001 - an unreadable old answer is simply not reused
            continue
        if not check(value):
            record.attempts.append(Attempt(number=1, cached=True, reused=True, input_tokens=saved.input_tokens,
                                           output_tokens=saved.output_tokens))
            record.accepted = True
            return CheckedAnswer(value=value, record=record)
    return None


def ask_checked(client: LLMClient, *, agent: str, system: str, prompt: str, schema: type[T],
                check: Callable[[T], list[str]], max_attempts: int = MAX_ATTEMPTS,
                shared: tuple[int, ...] = ()) -> CheckedAnswer[T]:
    """Asks until `check` returns no problems (or attempts run out). Raises AgentRejectedError then.
    A retry sends the same question again with the problems added at the END, so from then on the question itself
    is marked as a shared part (prompt caching); `shared`: places where a part ends that other questions also start
    with (then the first question is marked too)."""
    record = AgentRecord(agent=agent, provider=client.provider, model=client.model, accepted=False)
    from evobench.shared import story

    reused = _reuse_saved(client, agent, system, prompt, schema, check, record)
    if reused is not None:
        story.tell("skip", f"{agent}: an earlier saved answer still passes today's checks, so no new AI call (free)",
                   agent=agent)
        return reused
    feedback = ""
    for number in range(1, max_attempts + 1):
        try:
            # Prompt caching pays when the same long part is sent again: always where the caller says so (look-up
            # rounds share the brief), otherwise from the first retry on (a mark on every first question would add
            # 25% to its input whenever no retry follows).
            marks = tuple(sorted({*shared, len(prompt)})) if shared or number > 1 else ()
            value, result = ask_structured(client, prompt + feedback, schema, system=system, cache_at=marks)
            problems = check(value)
            usage = dict(cached=result.cached, input_tokens=result.input_tokens, output_tokens=result.output_tokens)
        except StructuredOutputError as err:
            value, problems, usage = None, [f"the reply was not valid JSON for the schema: {err}"], {}
        record.attempts.append(Attempt(number=number, problems=problems, **usage))
        if not problems and value is not None:
            record.accepted = True
            if number > 1:
                story.tell("decide", f"{agent}: answer {number} passes every check, accepted", agent=agent)
            return CheckedAnswer(value=value, record=record)
        story.tell("problem", f"{agent}: plain code refused answer {number} of {max_attempts} "
                              f"({len(problems)} problem{'s' * (len(problems) != 1)})", more="\n".join(problems[:12]),
                   agent=agent)
        if number < max_attempts:
            story.tell("think", f"{agent}: asking again, with these problems listed so the AI can fix them",
                       agent=agent)
        feedback = ("\n\nYour previous answer was rejected by an automatic checker. Fix ALL of these "
                    "problems and answer again in full:\n- " + "\n- ".join(problems[:30]))
    story.tell("problem", f"{agent}: no answer passed in {max_attempts} tries; this step stops here", agent=agent)
    raise AgentRejectedError(record)
