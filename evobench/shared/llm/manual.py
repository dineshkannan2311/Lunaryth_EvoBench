"""The "manual" provider: a person or a coding assistant answers instead of an AI API.

Used when no API is available. For each question the factory writes
    .cache/handoff/<id>.prompt.md     the system prompt, the question and the answer format
and stops with HandoffPending. Whoever acts as the agent writes
    .cache/handoff/<id>.answer.json   the answer (JSON)
and the run is repeated. The answer then goes through exactly the same plain-code checks as an
API answer, and into the replay cache, so the run can be repeated with no keys.

Declare honestly who answered: set `model` in the settings file to the real model used
(for example "claude-opus-5-5-via-claude-code"); it is recorded in every AgentRecord.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from evobench.shared.config import CACHE_DIR
from evobench.shared.llm.base import LLMResult
from evobench.shared.llm.errors import HandoffPending
from evobench.shared.textio import read_text, write_text


class ManualClient:
    provider = "manual"

    def __init__(self, model: str, temperature: float = 0.2, folder: str | Path | None = None):
        self.model = model
        self.temperature = temperature  # not used: kept for the same interface as the API clients
        self.folder = Path(folder) if folder else CACHE_DIR / "handoff"

    def _id(self, prompt: str, system: str, json_schema: dict | None) -> str:
        blob = json.dumps([self.model, system, prompt, json_schema], sort_keys=True)
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]

    def complete(self, prompt: str, *, system: str = "", json_schema: dict | None = None,
                 cache_at: tuple[int, ...] = ()) -> LLMResult:
        qid = self._id(prompt, system, json_schema)
        question = self.folder / f"{qid}.prompt.md"
        answer = self.folder / f"{qid}.answer.json"
        if answer.exists():
            return LLMResult(text=read_text(answer), provider=self.provider, model=self.model)
        self.folder.mkdir(parents=True, exist_ok=True)
        if not question.exists():
            schema = json.dumps(json_schema, indent=1) if json_schema else "(free text)"
            write_text(question, f"# Question {qid}\n\nWrite the answer as JSON to: {answer.name}\n\n"
                                 f"## System prompt\n\n{system}\n\n## Question\n\n{prompt}\n\n"
                                 f"## Answer format (JSON Schema)\n\n```json\n{schema}\n```\n")
        raise HandoffPending(question)
