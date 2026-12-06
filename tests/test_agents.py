"""Agents with a pretend AI: the checker decides, bad answers are re-asked, failures are reported."""

import json

import pytest

from evobench.m1_reverse_engineering import analyst, reader
from evobench.shared.agent_runner import AgentRejectedError, ask_checked
from evobench.shared.llm.base import LLMResult
from evobench.shared.llm.errors import AIUnavailableError, classify, with_retry
from evobench.m1_reverse_engineering import architecture, req_sources
class FakeAI:
    """Hands out prepared replies in order and remembers every prompt it was sent."""

    provider, model = "fake", "fake-1"

    def __init__(self, *replies):
        self.replies = [r if isinstance(r, str) else json.dumps(r) for r in replies]
        self.prompts: list[str] = []

    def complete(self, prompt, *, system="", json_schema=None):
        self.prompts.append(prompt)
        return LLMResult(text=self.replies.pop(0), provider=self.provider, model=self.model,
                         input_tokens=10, output_tokens=5)


def _parts(modules_for_engine=("demo.core", "demo._util")):
    return [
        {"id": "entry", "name": "Public entry", "responsibility": "What users import.", "modules": ["demo"]},
        {"id": "engine", "name": "Engine", "responsibility": "Builds things.", "modules": list(modules_for_engine)},
        {"id": "values", "name": "Value types", "responsibility": "Turns text into numbers.",
         "modules": ["demo.types"]},
        {"id": "extra", "name": "Spare part", "responsibility": "Kept for the test.", "modules": []},
    ]


GOOD_SUMMARY = ("The entry part hands users the main names. The engine builds things from what the user "
                "gives it. Value types turn command-line text into numbers.")


GAPS = [{"component": "values", "description": f"There is no way to accept {what}."}
        for what in ("a percentage value", "a list of dates", "a file size")]


def test_gap_finder_must_name_real_missing_features(fake):
    from evobench.m2_opportunity import gap_finder

    parts = _parts()
    parts[3]["modules"] = ["demo._util"]
    parts[1]["modules"] = ["demo.core"]
    twin = analyst.run(FakeAI({"summary": GOOD_SUMMARY, "components": parts}), fake)
    assert twin.gaps == []                                                  # M1 says only what exists
    none = gap_finder.GapAnswer(gaps=[])
    assert any("missing user features" in p for p in gap_finder.check(twin, none))
    bad = gap_finder.GapAnswer(gaps=[{"component": "nope", "description": "The parser is not tested enough."}] * 3)
    text = "\n".join(gap_finder.check(twin, bad))
    assert "part that does not exist: 'nope'" in text and "is about tests" in text
    assert gap_finder.check(twin, gap_finder.GapAnswer(gaps=GAPS)) == []


def test_analyst_bad_answer_is_reasked_then_accepted(fake):
    bad = {"summary": GOOD_SUMMARY, "components": _parts(("demo.core",))}        # drops demo._util
    parts = _parts()
    parts[3]["modules"] = ["demo._util"]
    parts[1]["modules"] = ["demo.core"]
    good = {"summary": GOOD_SUMMARY, "components": parts}
    ai = FakeAI(bad, good)
    twin = analyst.run(ai, fake)
    assert [a.number for a in twin.record.attempts] == [1, 2] and twin.record.accepted
    assert any("module not in any part: demo._util" in p for p in twin.record.attempts[0].problems)
    assert "module not in any part: demo._util" in ai.prompts[1]          # the problems were sent back
    assert {(lk.source, lk.target) for lk in twin.links} >= {("entry", "engine"), ("engine", "values")}
    assert architecture.check_mermaid(architecture.mermaid_components(fake, twin.components)) == []
    assert "demo.core (" in analyst.facts(fake) and "uses inside functions: demo._util" in analyst.facts(fake)


def test_analyst_gives_up_after_three_tries(fake):
    bad = {"summary": "Too short.", "components": _parts()}
    with pytest.raises(AgentRejectedError) as err:
        analyst.run(FakeAI(bad, bad, bad), fake)
    record = err.value.record
    assert len(record.attempts) == 3 and not record.accepted
    problems = "\n".join(record.attempts[-1].problems)
    assert "summary must be" in problems


def test_invalid_json_counts_as_a_failed_attempt(fake):
    parts = _parts(("demo.core",))
    parts[3]["modules"] = ["demo._util"]
    good = {"summary": GOOD_SUMMARY, "components": parts}
    # ask_structured re-asks once itself on bad JSON, so two bad replies make one failed attempt
    ai = FakeAI("not json", "still not json", good)
    answer = ask_checked(ai, agent="analyst", system="", prompt="p", schema=analyst.AnalystAnswer,
                         check=lambda a: analyst.check(fake, a))
    assert len(answer.record.attempts) == 2 and "not valid JSON" in answer.record.attempts[0].problems[0]


