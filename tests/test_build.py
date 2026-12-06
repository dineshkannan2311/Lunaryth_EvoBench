"""Stage 3: workspaces, the builders' checks, API-mode edits, and the Evaluator's rules (no Docker)."""

import json
import subprocess

import pytest

from evobench.shared.agent_runner import AgentRecord
from evobench.m4_verification import evaluate as ev
from evobench.m3_forward_engineering import roles, station, workspace
from evobench.shared.config import ModelChoice, Settings
from evobench.shared.llm.base import LLMResult
from evobench.shared.target import Target

INSTRUCTION = """# Demo feature

Intro.

## What to build

1. `demo.add` accepts `strict`.
2. With `strict=True` a negative number fails
   with `ValueError`.
3. Otherwise unchanged.

## Examples

text
"""

TESTS = '''
import pytest

def test_strict_flag():
    """R1: the flag exists."""
    from demo import add
    assert add(1, 2, strict=False) == 3

class TestStrict:
    def test_negative(self):
        """R2, R3: negative numbers fail."""
        from demo import add
        with pytest.raises(ValueError):
            add(-1, 2, strict=True)
'''

PROBES = "\n".join(f'def probe_{i}():\n    """R{i % 3 + 1}: case {i}."""\n    return {i}\n' for i in range(8))


def _target():
    return Target(name="demo", repository="x/demo", repository_url="https://example.org/demo", base_tag="1",
                  base_commit="a" * 40, license="MIT", install="true")


@pytest.fixture
def repo(tmp_path):
    r = tmp_path / "repo"
    (r / "src" / "demo").mkdir(parents=True)
    (r / "src" / "demo" / "__init__.py").write_bytes(b"def add(a, b):\n    return a + b\n")
    (r / ".gitignore").write_bytes(b"__pycache__/\n")
    for cmd in (["init", "-q"], ["add", "-A"], ["-c", "user.email=a@b", "-c", "user.name=a", "commit", "-qm", "base"]):
        subprocess.run(["git", "-C", str(r), *cmd], check=True, capture_output=True)
    return r


def test_requirements_of_reads_numbered_list_with_continuations():
    reqs = roles.requirements_of(INSTRUCTION)
    assert len(reqs) == 3 and reqs[1] == "With `strict=True` a negative number fails with `ValueError`."


def test_check_tests_accepts_traceable_tests_and_probes():
    problems, coverage, tags = roles.check_tests(TESTS, PROBES, [], 3, _target())
    assert problems == []
    assert coverage == {"R1": ["test_strict_flag"], "R2": ["TestStrict::test_negative"],
                        "R3": ["TestStrict::test_negative"]}
    assert len(tags) == 8


def test_check_tests_catches_missing_tags_uncovered_and_nondeterminism():
    bad_tests = 'import demo._util\n\ndef test_a():\n    """no tag"""\n\ndef test_b():\n    """R7: out of range"""\n'
    bad_probes = "import tempfile\n\ndef probe_a(x):\n    return 1\n"
    amb = [roles.Ambiguity(requirements=[9], question="?")]
    problems, _, _ = roles.check_tests(bad_tests, bad_probes, amb, 3, _target())
    text = "\n".join(problems)
    for expected in ["test test_a: the docstring must start", "R7 does not exist",
                     "requirements with no test: R1, R2, R3",
                     "private import demo._util", "must define 8 to 40", "probe probe_a must take no parameters",
                     "deterministic and offline", "unclear point 1: R9 does not exist"]:
        assert expected in text, expected


def test_diff_and_check_patch(repo):
    t = _target()
    assert roles.check_patch(workspace.diff(repo), repo, t) == ["the change is empty: no file under src/ was modified"]
    (repo / "src" / "demo" / "__init__.py").write_bytes(b"def add(a, b, *, strict=False):\n    return a + b\n")
    (repo / "src" / "demo" / "extra.py").write_bytes(b"X = 1\n")
    (repo / "tests").mkdir()
    (repo / "tests" / "test_new.py").write_bytes(b"def test_x(:\n")
    patch = workspace.diff(repo)
    assert workspace.changed_files(patch) == ["src/demo/__init__.py", "src/demo/extra.py", "tests/test_new.py"]
    problems = roles.check_patch(patch, repo, t)
    assert problems == ["only source files under src/ may change; you changed tests/test_new.py"]
    (repo / "src" / "demo" / "extra.py").write_bytes(b"X = (\n")
    assert any("not valid Python" in p for p in roles.check_patch(workspace.diff(repo), repo, t))


