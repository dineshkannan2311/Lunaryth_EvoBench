"""Manual mode: questions go to files, answers come back from files, the same checks apply."""

import json

import pytest

from evobench.m1_reverse_engineering import reader
from evobench.shared.config import load_settings
from evobench.shared.llm.cache import CachedClient
from evobench.shared.llm.errors import HandoffPending, with_retry
from evobench.shared.llm.manual import ManualClient
from evobench.m1_reverse_engineering import req_sources
def test_question_file_then_answer_file(tmp_path):
    ai = ManualClient("claude-opus-5-5-via-claude-code", folder=tmp_path)
    with pytest.raises(HandoffPending) as wait:
        ai.complete("What is 2+2?", system="Be brief.", json_schema={"type": "object"})
    question = wait.value.question
    text = question.read_text(encoding="utf-8")
    assert "Be brief." in text and "What is 2+2?" in text and '"type": "object"' in text
    answer = question.with_name(question.name.replace(".prompt.md", ".answer.json"))
    assert answer.name in text                                     # the file tells you where to answer
    answer.write_text('{"value": 4}', encoding="utf-8")
    result = ai.complete("What is 2+2?", system="Be brief.", json_schema={"type": "object"})
    assert json.loads(result.text) == {"value": 4} and result.provider == "manual"


def test_pending_is_never_retried_or_classified(tmp_path):
    waits = []
    err = HandoffPending(tmp_path / "503-429-404.prompt.md")      # digits that look like AI errors
    with pytest.raises(HandoffPending):
        with_retry(lambda: (_ for _ in ()).throw(err), sleep=waits.append)
    assert waits == []


def test_answers_go_into_the_replay_cache(tmp_path):
    ai = ManualClient("m", folder=tmp_path / "handoff")
    cached = CachedClient(ai, "manual", "m", 0.2, db_path=tmp_path / "llm.sqlite")
    with pytest.raises(HandoffPending) as wait:
        cached.complete("q")
    q = wait.value.question
    q.with_name(q.name.replace(".prompt.md", ".answer.json")).write_text('{"ok": true}', encoding="utf-8")
    assert cached.complete("q").text == '{"ok": true}'
    replay = CachedClient(None, "manual", "m", 0.2, db_path=tmp_path / "llm.sqlite", mode="replay")
    assert replay.complete("q").cached                              # no files and no AI needed now


def test_waiting_batch_does_not_stop_the_others(fake, tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "things.md").write_bytes(b"# Things\n\nA `Thing` has a size; see `make`.\n")
    src = req_sources.collect(tmp_path, fake)
    ai = ManualClient("m", folder=tmp_path / "handoff")
    reqs = reader.run_requirements(ai, fake, src, max_chars=400)
    assert reqs.batches > 1 and len(reqs.pending) == reqs.batches   # every batch asked in one run
    assert not reqs.complete and reqs.requirements == []
    assert len(list((tmp_path / "handoff").glob("*.prompt.md"))) == reqs.batches


def test_manual_settings_need_no_key(tmp_path, monkeypatch):
    for k in ("GEMINI_API_KEY", "ANTHROPIC_API_KEY", "OPENAI_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr("evobench.shared.config.PROJECT_ROOT", tmp_path)
    p = tmp_path / "m.yaml"
    p.write_text("default: {provider: manual, model: claude-opus-5-5-via-claude-code}\n", encoding="utf-8")
    s = load_settings(p, require_keys=True)
    assert s.for_agent("analyst").provider == "manual" and s.missing_keys() == []
