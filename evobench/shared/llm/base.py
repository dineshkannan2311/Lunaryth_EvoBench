"""The single "AI plug" every agent uses, whatever the provider behind it."""

from __future__ import annotations

import inspect
import json
import re
from dataclasses import dataclass
from typing import Protocol, TypeVar

from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)


@dataclass
class LLMResult:
    text: str
    provider: str
    model: str
    input_tokens: int = 0          # input not read from the prompt cache (Claude: after the cached part)
    output_tokens: int = 0
    cached: bool = False
    cache_write_tokens: int = 0    # Claude prompt cache: input written to the cache (1.25x the input price)
    cache_read_tokens: int = 0     # Claude prompt cache: input read from the cache (a small part of the price)


class LLMClient(Protocol):
    provider: str
    model: str

    def complete(self, prompt: str, *, system: str = "", json_schema: dict | None = None,
                 cache_at: tuple[int, ...] = ()) -> LLMResult:
        """Send one prompt; return the model's text. `json_schema` asks for JSON output. `cache_at`: places in
        the prompt where a part ends that will be sent again (prompt caching; only Claude uses it)."""
        ...


class StructuredOutputError(RuntimeError):
    pass


_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)


def extract_json(text: str) -> str:
    """Pull a JSON object out of a reply that may be wrapped in ``` fences or prose."""
    cleaned = _FENCE.sub("", text.strip())
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start == -1 or end == -1:
        raise StructuredOutputError("No JSON object found in model reply.")
    return cleaned[start : end + 1]


def send(client, prompt: str, *, system: str = "", json_schema: dict | None = None,
         cache_at: tuple[int, ...] = ()) -> LLMResult:
    """client.complete(), with the prompt-caching marks only for a client that takes them."""
    if cache_at and "cache_at" in inspect.signature(client.complete).parameters:
        return client.complete(prompt, system=system, json_schema=json_schema, cache_at=cache_at)
    return client.complete(prompt, system=system, json_schema=json_schema)


def ask_structured(client: LLMClient, prompt: str, schema: type[T], *, system: str = "",
                   cache_at: tuple[int, ...] = ()) -> tuple[T, LLMResult]:
    """Ask for JSON matching `schema`, validate it, and re-ask once with the error if invalid."""
    json_schema = schema.model_json_schema()
    instructions = (
        prompt
        + "\n\nReply with ONE JSON object only, matching this JSON Schema:\n"
        + json.dumps(json_schema)
    )
    result = send(client, instructions, system=system, json_schema=json_schema, cache_at=cache_at)
    try:
        return schema.model_validate_json(extract_json(result.text)), result
    except (ValidationError, StructuredOutputError) as err:
        retry = send(
            client,
            instructions
            + f"\n\nYour previous reply was invalid: {err}. Reply again with valid JSON only.",
            system=system,
            json_schema=json_schema,
            cache_at=cache_at,
        )
        try:
            return schema.model_validate_json(extract_json(retry.text)), retry
        except (ValidationError, StructuredOutputError) as err2:
            raise StructuredOutputError(f"Model did not return valid {schema.__name__}: {err2}") from err2