def test_apply_edits(repo):
    ans = station.EditsAnswer(approach="a", edits=[
        station.Edit(path="src/demo/__init__.py", search="def add(a, b):", replace="def add(a, b, *, strict=False):"),
        station.Edit(path="src/demo/__init__.py", search="nothing like this", replace="x"),
        station.Edit(path="../outside.py", search="a", replace="b")],
        new_files={"src/demo/helper.py": "Y = 2\n", "src/demo/__init__.py": "dup"})
    problems = station.apply_edits(repo, ans)
    assert len(problems) == 3 and "appears 0 times" in problems[0] and "relative inside" in problems[1]
    assert "already exists" in problems[2]
    assert "strict=False" in (repo / "src" / "demo" / "__init__.py").read_text()
    assert (repo / "src" / "demo" / "helper.py").read_bytes() == b"Y = 2\n"


class FakeAI:
    provider, model = "fake", "fake-1"

    def __init__(self, *replies):
        self.replies = [json.dumps(r) for r in replies]

    def complete(self, prompt, *, system="", json_schema=None):
        return LLMResult(text=self.replies.pop(0), provider=self.provider, model=self.model)


def test_api_developer_retries_until_the_edit_applies(repo, monkeypatch):
    t = _target().model_copy(update={"base_commit": subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()})
    folder = repo.parent
    (folder / "out").mkdir()
    wrong = {"approach": "x", "edits": [{"path": "src/demo/__init__.py", "search": "missing", "replace": "y"}]}
    right = {"approach": "keyword flag", "edits": [{"path": "src/demo/__init__.py", "search": "def add(a, b):",
                                                   "replace": "def add(a, b, *, strict=False):"}]}
    monkeypatch.setattr(station, "client_for", lambda settings, role: FakeAI(wrong, right))
    monkeypatch.setattr(station, "import_problems", lambda repo, target: [])     # needs Docker and a real project
    res = station._api_developer("alt_developer", folder, t, None, "brief")
    assert res.mode == "api" and res.files == ["src/demo/__init__.py"] and "strict=False" in res.patch
    assert [len(a.problems) > 0 for a in res.record.attempts] == [True, False]


def _dev(role, patch, provider="manual", model="claude-opus-5-5-via-claude-code"):
    return roles.DeveloperResult(role=role, mode="workspace", approach="", patch=patch,
                                 files=workspace.changed_files(patch),
                                 record=AgentRecord(agent=role, provider=provider, model=model, accepted=True))


PATCH_A = ("diff --git a/src/demo/core.py b/src/demo/core.py\n@@ -1,2 +1,3 @@ def add(a, b):\n"
           "+    if a < 0 and strict:\n")
PATCH_B = ("diff --git a/src/demo/check.py b/src/demo/check.py\n@@ -0,0 +1,4 @@\n+def _check(a):\n"
           "+    for x in a:\n+        pass\n+    return a\n")


def test_size_and_diversity():
    assert ev.size(PATCH_A) == (1, 0, 2)
    d = ev.diversity(_dev("developer", PATCH_A), _dev("alt_developer", PATCH_B, "gemini", "gemini-3.8-flash"))
    assert d.files_overlap == 0 and d.functions_overlap == 0 and d.score > 0.6 and d.cross_vendor
    same = ev.diversity(_dev("developer", PATCH_A), _dev("alt_developer", PATCH_A))
    assert same.score == 0 and not same.cross_vendor


def _tester(ambiguities=()):
    return roles.TesterResult(mode="workspace", test_file="", probes="", ambiguities=list(ambiguities),
                              coverage={"R1": ["test_a"], "R2": ["test_b"], "R3": ["test_c"]},
                              probe_tags={"probe_x": [2], "probe_y": [3], "probe_z": [0]},
                              record=AgentRecord(agent="tester", provider="m", model="m", accepted=True))


def _report(role, failed=(), broken=(), added=5):
    feature = {f"tests/test_task_feature.py::test_{n}": "passed" for n in "abc"}
    for t in failed:
        feature[f"tests/test_task_feature.py::test_{t}"] = "failed"
    return ev.KeyReport(role=role, provider="manual", model="m", applied=True, feature=feature,
                        feature_failed=[f"tests/test_task_feature.py::test_{t}" for t in failed],
                        existing_broken=list(broken), lines_added=added)


def _evaluation(dev, alt, diffs=None, passing=()):
    return ev.Evaluation(slug="s", keys={"developer": dev, "alt_developer": alt}, feature_tests=3,
                         passing_without_feature=list(passing), probe_differences=diffs or {},
                         diversity=ev.Diversity(files_overlap=0, functions_overlap=0, text_similarity=0, score=1,
                                                cross_vendor=False))


