"""About how much an AI call costs, and the running total of this run, for the progress lines on the screen.

Prices are the public list prices in US dollars per 1 million tokens (OpenAI, 2025). The company gateway can charge
another price, so the screen says "about". A model that is not listed shows tokens only. Thinking tokens of a reasoning
model (gpt-5) are counted and paid as output tokens.
"""

from __future__ import annotations

from threading import Lock

PER_MILLION = {                      # model -> (input, output)
    "gpt-5": (1.25, 10.00),
    "gpt-6.2-sol": (2.00, 10.00),    # short context (user's price list, 3 Dec 2026); long context: unknown
    "text-embedding-3-large": (0.13, 0.0),
    "claude-sonnet-5-5": (2.00, 10.00),          # Anthropic API (list price, checked 5 Dec 2026)
    "claude-opus-5-5": (4.00, 20.00),            # Anthropic API (list price, checked 5 Dec 2026)
    "claude-sonnet-5": (2.00, 10.00),            # Anthropic API: the fallback when Sonnet 5.5 declines
    # OpenRouter's public list, 4 Dec 2026
    "deepseek/deepseek-v4.1-flash": (0.0505, 0.48),
    "google/gemini-4-hydrogen": (1.50, 7.50),
    "anthropic/claude-sonnet-5.5": (2.00, 10.00),
    "anthropic/claude-haiku-5.5": (0.10, 0.50),
    "openai/gpt-6.2-sol": (2.00, 10.00),
}

CACHE_READ = {"claude-sonnet-5-5": 0.05, "claude-opus-5-5": 0.05}   # share of the input price; others 0.1
CACHE_WRITE = 1.25                                                     # 5-minute cache

_lock = Lock()
_total = {"calls": 0, "tokens": 0, "usd": 0.0, "unpriced": 0}


def cost(model: str, input_tokens: int, output_tokens: int, cache_write: int = 0, cache_read: int = 0) -> float | None:
    price = (0.0, 0.0) if model.endswith(":free") else PER_MILLION.get(model.lower())
    if price is None:
        return None
    cached = cache_write * CACHE_WRITE + cache_read * CACHE_READ.get(model.lower(), 0.1)
    return ((input_tokens + cached) * price[0] + output_tokens * price[1]) / 1_000_000


def add(model: str, input_tokens: int, output_tokens: int, cache_write: int = 0, cache_read: int = 0) -> str:
    """Counts one call and gives the text for the screen: this call, then the run so far."""
    usd = cost(model, input_tokens, output_tokens, cache_write, cache_read)
    input_tokens += cache_write + cache_read
    with _lock:
        _total["calls"] += 1
        _total["tokens"] += input_tokens + output_tokens
        _total["usd"] += usd or 0.0
        _total["unpriced"] += usd is None
        so_far = total_text()
    reuse = f", {cache_read:,} of them read from the prompt cache" if cache_read else ""
    here = f"{input_tokens + output_tokens:,} tokens (in {input_tokens:,}{reuse}, out {output_tokens:,})"
    return f"{here}, {'about $' + format(usd, '.3f') if usd is not None else 'price unknown'} | {so_far}"


def unpriced() -> int:
    """How many calls of this run have no known price (the money limit counts them at gpt-5's price)."""
    return _total["unpriced"]


def total_text() -> str:
    t = _total
    unpriced = f" + {t['unpriced']} call(s) without a price" if t["unpriced"] else ""
    return f"this run so far: {t['calls']} call(s), {t['tokens']:,} tokens, about ${t['usd']:.2f}{unpriced}"
