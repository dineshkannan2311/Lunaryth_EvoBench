"""What went wrong with an AI call, in plain words, and whether waiting and retrying can help.

Only "busy" and "no internet" are worth retrying. Quota, credit, key and model errors never clear by waiting,
and on a free tier every retry uses up part of the daily request limit.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from pathlib import Path
from typing import TypeVar

T = TypeVar("T")

# Checked in this order; the first match wins.
REASONS: list[tuple[str, tuple[str, ...], str]] = [
    ("no free quota", ("free_tier",),
     "this key is on Google's FREE tier, which allows only a few requests per day for this model "
     "(or none). Turn on billing for the key's Google Cloud project"),
    ("no credit", ("credit balance is too low", "no credits remaining", "insufficient_quota",
                   "exceeded your current quota", "Error code: 402", "Insufficient credits"),
     "the account behind this key has no paid credit"),
    ("bad key", ("401", "invalid x-api-key", "API_KEY_INVALID", "Incorrect API key"), "the key was rejected"),
    ("unknown model", ("404", "not_found", "NOT_FOUND", "does not exist"), "this model id is not available to the key"),
    # 502/504/499: the company gateway timed out or closed a long answer (2 Dec); waiting and retrying helps.
    ("busy", ("503", "UNAVAILABLE", "overloaded", "high demand", "529", "429", "RESOURCE_EXHAUSTED",
              "502", "504", "Error code: 499", "GatewayTimeout", "Gateway Timeout", "BadGateway"),
     "the provider's servers are overloaded right now; try again later"),
    # 3 Dec: the internet was gone for a moment and 3 tasks stopped with a long error text
    ("no internet", ("Connection error", "getaddrinfo failed", "Name or service not known", "ConnectError"),
     "no connection to the AI service; check the internet or VPN, then run the same command again"),
]
WORTH_WAITING = ("busy", "no internet")

RETRY_WAITS = (5, 15, 30)  # seconds to wait before each retry of a busy server


class AIUnavailableError(RuntimeError):
    """The AI could not answer; `reason` says why in plain words."""

    def __init__(self, reason: str, meaning: str, raw: str):
        super().__init__(f"{reason}: {meaning}. ({raw[:300]})")
        self.reason = reason
        self.meaning = meaning


class HandoffPending(RuntimeError):
    """The manual provider wrote a question file and is waiting for its answer file."""

    def __init__(self, question: Path):
        super().__init__(f"waiting for an answer to {question}")
        self.question = question


def classify(err: BaseException) -> tuple[str, str]:
    text = str(err)
    for tag, signs, meaning in REASONS:
        if any(s in text for s in signs):
            return tag, meaning
    return "other", "see the error text"


def with_retry(call: Callable[[], T], *, waits: tuple[int, ...] = RETRY_WAITS,
               sleep: Callable[[float], None] = time.sleep, on_retry: Callable[[str], None] | None = None) -> T:
    """Runs call(); retries while the server is busy or the internet is gone. Other errors: AIUnavailableError."""
    for wait in (*waits, None):
        try:
            return call()
        except HandoffPending:
            raise  # not an AI error; its file name could even contain "503" by chance
        except Exception as err:
            tag, meaning = classify(err)
            if tag == "other":
                raise
            if tag not in WORTH_WAITING or wait is None:
                raise AIUnavailableError(tag, meaning, str(err)) from err
            if on_retry:
                on_retry(f"{tag}, retrying in {wait}s")
            sleep(wait)
    raise AssertionError("unreachable")
