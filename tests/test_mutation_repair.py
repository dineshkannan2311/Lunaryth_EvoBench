"""Mutation testing and repair routing (plain code, no Docker)."""

import subprocess

from evobench.shared.agent_runner import AgentRecord
from evobench.m4_verification import mutation as mu
from evobench.m5_self_healing import repair as rp
from evobench.m3_forward_engineering import roles
from evobench.m4_verification.evaluate import Finding
from evobench.m3_forward_engineering.station import Edit
from evobench.shared.target import Target

KEY = '''def check(value, limit, strict=False):
    if value > limit and strict:
        raise ValueError("too big")
    if not value:
        return True
    return value in (1, 2)
'''


def _target():
    return Target(name="demo", repository="x/demo", repository_url="https://example.org/demo", base_tag="1",
                  base_commit="a" * 40, license="MIT", install="true")


def test_code_mutations_flip_only_added_lines():
    muts = dict(mu.code_mutations(KEY, added={2, 3, 4}))
    descs = " | ".join(muts)
    for expected in ["'>' -> '>='", "'and' -> 'or'", "drop the error (raise)", "drop 'not'", "negate if-condition"]:
        assert expected in descs, expected
    assert not any("line 6" in d for d in muts)                       # line 6 was not added by the key
    assert "if value >= limit and strict:" in muts["line 2: '>' -> '>='"]
    assert all(compile(t, "m", "exec") for t in muts.values())       # every mutant is valid Python


def test_added_lines_and_patch_round_trip(tmp_path):
    repo = tmp_path / "r"
    (repo / "src").mkdir(parents=True)
    (repo / "src" / "m.py").write_bytes(b"a = 1\nb = 2\n")
    for cmd in (["init", "-q"], ["add", "-A"], ["-c", "user.email=a@b", "-c", "user.name=a", "commit", "-qm", "b"]):
        subprocess.run(["git", "-C", str(repo), *cmd], check=True, capture_output=True)
    patch = mu.make_patch(repo, {"src/m.py": "a = 1\nx = 9\nb = 2\n", "src/new.py": "y = 1\n"})
    assert mu.added_lines(patch) == {"src/m.py": {2}, "src/new.py": {1}}
    check = subprocess.run(["git", "-C", str(repo), "apply", "--check", "-"], input=patch.encode(), capture_output=True)
    assert check.returncode == 0, check.stderr


def test_apply_in_memory_and_mutator_checks():
    files = {"src/m.py": KEY}
    changed, problems = mu.apply_in_memory(files, [Edit(path="src/m.py", search="> limit", replace=">= limit")])
    assert problems == [] and ">= limit" in changed["src/m.py"]
    _, problems = mu.apply_in_memory(files, [Edit(path="src/m.py", search="return", replace="x")])
    assert "appears 2 times" in problems[0]
    _, problems = mu.apply_in_memory(files, [Edit(path="src/m.py", search="return True", replace="return (")])
    assert "not valid Python" in problems[0]
    ans = mu.MutatorAnswer(
        mutants=[mu.RequirementMutant(requirement=1, bug="uses >= instead of >",
                                      edits=[Edit(path="src/m.py", search="> limit", replace=">= limit")])],
        cheats=[mu.Cheat(name="names-only", edits=[Edit(path="src/m.py", search="limit,", replace="limit, x=0,")])])
    text = "\n".join(mu.check_mutator(ans, 2, files, files))
    assert "no wrong version for: R2" in text and "exactly two cheats" in text


def _tester():
    return roles.TesterResult(mode="workspace", test_file="", probes="", coverage={"R1": ["test_a"], "R2": ["test_b"]},
                              record=AgentRecord(agent="tester", provider="m", model="m", accepted=True))


def _run(failing=(), probes=None):
    outcomes = {"tests/t.py::test_a": "passed", "tests/t.py::test_b": "passed"}
    for t in failing:
        outcomes[f"tests/t.py::{t}"] = "failed"
    return {"applied": True, "outcomes": outcomes, "probes": probes or {"probe_x": {"kind": "value", "value": "1"}}}


