"""Station 2, "understand the project", end to end.

  1. plain code: project map, module diagram, requirement sources      (evobench scan does this part)
  2. Analyst:     groups modules into parts -> architecture.json + components.mmd
  3. Reader:      short summary of the project -> reader-summary.json
  4. Reader:      existing requirements with citations -> requirements.json + requirements.md
                  (a small project: one call with all the code writes the final list at once -> final-list.json)
  5. plain code:  labels requirements and links each one to the code that does it
  7. Reviewer:    reads each requirement next to that code: true, wrong (then corrected) or unclear
What is missing in the project is the first question of M2 (gap_finder.py), not asked here.

Every AI answer is checked by plain code before it is saved, and every AI call goes through the
replay cache, so a judge can repeat the run with EVOBENCH_LLM_MODE=replay and no API keys.

In manual mode (provider "manual") a step whose answer is not written yet is reported as pending;
the other steps still run, so all open questions appear in one go. Nothing is saved for a pending
step, so a half-finished result is never mistaken for a finished one.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from evobench.m1_reverse_engineering import analyst, reader
from evobench.shared.config import Settings
from evobench.shared.llm import client_for
from evobench.shared.llm.errors import HandoffPending
from evobench.m1_reverse_engineering import project_map, req_sources
from evobench.m1_reverse_engineering.source import checkout
from evobench.shared.parallel import for_each, together
from evobench.shared.target import Target
from evobench.shared.textio import read_text, write_text

MAX_MAP_CHARS = 200_000     # of a very big project the summary reads the first part of the map (click: 25,000)
STEPS = ("analyst", "summary", "requirements", "check")


@dataclass
class StationResult:
    written: dict[str, Path] = field(default_factory=dict)
    pending: list[str] = field(default_factory=list)   # manual mode: question files still unanswered
    failed: list[str] = field(default_factory=list)    # steps or batches the checker kept rejecting

    @property
    def complete(self) -> bool:
        return not self.pending and not self.failed


def run(target: Target, settings: Settings, *, steps: tuple[str, ...] = STEPS, with_coverage: bool = True,
        refresh: bool = False, batch_chars: int = reader.BATCH_CHARS, log=print) -> StationResult:
    unknown = set(steps) - set(STEPS)
    if unknown:
        raise ValueError(f"unknown steps: {sorted(unknown)}; choose from {list(STEPS)}")
    pmap = project_map.build(target, with_coverage=with_coverage, refresh=refresh)
    sources = req_sources.collect(checkout(target), pmap)
    result = StationResult(written=project_map.save(pmap, sources))
    folder = project_map.out_dir(pmap)
    used: dict[str, dict] = {}

    def save(name: str, text: str) -> None:
        write_text(folder / name, text)
        result.written[name] = folder / name

    # These three do not need each other, so they run at the same time. Their answers are used one by one below.
    from evobench.m1_reverse_engineering import code_graph, final_list

    graph, root = code_graph.load_or_build(target), checkout(target)
    small = final_list.fits(graph, root, sources)
    from evobench.shared import story

    story.tell("step", f"M1 understand {target.name}: what does the code do today? Every feature with its proof line")
    if small:
        story.tell("decide", "small project: the AI reads ALL the code and documents in one request",
                   note="like a person reading a short program from top to bottom")
    else:
        story.tell("decide", "big project: the AI reads the documents and code in parts (batches), each part with "
                             "its own code", note="all of it does not fit in one request")
    if log is print:                     # the story shows each line (the live page too), so no second print
        log = _story_log
    jobs = {
        "analyst": lambda: analyst.run(client_for(settings, "analyst"), pmap),
        "summary": lambda: reader.run_summary(client_for(settings, "reader"), pmap,
                                              project_map.render_markdown(pmap)[:MAX_MAP_CHARS]),
        "requirements": (lambda: final_list.write(client_for(settings, "reader"), graph, root, sources)) if small
        else lambda: reader.run_requirements(client_for(settings, "reader"), pmap, sources, max_chars=batch_chars),
    }
    jobs = {name: job for name, job in jobs.items() if name in steps}
    if jobs:
        log(f"asking the AI at the same time: {', '.join(jobs)} ...")
    answers = dict(zip(jobs, together(list(jobs.values())), strict=True))

    if "analyst" in steps:
        try:
            twin = answers["analyst"]()
        except HandoffPending as wait:
            result.pending.append(str(wait.question))
            log("analyst: waiting for an answer")
        else:
            save("architecture.json", twin.model_dump_json(indent=1))
            result.written.update(project_map.save(pmap, sources, components=twin.components))
            used["analyst"] = settings.for_agent("analyst").model_dump()
            log(f"analyst: {len(twin.components)} parts, {len(twin.links)} links between them, "
                f"{len(twin.record.attempts)} attempt(s)")

    if "summary" in steps:
        try:
            summary = answers["summary"]()
        except HandoffPending as wait:
            result.pending.append(str(wait.question))
            log("reader summary: waiting for an answer")
        else:
            save("reader-summary.json", summary.model_dump_json(indent=1))
            used["reader"] = settings.for_agent("reader").model_dump()
            log(f"reader: {len(summary.summary.capabilities)} capabilities, "
                f"{len(summary.record.attempts)} attempt(s)")

    if "requirements" in steps:
        reqs = _small_list(answers["requirements"], pmap, sources, folder, save, result, log) if small else None
        reqs = reqs or reader.run_requirements(client_for(settings, "reader"), pmap, sources, max_chars=batch_chars) \
            if small else answers["requirements"]()
        result.pending += reqs.pending
        result.failed += [f"requirements batch {f.batch}" for f in reqs.failed]
        if reqs.pending:
            log(f"reader requirements: {len(reqs.pending)} batch(es) waiting for an answer")
        else:
            save("requirements.json", reqs.model_dump_json(indent=1))
            save("requirements.md", reader.render_requirements_md(reqs, sources))
            used["reader"] = settings.for_agent("reader").model_dump()
            log(f"reader: {len(reqs.requirements)} requirements; {len(reqs.failed)} failed batch(es); "
                f"{reqs.uncited_items} source items not cited")

    # Plain code: label the requirements (feature / fix / vague). Re-runs safely.
    req_file = folder / "requirements.json"
    if req_file.exists():
        reqs = reader.relabel(reader.RequirementList.model_validate_json(read_text(req_file)))
        root = checkout(target)
        texts = {m.id: read_text(root / m.path) for m in pmap.modules if m.public and (root / m.path).exists()}
        moved = reader.place_general(reqs, texts, pmap.package)
        if moved:
            log(f"placed {moved} 'general' requirement(s) in the module their names belong to")
        save("requirements.json", reqs.model_dump_json(indent=1))
        save("requirements.md", reader.render_requirements_md(reqs, sources))
    if req_file.exists():      # every feature linked to its code (file and line), and the page to look at it
        _link(target, settings, folder, result)
        if settings.embedding:
            used["embedding"] = settings.embedding.model_dump()
        if "check" in steps and _check(target, settings, folder, result, save, sources, log):
            used["reviewer"] = settings.for_agent("reviewer").model_dump()
        index = _link(target, settings, folder, result)
        sure = sum(f.places[0].how != "similar" for f in index.features.values() if f.places)
        log(f"feature graph: {len(index.features)} features linked to code, {sure} of them by a fact")

    if used:  # add to the record of earlier runs (a run of one step must not erase the others)
        record = folder / "models-used.json"
        merged = json.loads(read_text(record)) if record.exists() else {}
        merged.update(used)
        save("models-used.json", json.dumps(merged, indent=1, sort_keys=True))
    if req_file.exists():
        from evobench.m1_reverse_engineering import report
        result.written["report.html"] = report.save(folder)
        log(report.text(folder))
    from evobench.shared.llm import prices
    log(f"\nAI cost: {prices.total_text().removeprefix('this run so far: ')} (list price; saved answers are free)"
        + ("; price unknown for some calls" if prices.unpriced() else ""))
    return result


WHAT = {"analyst": "the Analyst groups the code into parts and says how they fit together",
        "summary": "the Reader writes what the project is for, in a few sentences",
        "requirements": "the Reader lists every feature the project has, each with where it comes from"}


def _story_log(text: str) -> None:
    from evobench.shared import story

    first, *rest = text.strip().splitlines() or [""]
    if first.startswith("asking the AI at the same time:"):
        names = [n.strip(" .") for n in first.split(":", 1)[1].split(",")]
        story.tell("doing", f"{len(names)} AI helpers work at the same time",
                   more="\n".join(WHAT.get(n, n) for n in names))
        return
    story.say(text)


def _link(target: Target, settings: Settings, folder: Path, result: StationResult):
    from evobench.m1_reverse_engineering import atlas, feature_index

    index = feature_index.load(target, settings)
    index.save(folder / "feature-graph.json")
    result.written["feature-graph.json"] = folder / "feature-graph.json"
    result.written[atlas.FILE] = atlas.build(target, settings=settings)
    result.written["graph.html"] = folder / "graph.html"
    return index


def _small_list(answer_of, pmap, sources, folder, save, result, log):
    """The final list of a small project as requirements, and its summary. None when the call failed: then the list
    is made in pieces, as for a big project."""
    from evobench.m1_reverse_engineering import final_list
    from evobench.shared.agent_runner import AgentRejectedError
    from evobench.shared.llm.cache import ReplayMissError

    try:
        done = answer_of()
    except HandoffPending as wait:
        result.pending.append(str(wait.question))
        return reader.RequirementList(project=pmap.project, commit=pmap.commit, pending=[str(wait.question)])
    except (AgentRejectedError, ReplayMissError) as err:
        log(f"final list: no accepted answer ({type(err).__name__}); the list is made in pieces instead")
        return None
    save("final-list.json", done.model_dump_json(indent=1))
    sum_file = folder / "reader-summary.json"
    if sum_file.exists():
        summary = reader.SavedSummary.model_validate_json(read_text(sum_file))
        summary.summary.purpose = " ".join(done.answer.summary)
        save(sum_file.name, summary.model_dump_json(indent=1))
    log(f"final list (one call, all the code): {len(done.answer.items)} short requirements, "
        f"{len(done.answer.left_out)} source items left out")
    return final_list.requirements(done, sources, pmap.project, pmap.commit)


def _check(target, settings, folder, result, save, sources, log) -> bool:
    """The Reviewer reads every feature next to its code. A batch that fails stays marked as not checked."""
    from evobench.m1_reverse_engineering import feature_check, feature_index
    from evobench.shared.agent_runner import AgentRejectedError
    from evobench.shared.llm.cache import ReplayMissError

    reqs = reader.RequirementList.model_validate_json(read_text(folder / "requirements.json"))
    sum_file = folder / "reader-summary.json"
    summary = reader.SavedSummary.model_validate_json(read_text(sum_file)) if sum_file.exists() else None
    checker = feature_check.Checker(feature_index.load(target, settings), checkout(target),
                                    summary.summary if summary else None)
    batches = checker.batches()
    log(f"reviewer: checking {len(checker.claims)} statements against the code, {len(batches)} batch(es) ...")
    asked = {c.id for b in batches for c in b.claims}
    done = feature_check.FeatureCheck(not_checked=[c.id for c in checker.claims if c.id not in asked])
    reviews = for_each(client_for(settings, "reviewer"), batches, checker.ask) if batches else []
    for number, (batch, reviews_of) in enumerate(zip(batches, reviews, strict=True), start=1):
        try:
            done.reviews += reviews_of()
            continue
        except HandoffPending as wait:
            result.pending.append(str(wait.question))
        except AgentRejectedError:
            result.failed.append(f"feature check batch {number}")
        except ReplayMissError:
            log("reviewer: no saved answer for this batch; its statements stay unchecked")
        done.not_checked += [c.id for c in batch.claims]
    feature_check.apply(done.reviews, reqs, summary.summary if summary else None, sources, checkout(target))
    save("feature-check.json", done.model_dump_json(indent=1))
    save("requirements.json", reqs.model_dump_json(indent=1))
    save("requirements.md", reader.render_requirements_md(reqs, sources))
    if summary:
        save("reader-summary.json", summary.model_dump_json(indent=1))
    count = {v: sum(r.verdict == v for r in done.reviews) for v in ("true", "wrong", "unclear")}
    log(f"reviewer: {count['true']} true, {count['wrong']} corrected, {count['unclear']} not shown by the code, "
        f"{len(done.not_checked)} not checked")
    return bool(done.reviews)
