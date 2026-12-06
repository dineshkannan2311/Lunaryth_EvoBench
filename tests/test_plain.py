"""Simple words for the story: no technical words on the screen while the factory works."""

from evobench.shared import plain, story


def test_known_sentences_have_an_easy_sentence():
    say = lambda text, **kw: plain.say({"kind": "found", "text": text, **kw})  # noqa: E731
    assert say("verdict: evolve; answer key: developer. next: repair") == (
        "Not good yet. Next: fix the wrong part, then check again.")
    assert say("alt_developer: 6/13 hidden tests pass; 5 old tests kept, 0 broken", agent="alt_developer") == (
        "6 of 13 secret tests pass. Old tests: 5 still OK, 0 broken.")
    assert say("spec kept: repeat-mode-with-repl-flag (exists)") == (
        "The task text was ready: repeat mode with repl flag")
    assert plain.say({"kind": "tool", "text": "show calculator.py:1-200"}) == "Opened calculator.py"


def test_the_ais_own_thoughts_keep_their_sentences():
    e = {"kind": "think", "note": "round 1 of 2", "text": "I check the repository first."}
    assert plain.say(e) == "I check the project first."


def test_the_screen_uses_simple_words_unless_exact(monkeypatch):
    e = {"time": "10:00:00", "kind": "ai", "stage": "M5", "task": "", "agent": "repair",
         "text": "AI call done:    repair (gpt-5) in 8 s, 2,568 tokens (in 2,374, out 194), about $0.005 | this run"}
    monkeypatch.delenv("EVOBENCH_WORDS", raising=False)
    assert "Fixer got its answer after 8 s, about $0.005" in story.render(e)
    monkeypatch.setenv("EVOBENCH_WORDS", "exact")
    assert "2,568 tokens" in story.render(e)