def test_reader_summary_rejects_unknown_modules(fake):
    caps = [{"text": f"Capability {i}.", "modules": ["demo.core"]} for i in range(5)]
    bad = {"purpose": "A small demo library for building things.", "capabilities":
           caps[:4] + [{"text": "Ghost.", "modules": ["demo.ghost"]}]}
    good = {"purpose": "A small demo library for building things.", "capabilities": caps,
            "untested_areas": ["The secret helper."]}
    saved = reader.run_summary(FakeAI(bad, good), fake, "map")
    assert len(saved.record.attempts) == 2
    assert "does not exist: demo.ghost" in "\n".join(saved.record.attempts[0].problems)


def _sources(fake, tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "things.md").write_bytes(b"# Things\n\nA `Thing` has a size; see `make`.\n")
    return req_sources.collect(tmp_path, fake)


def test_reader_batches_keep_areas_together(fake, tmp_path):
    src = _sources(fake, tmp_path)
    groups = reader.batches(fake, src, max_chars=10**6)
    assert len(groups) == 1 and len(groups[0]) == len(src.items)
    small = reader.batches(fake, src, max_chars=200)
    assert sum(len(g) for g in small) == len(src.items) and len(small) > 1
    assert "[doc:things.md#L1] Things (docs/things.md:1)" in reader.render_item(src.by_id()["doc:things.md#L1"])


def test_reader_requirements_checked_merged_and_numbered(fake, tmp_path):
    src = _sources(fake, tmp_path)
    shown = [i.id for i in src.items]
    bad = {"requirements": [{"statement": "Things have a size.", "area": "demo.core", "cites": ["doc:other.md#L9"]}]}
    good = {"requirements": [
        {"statement": "A Thing has a size that make() sets.", "area": "demo.core",
         "cites": ["doc:things.md#L1", "docstring:demo.core:make"]},
        {"statement": "A thing has a size that make sets!", "area": "demo.core",   # same words: merged
         "cites": ["test:tests/test_core.py::test_make"]},
        {"statement": "NUMBER converts text to a float.", "area": "demo.types",
         "cites": ["test:tests/sub/test_number.py::test_constant"]},
    ]}
    reqs = reader.run_requirements(FakeAI(bad, good), fake, src)
    assert reqs.complete and reqs.batches == 1
    assert "not in this batch" in reqs.records[0].attempts[0].problems[0]
    assert [r.id for r in reqs.requirements] == ["REQ-0001", "REQ-0002"]
    first = reqs.requirements[0]
    assert first.cites == ["doc:things.md#L1", "docstring:demo.core:make", "test:tests/test_core.py::test_make"]
    assert reqs.uncited_items == len(shown) - 4
    md = reader.render_requirements_md(reqs, src)
    assert "**REQ-0001**" in md and "doc:things.md#L1 (docs/things.md:1)" in md


def test_reader_failed_batch_is_reported_not_lost(fake, tmp_path):
    src = _sources(fake, tmp_path)
    empty = {"requirements": []}
    reqs = reader.run_requirements(FakeAI(empty, empty, empty), fake, src)
    assert not reqs.complete and reqs.failed[0].batch == 1 and reqs.requirements == []
    assert "batch(es) failed" in reader.render_requirements_md(reqs, src)


def test_retry_only_when_busy():
    calls, waits = [], []

    def busy_then_ok():
        calls.append(1)
        if len(calls) < 3:
            raise RuntimeError("503 UNAVAILABLE high demand")
        return "ok"

    assert with_retry(busy_then_ok, sleep=waits.append) == "ok" and waits == [5, 15]

    def quota():
        raise RuntimeError("429 RESOURCE_EXHAUSTED ... generate_content_free_tier_requests, limit: 20")

    waits.clear()
    with pytest.raises(AIUnavailableError) as err:
        with_retry(quota, sleep=waits.append)
    assert err.value.reason == "no free quota" and waits == []   # no retry: it wastes the daily quota

    with pytest.raises(ValueError):
        with_retry(lambda: (_ for _ in ()).throw(ValueError("a bug")), sleep=waits.append)
    assert classify(RuntimeError("Your credit balance is too low"))[0] == "no credit"


def test_reader_cites_in_brackets_are_accepted():
    # DeepSeek copied the prompt's "[id]" style; the bare id must be what gets checked and saved.
    r = reader.ExistingRequirement(statement="x", area="core", cites=["[doc:a.md#L1]", " changelog:8.0#2 "])
    assert r.cites == ["doc:a.md#L1", "changelog:8.0#2"]