def test_assess_kills_triage_and_pass_bar():
    key_probes = {"developer": {"probe_x": {"kind": "value", "value": "1"}},
                  "alt_developer": {"probe_x": {"kind": "value", "value": "1"}}}
    mutants = [mu.Mutant(id="developer-code-01", kind="code", key="developer", description="flip"),
               mu.Mutant(id="developer-code-02", kind="code", key="developer", description="harmless"),
               mu.Mutant(id="developer-code-03", kind="code", key="developer", description="gap"),
               mu.Mutant(id="req-R1-01", kind="requirement", key="developer", requirement=1, description="R1 bug"),
               mu.Mutant(id="req-R2-02", kind="requirement", key="developer", requirement=2, description="R2 bug"),
               mu.Mutant(id="cheat-names-only", kind="cheat", key="base", description="names-only"),
               mu.Mutant(id="cheat-hardcoded-examples", kind="cheat", key="base", description="hardcoded")]
    runs = {"developer-code-01": _run(["test_a"]), "developer-code-02": _run(),
            "developer-code-03": _run(probes={"probe_x": {"kind": "value", "value": "2"}}),
            "req-R1-01": _run(["test_a"]), "req-R2-02": _run(["test_a"]),
            "cheat-names-only": _run(["test_a", "test_b"]), "cheat-hardcoded-examples": _run()}
    rep = mu.assess(mutants, runs, key_probes, _tester(), "developer", "s")
    by = {r.id: r for r in rep.results}
    assert by["developer-code-02"].triage == "likely-equivalent"
    assert by["developer-code-03"].triage == "test-gap" and by["developer-code-03"].probe_differences == ["probe_x"]
    assert by["req-R1-01"].killed_by_tagged_test and by["req-R2-02"].killed_by_tagged_test is False
    score = next(s for s in rep.code_scores if s.key == "developer")
    assert (score.killed, score.likely_equivalent) == (1, 1) and score.score == 0.5
    assert not rep.passed and rep.cheats_failed == "1/2"
    routes = [(f.route, f.source) for f in rep.findings]
    assert ("add-test", "mutation-code") in routes and ("add-test", "mutation-cheat") in routes
    assert ("note", "mutation-requirement") in routes


def test_plan_routes_and_hides_key_outputs():
    probes = 'def probe_x():\n    """R2: x."""\n    return 1\n'
    findings = [Finding(route="fix-wording", source="tester", requirements=[3], detail="Is it inclusive?"),
                Finding(route="add-test", source="probe", requirements=[2],
                        detail="probe_x: the two keys disagree (developer: '1'; alternative: '2')"),
                Finding(route="repair-tests", source="tests", detail="tests/t.py::test_q fails with BOTH keys"),
                Finding(route="builder-mistake", source="tests", detail="x"),
                Finding(route="note", source="p", detail="y")]
    wording, tests = rp.plan(findings, probes)
    assert [o.detail for o in wording] == ["Is it inclusive?"]
    assert len(tests) == 2 and "developer:" not in tests[0].detail and "def probe_x" in tests[0].evidence


OLD = "# Title\n\nIntro.\n\n## What to build\n\n1. One.\n2. Two.\n\n## Examples\n\nx\n"


def test_check_wording():
    orders = [rp.WorkOrder(number=1, route="fix-wording", detail="?")]
    ok = OLD.replace("2. Two.", "2. Two, inclusive.\n3. New rule.")
    assert rp.check_wording(OLD, ok, orders, [rp.Change(order=1, action="stated")]) == []
    fewer = OLD.replace("2. Two.\n", "")
    assert any("requirements were removed" in p for p in rp.check_wording(OLD, fewer, orders, []))
    bad = OLD.replace("# Title", "# Other").replace("2. Two.", "3. Two, see tests/test_x.py and _helper.")
    text = "\n".join(rp.check_wording(OLD, bad, orders, []))
    for expected in ["same title", "1, 2, 3", "do not mention tests", "no entry for point"]:
        assert expected in text, expected


def test_check_test_repair_blocks_unordered_removal():
    old = 'def test_a():\n    """R1: a."""\n\ndef test_b():\n    """R2: b."""\n'
    new = 'def test_a():\n    """R1, R2: a."""\n'
    probes = "\n".join(f'def probe_{i}():\n    """R1: p."""\n    return {i}\n' for i in range(8))
    orders = [rp.WorkOrder(number=1, route="add-test", detail="add")]
    problems, _, _ = rp.check_test_repair(old, new, probes, [], OLD, orders, [rp.Change(order=1, action="x")],
                                          _target())
    assert problems == ["tests removed without a work order: test_b"]
    orders.append(rp.WorkOrder(number=2, route="repair-tests", detail="tests/t.py::test_b fails with BOTH keys"))
    problems, _, _ = rp.check_test_repair(old, new, probes, [], OLD, orders, [rp.Change(order=1, action="x")],
                                          _target())
    assert problems == ["changes.json has no entry for work order(s) [2]"]


def test_known_limits_only_after_a_round_and_only_untested_tester_points():
    f = [Finding(route="fix-wording", source="tester", detail="symlink loops?"),
         Finding(route="fix-wording", source="probe", detail="keys disagree"),
         Finding(route="add-test", source="mutation-code", detail="gap")]
    assert rp.split_known_limits(f, rounds_done=0) == (f, [])
    blocking, limits = rp.split_known_limits(f, rounds_done=1)
    assert [x.detail for x in limits] == ["symlink loops?"] and len(blocking) == 2