def test_rules_both_pass_simpler_wins_and_strong():
    out = ev.decide(_evaluation(_report("developer", added=9), _report("alt_developer", added=4)),
                    None, None, _tester())
    assert out.answer_key == "alt_developer" and out.verdict == "strong" and out.findings == []


def test_rules_route_every_kind_of_finding():
    diffs = {"probe_x": {"developer": "1", "alt_developer": "2"}, "probe_y": {"developer": "1", "alt_developer": "3"},
             "probe_z": {"developer": "a", "alt_developer": "b"}}
    out = ev.decide(_evaluation(_report("developer", failed=["a", "b"]), _report("alt_developer", failed=["a"]),
                                diffs, passing=["tests/test_task_feature.py::test_c"]),
                    None, None, _tester([roles.Ambiguity(requirements=[3], question="Is it inclusive?")]))
    routes = {(f.route, f.detail.split(" ")[0]) for f in out.findings}
    assert ("repair-tests", "tests/test_task_feature.py::test_c") in routes      # passes without the feature
    assert ("repair-tests", "tests/test_task_feature.py::test_a") in routes      # fails with both keys
    assert ("builder-mistake", "tests/test_task_feature.py::test_b") in routes   # only one key fails, R2 is clear
    assert ("add-test", "probe_x:") in routes                                    # R2 clear: tests missed it
    assert ("fix-wording", "probe_y:") in routes                                 # R3 flagged unclear
    assert ("fix-wording", "probe_z:") in routes                                 # no requirement covers it
    assert ("fix-wording", "Is") in routes                                       # the Tester's unclear point
    # test_a fails with both keys (suspect test), so only test_b counts: the alternative key is chosen
    assert out.answer_key == "alt_developer" and out.verdict == "evolve"


def test_rules_one_key_passes():
    out = ev.decide(_evaluation(_report("developer", broken=["tests/test_x.py::t"]), _report("alt_developer")),
                    None, None, _tester())
    assert out.answer_key == "alt_developer" and out.verdict == "evolve"
    assert any(f.route == "builder-mistake" and "breaks existing test" in f.detail for f in out.findings)


def test_brief_and_settings_know_the_alternative_developer():
    t = _target()
    b = roles.brief("alt_developer", t, INSTRUCTION, "HOW")
    assert "Route B" in b and "HOW" in b and "# Demo feature" in b and "hidden tests" in b
    tb = roles.brief("tester", t, INSTRUCTION, "")
    assert "R1 to R3" in tb and '{"requirements": [3, 4]' in tb
    s = Settings(default=ModelChoice(provider="manual", model="m"),
                 agents={"alt_developer": {"provider": "gemini", "model": "gemini-3.8-flash"}})
    assert s.for_agent("alt_developer").provider == "gemini" and s.for_agent("developer").provider == "manual"
    assert ev.vendor("manual", "claude-opus-5-5-via-claude-code") == "claude"


def test_low_diversity_asks_for_one_rebuild_then_only_notes():
    def low(alt_round):
        e = _evaluation(_report("developer"), _report("alt_developer"))
        e.diversity.score, e.alt_round = 0.2, alt_round
        return ev.decide(e, None, None, _tester())

    first = low(1)
    assert [f.route for f in first.findings] == ["rebuild-alternative"]
    assert first.verdict == "strong" and first.answer_key == "developer"   # never blocks a valid task
    second = low(2)
    assert [f.route for f in second.findings] == ["note"] and "different AI company" in second.findings[0].detail


def test_routes_are_strict_and_rebuild_counts_rounds(tmp_path, repo):
    assert "NO new functions" in roles.ROUTES["developer"] and "module-level" in roles.ROUTES["alt_developer"]
    t = _target().model_copy(update={"base_commit": subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()})
    cache = tmp_path / "cache"
    first = workspace.prepare(t, "s", "alt_developer", "b1", {}, [], source=repo, cache_dir=cache)
    (first / "result.json").write_text("{}")
    assert workspace.load_info(first).round == 1
    again = workspace.prepare(t, "s", "alt_developer", "b2", {}, [], source=repo, cache_dir=cache, fresh=True)
    assert workspace.load_info(again).round == 2 and not (again / "result.json").exists()
    strict = roles.brief("alt_developer", t, INSTRUCTION, "", strict=True)
    assert "too similar" in strict and "too similar" not in roles.brief("developer", t, INSTRUCTION, "", strict=False)


def test_a_test_both_keys_fail_is_not_held_against_them():
    out = ev.decide(_evaluation(_report("developer", failed=["a"]), _report("alt_developer", failed=["a"])),
                    None, None, _tester())
    assert out.answer_key == "developer" and out.verdict == "evolve"
    assert any(f.route == "repair-tests" for f in out.findings)
    assert "some tests must be repaired before packing" in out.reasons