def test_private_names_mark_a_statement_internal():
    assert reader.is_internal("The _AtomicFile class uses realpath.")
    assert reader.is_internal("Helpers in click._compat detect the terminal.")
    assert not reader.is_internal("Context.__init__ accepts obj.")      # dunder = public protocol
    assert not reader.is_internal("An option can be marked deprecated.")
    assert not reader.is_internal("snake_case names stay as they are.")  # underscore inside a word


def test_gap_check_moves_gaps_that_already_exist():
    from evobench.m2_opportunity import gap_check
    from evobench.m1_reverse_engineering.analyst import ArchitectureTwin, Gap
    from evobench.shared.agent_runner import AgentRecord

    twin = ArchitectureTwin(project="p", commit="c" * 40, summary="s", components=[], links=[],
                            record=AgentRecord(agent="analyst", provider="x", model="y", accepted=True),
                            gaps=[Gap(component="core",
                                      description="No way to mark a command as deprecated with a warning."),
                                  Gap(component="types", description="No parameter type for IP addresses.")])
    reqs = reader.RequirementList(project="p", commit="c" * 40, requirements=[
        reader.Requirement(id="REQ-0001", statement="An option can be marked as deprecated and a warning is shown.",
                           area="core", cites=["doc:x"])])
    out = gap_check.check(twin, reqs)
    assert [g.description for g in out.gaps] == ["No parameter type for IP addresses."]
    assert out.gaps_likely_existing[0].evidence[0].startswith("REQ-0001")
    assert gap_check.check(out, reqs) == out   # running it again changes nothing


def _tiny_map(coverage=None):
    from evobench.m1_reverse_engineering.scanner import Class, Function, Module, ProjectMap
    fn = Function(id="p.shell:get_class", module="p.shell", qualname="get_class", kind="function",
                  signature="()", lineno=1, end_lineno=3, body_lineno=2, public=True)
    cls = Class(id="p.shell:PowerShellComplete", module="p.shell", qualname="PowerShellComplete",
                lineno=5, end_lineno=9, public=True)
    return ProjectMap(project="p", repository="o/p", commit="c" * 40, package="p", source_dir="src/p",
                      test_dir="tests", coverage=coverage,
                      modules=[Module(id="p.shell", path="src/p/shell.py", lines=9, public=True,
                                      classes=[cls], functions=[fn])])


def test_gap_check_name_rule_finds_a_public_class():
    from evobench.m2_opportunity import gap_check
    from evobench.m1_reverse_engineering.analyst import ArchitectureTwin, Gap
    from evobench.shared.agent_runner import AgentRecord

    assert {"powershell", "power", "shell", "complete"} <= gap_check.name_words("PowerShellComplete")
    twin = ArchitectureTwin(project="p", commit="c" * 40, summary="s", components=[], links=[],
                            record=AgentRecord(agent="analyst", provider="x", model="y", accepted=True),
                            gaps=[Gap(component="shell", description="No completion for PowerShell on Linux."),
                                  Gap(component="shell", description="No spinner for long tasks.")])
    reqs = reader.RequirementList(project="p", commit="c" * 40)
    out = gap_check.check(twin, reqs, _tiny_map())
    assert [g.description for g in out.gaps] == ["No spinner for long tasks."]
    assert out.gaps_likely_existing[0].evidence == ["name p.shell:PowerShellComplete (word: powershell)"]
    assert gap_check.check(out, reqs, _tiny_map()) == out
    # Without the project map only the requirement rule runs (the old behaviour).
    assert len(gap_check.check(twin, reqs).gaps) == 2


def test_requirement_labels():
    assert reader.label("The progressbar strip regression is fixed.") == "fix"
    assert reader.label("Option.flag_value no longer has a default value.") == "fix"
    assert reader.label("Chained completion works correctly.") == "vague"
    assert reader.label("The UNSET sentinel exists.") == "vague"
    assert reader.label("The Choice type accepts a fixed set of values.") == "feature"
    assert reader.label("The Editor class raises ClickException when the editor does not exist.") == "feature"


def test_analyst_facts_show_untested_functions():
    from evobench.m1_reverse_engineering.scanner import CoverageSummary, FunctionCoverage

    cov = CoverageSummary(tool="t", tests_passed=1, tests_failed=0, statements=2, covered=0,
                          functions={"p.shell:get_class": FunctionCoverage(statements=2, covered=0, tests=0)})
    text = analyst.facts(_tiny_map(cov))
    assert "tests run 0% of its code lines; public functions no test runs: get_class" in text
    assert "tests run" not in analyst.facts(_tiny_map())