def test_text_hygiene_catches_invisible_characters():
    from evobench.m4_verification.evaluate import text_hygiene

    assert text_hygiene("# T\n\nfine\ttext\n") == []
    problems = text_hygiene('# T\n\n7. followed by "\x08" here\n')
    assert len(problems) == 1 and "line 3" in problems[0] and "U+0008" in problems[0]
    orders = [rp.WorkOrder(number=1, route="fix-wording", detail="?")]
    bad = OLD.replace("2. Two.", "2. Two \x08.")
    assert any("U+0008" in p for p in rp.check_wording(OLD, bad, orders, [rp.Change(order=1, action="x")]))


def test_text_hygiene_catches_split_requirements_and_private_names():
    from evobench.m4_verification.evaluate import text_hygiene

    text = ("# T\n\n## What to build\n\n1. Uses `click.echo` and `click.secret_helper`.\n2. Joined with \"\n\" here.\n"
            "\n## Examples\n\n`click.New`\n")
    problems = text_hygiene(text, "click", {"echo"}, {"New"})
    assert any("requirement 2 is broken across lines" in p for p in problems)
    assert any("`click.secret_helper`" in p for p in problems)
    assert not any("click.echo`" in p or "click.New" in p for p in problems)


def test_survivors_caught_by_existing_tests_count_as_caught(monkeypatch):
    from evobench.m1_reverse_engineering import preflight
    from evobench.shared import sandbox
    rep = mu.MutationReport(slug="s", answer_key="developer", code_scores=[], requirement_mutants_killed="0/1",
                            cheats_failed="2/2", passed=False, results=[
                                mu.MutantResult(id="req-R3-01", kind="requirement", key="developer", requirement=3,
                                                description="breaks old help layout", status="survived"),
                                mu.MutantResult(id="cheat-names-only", kind="cheat", key="base",
                                                description="names-only", status="killed"),
                                mu.MutantResult(id="cheat-hardcoded-examples", kind="cheat", key="base",
                                                description="hardcoded", status="killed")],
                            findings=[Finding(route="add-test", source="mutation-requirement",
                                              detail="a wrong version passes every hidden test "
                                                     "(breaks old help layout)")])
    monkeypatch.setattr(preflight, "baseline", lambda target: ["tests/test_old.py::t"])
    monkeypatch.setattr(sandbox, "run_tests", lambda target, patch=None: sandbox.TestRun(
        {"tests/test_old.py::t": "failed"}, True, ""))
    out = mu.recheck_survivors(_target(), rep, {"req-R3-01": "patch"}, log=lambda *_: None)
    r = out.results[0]
    assert r.status == "killed" and r.triage == "caught by existing tests" and out.findings == []
    assert out.requirement_mutants_killed == "1/1" and out.passed


def test_text_hygiene_allows_indented_sub_points():
    """Lesson 3 Dec audit: indented sub-points under a requirement are normal text, not a broken line."""
    from evobench.m4_verification.evaluate import text_hygiene

    text = ("# T\n\n## What to build\n\n7. In this mode:\n   - Absolute input is fine.\n   - Only escaping fails.\n"
            "8. Next.\n")
    assert not any("broken across lines" in p for p in text_hygiene(text))


def test_vague_words_in_requirements():
    from evobench.m2_opportunity.stakeholder import vague_words

    assert vague_words("Invalid paths are handled gracefully, etc.") == ["etc.", "gracefully"]
    assert vague_words("Raises click.BadParameter with the message 'outside base'.") == []
    assert vague_words("A non-appropriate-looking name is fine") == []


def test_a_test_that_fails_on_the_correct_key_catches_nothing():
    key_probes = {k: {"probe_x": {"kind": "value", "value": "1"}} for k in ("developer", "alt_developer")}
    mutants = [mu.Mutant(id="req-R1-01", kind="requirement", key="developer", requirement=1, description="R1 bug"),
               mu.Mutant(id="cheat-names-only", kind="cheat", key="base", description="names-only")]
    runs = {"key-developer": _run(["test_a"]), "req-R1-01": _run(["test_a"]),
            "cheat-names-only": _run(["test_a", "test_b"])}
    rep = mu.assess(mutants, runs, key_probes, _tester(), "developer", "s")
    by = {r.id: r for r in rep.results}
    assert by["req-R1-01"].status == "survived"                                     # only the broken test failed
    assert by["cheat-names-only"].failing_tests == ["tests/t.py::test_b"]           # a healthy test caught it
