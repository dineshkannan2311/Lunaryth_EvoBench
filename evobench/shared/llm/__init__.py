"""Picks the right AI adapter from the settings file. Agents call `client_for(...)` only."""

from __future__ import annotations

import os

from evobench.shared.config import ModelChoice, Settings
from evobench.shared.llm.base import LLMClient, LLMResult, ask_structured
from evobench.shared.llm.cache import CachedClient

__all__ = ["client_for", "make_client", "ask_structured", "LLMClient", "LLMResult"]


def _raw_client(choice: ModelChoice) -> LLMClient:
    if choice.provider == "gemini":
        from evobench.shared.llm.gemini import GeminiClient

        return GeminiClient(choice.model, choice.temperature)
    if choice.provider == "claude":
        from evobench.shared.llm.claude import ClaudeClient

        return ClaudeClient(choice.model, choice.temperature)
    if choice.provider == "openai":
        from evobench.shared.llm.openai_client import OpenAIClient

        return OpenAIClient(choice.model, choice.temperature, choice.effort)
    if choice.provider == "deepseek":
        from evobench.shared.llm.deepseek_client import DeepSeekClient

        return DeepSeekClient(choice.model, choice.temperature, choice.effort)
    if choice.provider == "openrouter":
        from evobench.shared.llm.openrouter_client import OpenRouterClient

        return OpenRouterClient(choice.model, choice.temperature, choice.effort)
    if choice.provider == "manual":
        from evobench.shared.llm.manual import ManualClient

        return ManualClient(choice.model, choice.temperature)
    raise ValueError(f"Unknown provider: {choice.provider}")


def make_client(choice: ModelChoice, agent: str = "") -> CachedClient:
    """A cached client for one provider/model. In replay mode no key or network is needed."""
    replay = os.environ.get("EVOBENCH_LLM_MODE") == "replay"
    inner = None if replay else _raw_client(choice)
    return CachedClient(inner, choice.provider, choice.model, choice.temperature, agent=agent, effort=choice.effort)


def client_for(settings: Settings, agent: str) -> CachedClient:
    return make_client(settings.for_agent(agent), agent=agent)