def test_gap_check_ignores_long_overview_requirements():
    from evobench.m2_opportunity import gap_check
    from evobench.m1_reverse_engineering.analyst import ArchitectureTwin, Gap
    from evobench.shared.agent_runner import AgentRecord

    twin = ArchitectureTwin(project="p", commit="c" * 40, summary="s", components=[], links=[],
                            record=AgentRecord(agent="analyst", provider="x", model="y", accepted=True),
                            gaps=[Gap(component="ui",
                                      description="Add a utility to detect if the terminal supports true color.")])
    overview = ("Click provides utility functions for command line tools, such as terminal dimensions, ANSI colors, "
                "keyboard input, screen clearing, config paths, and launching apps or editors.")
    reqs = reader.RequirementList(project="p", commit="c" * 40, requirements=[
        reader.Requirement(id="REQ-0001", statement=overview, area="general", cites=["doc:x"])])
    assert len(gap_check.check(twin, reqs).gaps) == 1


def test_gap_verify_moves_only_gaps_the_reviewer_proves_with_shown_ids():
    from evobench.m2_opportunity import gap_check, gap_verify
    from evobench.m1_reverse_engineering.analyst import ArchitectureTwin, Gap
    from evobench.m1_reverse_engineering.architecture import Component
    from evobench.shared.agent_runner import AgentRecord

    twin = ArchitectureTwin(
        project="p", commit="c" * 40, summary="s", links=[],
        components=[Component(id="shell", name="Shell part", responsibility="r", modules=["p.shell"])],
        record=AgentRecord(agent="analyst", provider="x", model="y", accepted=True),
        gaps=[Gap(component="shell", description="Support dynamic completion for argument values from a callback."),
              Gap(component="shell", description="No spinner for long tasks.")])
    reqs = reader.RequirementList(project="p", commit="c" * 40, requirements=[
        reader.Requirement(id="REQ-0001", area="p.shell", cites=["doc:x"],
                           statement="Value completions can be customized by giving a shell_complete function.")])
    bad = {"reviews": [{"gap": 1, "verdict": "exists", "evidence": ["REQ-9999"], "reason": "It is there already."},
                       {"gap": 2, "verdict": "missing", "evidence": [], "reason": "Nothing shown does it."}]}
    good = {"reviews": [{"gap": 1, "verdict": "exists", "evidence": ["REQ-0001"], "reason": "shell_complete does it."},
                        {"gap": 2, "verdict": "missing", "evidence": [], "reason": "Nothing shown does it."}]}
    ai = FakeAI(bad, good)
    out, record = gap_verify.run(ai, twin, reqs, _tiny_map())
    assert "REQ-0001: Value completions" in ai.prompts[0]          # the candidate was shown
    assert "REQ-9999" in record.attempts[0].problems[0]              # an id not shown is rejected
    assert [g.description for g in out.gaps] == ["No spinner for long tasks."]
    moved = out.gaps_likely_existing[0]
    assert moved.by == "ai" and moved.evidence[0].startswith("REQ-0001")
    assert [r.verdict for r in out.gap_reviews] == ["exists", "missing"]
    # The plain word check, run again later, keeps the reviewer's result.
    assert gap_check.check(out, reqs, _tiny_map()).gaps_likely_existing[0].by == "ai"


def test_gateway_timeout_is_retried():
    assert classify(RuntimeError("Error code: 504 - 504.0 GatewayTimeout"))[0] == "busy"
    assert classify(RuntimeError("502 Bad Gateway"))[0] == "busy"
    assert classify(RuntimeError("Connection error."))[0] == "no internet"
    tries = []

    def gone():
        tries.append(1)
        if len(tries) < 3:
            raise RuntimeError("Connection error.")
        return "back"
    assert with_retry(gone, sleep=lambda s: None) == "back"          # the internet came back: the work goes on


def test_tests_may_not_replace_project_functions():
    import ast

    from evobench.m3_forward_engineering.roles import _patched_project_names

    src = ("import click\nfrom unittest import mock\n"
           "def test_a(monkeypatch):\n    monkeypatch.setattr(click, 'prompt', lambda *a: 1)\n"
           "def test_b(monkeypatch):\n    monkeypatch.setattr('click.termui.visible_prompt_func', input)\n"
           "def test_c():\n    with mock.patch('click.echo'):\n        pass\n"
           "def test_ok(monkeypatch):\n    monkeypatch.setattr('sys.argv', [])\n    monkeypatch.setenv('X', '1')\n")
    assert _patched_project_names(ast.parse(src), "click") == ["click.echo", "click.prompt",
                                                               "click.termui.visible_prompt_func"]
