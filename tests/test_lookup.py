"""The look-up loop: the agent asks, plain code answers from the real project, the answers go into its task."""

import json

from evobench.shared import lookup
from evobench.shared.llm.base import LLMResult

CALC = '''"""Calculator."""


def add(a, b):
    return a + b


OPERATIONS = {"+": add}


def main():
    a = float(input("First number: "))
    print("Result:", OPERATIONS["+"](a, a))
'''

TEST = '''from calculator import add


def test_add():
    assert add(2, 3) == 5
'''


def _project(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    (root / "calculator.py").write_bytes(CALC.encode())
    (root / "test_calculator.py").write_bytes(TEST.encode())
    (tmp_path / "secret.txt").write_bytes(b"hidden answer key")
    return root


def test_plain_code_answers_each_kind_of_question(tmp_path, monkeypatch):
    _project(tmp_path)
    monkeypatch.chdir(tmp_path)
    root = lookup.Path("repo")            # a short path, as the factory gives (bug found in the first real run)
    ask = lambda tool, arg: lookup.answer(root, lookup.Question(tool=tool, arg=arg))  # noqa: E731
    assert "calculator.py:11: def main():" in ask("find", "def main")
    assert "11  def main():" in ask("show", "calculator.py:11-13")
    assert "def add" in ask("outline", "calculator.py") and "OPERATIONS = ..." in ask("outline", "calculator.py")
    assert "text search instead" in ask("who_uses", "add")
    ran = ask("run_code", "import io, sys\nsys.stdin = io.StringIO('2\\n')\nimport calculator\ncalculator.main()")
    assert "exit code 0" in ran and "First number: Result: 4.0" in ran      # the question IS printed by input()
    assert "1 passed" in ask("run_test", "test_calculator.py::test_add")
    # never outside the agent's own project copy
    assert "No file" in ask("show", "../secret.txt") and "No test" in ask("run_test", "../secret.txt")
    assert "Unknown tool" in ask("delete", "x")


class _AI:
    provider, model = "fake", "m"

    def __init__(self, *texts):
        self.texts, self.prompts = list(texts), []

    def complete(self, prompt, system="", json_schema=None):
        self.prompts.append(prompt)
        return LLMResult(text=self.texts.pop(0), provider="fake", model="m", input_tokens=1, output_tokens=1)


def test_the_agent_looks_learns_and_looks_again(tmp_path, monkeypatch):
    root = _project(tmp_path)
    story = tmp_path / "s.jsonl"
    monkeypatch.setenv("EVOBENCH_STORY", str(story))
    ai = _AI(json.dumps({"note": "I must see how main reads input.",
                         "questions": [{"tool": "find", "arg": "input(", "why": "where input is read"}]}),
             json.dumps({"note": "main reads one number; questions are printed.", "done": True}))
    notes = lookup.research(ai, agent="tester", prompt="TASK", root=root, rounds=3, task="t",
                            save=tmp_path / "out" / "lookups.json")
    assert "calculator.py:12:" in notes and notes.startswith("\n## What you looked up")
    assert ai.prompts[0].startswith("TASK") and "round 1 of 3" in ai.prompts[0]
    assert "calculator.py:12:" in ai.prompts[1]                 # round 2 sees the answer of round 1
    kinds = [json.loads(line)["kind"] for line in story.read_text().splitlines()]
    assert kinds == ["doing", "think", "tool", "think", "decide"]
    saved = json.loads((tmp_path / "out" / "lookups.json").read_text())
    assert saved[0]["questions"][0]["tool"] == "find" and len(saved) == 2


def test_switched_off_means_the_old_prompt(tmp_path):
    assert lookup.research(_AI(), agent="dev", prompt="TASK", root=tmp_path, rounds=0) == ""
