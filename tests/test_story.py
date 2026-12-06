"""The factory's story: one line per event on the screen and in the story file, shown live by the orchestrator."""

import contextlib
import io
import json
from threading import Event

from evobench.shared import story
from evobench.shared.agent_runner import AgentRejectedError, ask_checked
from pydantic import BaseModel


def test_tell_writes_whole_lines_and_renders_them(tmp_path, monkeypatch):
    path = tmp_path / "s.jsonl"
    monkeypatch.setenv("EVOBENCH_STORY", str(path))
    monkeypatch.setenv("EVOBENCH_USAGE_TAG", "modulo")
    story.tell("think", "both answers fail the same way", more="- expected\n+ got")
    story.tell("weird", "unknown kinds become 'doing'", task="other")
    events = [json.loads(line) for line in path.read_bytes().decode().splitlines()]
    assert [(e["kind"], e["task"]) for e in events] == [("think", "modulo"), ("doing", "other")]
    shown = story.render(events[0])
    assert "?  [modulo] both answers fail the same way" in shown and "| - expected" in shown and "| + got" in shown

    out, stop = io.StringIO(), Event()
    stop.set()                                   # one round: prints what is there, then stops
    with open(path, "ab") as fh:
        fh.write(b'{"time": "1", "kind": "ai", "text": "half')   # a line still being written waits
    story.follow(path, stop, out)
    assert out.getvalue().count("\n") >= 2 and "half" not in out.getvalue()


class _A(BaseModel):
    x: int


class _AI:
    provider, model = "fake", "m"

    def __init__(self, *texts):
        self.texts = list(texts)

    def complete(self, prompt, system="", json_schema=None):
        from evobench.shared.llm.base import LLMResult

        return LLMResult(text=self.texts.pop(0), provider="fake", model="m", input_tokens=1, output_tokens=1)


def test_refused_answers_are_in_the_story(tmp_path, monkeypatch):
    path = tmp_path / "s.jsonl"
    monkeypatch.setenv("EVOBENCH_STORY", str(path))
    ask_checked(_AI('{"x": 1}', '{"x": 2}'), agent="tester", system="", prompt="p", schema=_A,
                check=lambda a: [] if a.x == 2 else ["x must be 2"])
    kinds = [(e["kind"], e["text"][:40]) for e in map(json.loads, path.read_bytes().decode().splitlines())]
    assert kinds[0] == ("problem", "tester: plain code refused answer 1 of 3")
    assert kinds[1][0] == "think" and kinds[2] == ("decide", "tester: answer 2 passes every check, acc")
    with contextlib.suppress(AgentRejectedError):
        ask_checked(_AI('{"x": 1}'), agent="dev", system="", prompt="p", schema=_A, check=lambda a: ["no"],
                    max_attempts=1)
    last = json.loads(path.read_bytes().decode().splitlines()[-1])
    assert last["kind"] == "problem" and "no answer passed in 1 tries" in last["text"]
