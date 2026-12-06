"""Prompt caching (5 Dec): a shared first part sent again is marked for Anthropic's cache; prices know the cache."""
from types import SimpleNamespace

from pydantic import BaseModel

from evobench.shared import agent_runner
from evobench.shared.llm import claude, prices
from evobench.shared.llm.base import LLMResult


def _client():
    c = claude.ClaudeClient.__new__(claude.ClaudeClient)
    c.model = "claude-sonnet-5-5"
    return c


def test_short_questions_are_sent_as_before():
    assert _client()._content("short question", (5,)) == "short question"


def test_the_shared_part_gets_the_cache_marker_and_the_text_is_unchanged():
    brief, tail = "B" * 3000, "\nproblems to fix"
    blocks = _client()._content(brief + tail, (len(brief),))
    assert [b["text"] for b in blocks] == [brief, tail]
    assert blocks[0]["cache_control"] == {"type": "ephemeral"} and "cache_control" not in blocks[1]


def test_a_first_part_marked_before_is_split_off_again():
    c, brief = _client(), "B" * 3000
    c._content(brief + "\nround 1", (len(brief),))            # a look-up round marks the brief
    blocks = c._content(brief + "\nfinal notes", ())          # the final answer starts with the same brief
    assert blocks[0]["text"] == brief and blocks[0]["cache_control"]


def test_prices_count_cache_writes_and_reads():
    m = 1_000_000
    assert prices.cost("claude-sonnet-5-5", 0, 0, cache_read=m) == 0.10        # 0.05 x $2
    assert prices.cost("claude-sonnet-5-5", 0, 0, cache_write=m) == 2.50       # 1.25 x $2
    assert prices.cost("claude-sonnet-5-5", m, 0) == 2.00                      # no cache: as before


def test_a_retry_marks_the_original_question_as_shared():
    seen = []

    class Answer(BaseModel):
        x: int

    class Fake:
        provider, model = "claude", "claude-sonnet-5-5"

        def complete(self, prompt, *, system="", json_schema=None, cache_at=()):
            seen.append((prompt, cache_at))
            return LLMResult(text=f'{{"x": {len(seen)}}}', provider="claude", model=self.model)

    got = agent_runner.ask_checked(Fake(), agent="t", system="", prompt="Q" * 50, schema=Answer,
                                   check=lambda a: [] if a.x == 2 else ["x must be 2"])
    assert got.value.x == 2
    assert seen[0][1] == () and seen[1][1] == (50,)            # from the retry on, the question is the shared part
    assert seen[1][0].startswith("Q" * 50) and "x must be 2" in seen[1][0]


def test_clients_without_the_option_still_work():
    class Old:
        provider, model = "x", "y"

        def complete(self, prompt, *, system="", json_schema=None):
            return SimpleNamespace(text='{"x": 1}', cached=False, input_tokens=0, output_tokens=0)

    class Answer(BaseModel):
        x: int

    assert agent_runner.ask_checked(Old(), agent="t", system="", prompt="Q", schema=Answer,
                                    check=lambda a: []).value.x == 1


def test_a_caller_that_shares_a_brief_marks_the_first_question_too():
    seen = []

    class Answer(BaseModel):
        x: int

    class Fake:
        provider, model = "claude", "claude-sonnet-5-5"

        def complete(self, prompt, *, system="", json_schema=None, cache_at=()):
            seen.append(cache_at)
            return LLMResult(text='{"x": 1}', provider="claude", model=self.model)

    agent_runner.ask_checked(Fake(), agent="t", system="", prompt="B" * 40 + "round 1", schema=Answer,
                             check=lambda a: [], shared=(40,))
    assert seen == [(40, 47)]
