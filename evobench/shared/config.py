"""Loads the model settings file and API keys.

Settings (which provider and model each agent uses) come from config/models.yaml.
Keys come only from environment variables, usually loaded from a local `.env` file.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel, Field

from evobench.shared.textio import read_text

# "manual": a person or coding assistant answers via files (see evobench/llm/manual.py); no key needed.
Provider = Literal["gemini", "claude", "openai", "deepseek", "openrouter", "manual"]

# alt_developer = the competing builder: a second answer key written blind, by a different route.
# Point it at another AI company in models.yaml for cross-vendor evidence (different blind spots).
# mutator = writes realistic wrong versions (one per requirement) and two cheat attempts; never sees the tests.
AGENTS = ("reader", "analyst", "stakeholder", "developer", "alt_developer", "tester", "mutator", "reviewer",
          "repair", "escalation")
# "escalation": the stronger model a developer gets ONE more try with after its own model failed every attempt
# (station.run). Only used when the settings file names it under agents; the switch is logged (escalation.json).

# Which environment variable holds the key for each provider.
KEY_ENV = {
    "gemini": "GEMINI_API_KEY",
    "claude": "ANTHROPIC_API_KEY",
    "openai": "OPENAI_API_KEY",
    "deepseek": "DEEPSEEK_KEY",  # also needs DEEPSEEK_ENDPOINT (the Azure gateway address)
    "openrouter": "OPENROUTER_KEY",
}

# The project folder (the one holding config/, .env and .cache/), so EvoBench works from any folder.
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_SETTINGS_FILE = PROJECT_ROOT / "config" / "models.yaml"
CACHE_DIR = PROJECT_ROOT / ".cache"


Effort = Literal["minimal", "low", "medium", "high"]   # how long a reasoning model (gpt-5) thinks before it answers


class ModelChoice(BaseModel):
    provider: Provider
    model: str
    temperature: float = 0.2
    effort: Effort | None = None    # None = the model's own default (gpt-5: medium); other models ignore it


class PartialChoice(BaseModel):
    provider: Provider | None = None
    model: str | None = None
    temperature: float | None = None
    effort: Effort | None = None


class Limits(BaseModel):
    max_steps_per_agent: int = 60
    max_cost_usd_per_run: float = 40.0
    max_repairs_per_task: int = 2


class Settings(BaseModel):
    default: ModelChoice
    agents: dict[str, PartialChoice] = Field(default_factory=dict)
    fairness_students: list[ModelChoice] = Field(default_factory=list)
    embedding: ModelChoice | None = None     # optional: search by meaning (m1 feature_index); None = word search
    limits: Limits = Field(default_factory=Limits)

    def for_agent(self, agent: str) -> ModelChoice:
        """The final provider/model/temperature for one agent, after overrides."""
        if agent not in AGENTS:
            raise ValueError(f"Unknown agent '{agent}'. Known agents: {', '.join(AGENTS)}")
        override = self.agents.get(agent, PartialChoice())
        if override.provider and override.provider != self.default.provider and not override.model:
            raise ValueError(
                f"Agent '{agent}' switches provider to '{override.provider}' but names no model. "
                "Add a model line for it in the settings file."
            )
        return ModelChoice(
            provider=override.provider or self.default.provider,
            model=override.model or self.default.model,
            temperature=(
                override.temperature
                if override.temperature is not None
                else self.default.temperature
            ),
            effort=override.effort or self.default.effort,
        )

    def providers_in_use(self) -> set[str]:
        used = {self.for_agent(a).provider for a in AGENTS}
        used |= {s.provider for s in self.fairness_students}
        return used

    def missing_keys(self) -> list[str]:
        """Environment variables that are needed by these settings but are empty."""
        return sorted(
            KEY_ENV[p] for p in self.providers_in_use() if p in KEY_ENV and not os.environ.get(KEY_ENV[p])
        )

    def declared_models(self) -> dict[str, dict]:
        """What every agent uses; saved with each run, as the rules require."""
        out = {a: self.for_agent(a).model_dump() for a in AGENTS}
        if self.embedding:
            out["embedding"] = self.embedding.model_dump()
        out["fairness_students"] = [s.model_dump() for s in self.fairness_students]
        return out


class MissingKeyError(RuntimeError):
    pass


def load_settings(path: str | Path | None = None, *, require_keys: bool = True) -> Settings:
    """Read .env and the settings file, then check that every needed key exists."""
    load_dotenv(PROJECT_ROOT / ".env", override=False)
    path = Path(path or os.environ.get("EVOBENCH_MODELS_FILE") or DEFAULT_SETTINGS_FILE)
    if not path.exists():
        raise FileNotFoundError(f"Settings file not found: {path}")
    settings = Settings.model_validate(yaml.safe_load(read_text(path)) or {})
    effort = os.environ.get("EVOBENCH_EFFORT", "").strip()
    if effort and effort not in ("minimal", "low", "medium", "high"):
        raise ValueError(f"EVOBENCH_EFFORT must be minimal, low, medium or high, not {effort!r}")
    if effort:      # the live page's "how long the AI thinks first" setting: every thinking model of the file
        for choice in [settings.default, *settings.agents.values()]:
            if choice.effort is not None or (choice.model or "").lower().startswith(("gpt-5", "gpt-6", "o1", "o3")):
                choice.effort = effort
    if require_keys:
        missing = settings.missing_keys()
        if missing:
            raise MissingKeyError(
                "These API keys are needed by your settings but are not set: "
                + ", ".join(missing)
                + ". Add them to your .env file (see .env.example) or change the provider in "
                + str(path)
                + "."
            )
    return settings


def api_key(provider: str) -> str:
    key = os.environ.get(KEY_ENV[provider], "")
    if not key:
        raise MissingKeyError(f"{KEY_ENV[provider]} is not set (needed for provider '{provider}').")
    return key
