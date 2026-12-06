"""Command line entry point: `evobench <command>`."""

from __future__ import annotations

import argparse
import contextlib
import json
import subprocess
import sys
from pathlib import Path

from evobench.shared.config import load_settings
from evobench.shared.target import load_target
from evobench.shared.textio import read_text, write_text


def cmd_check(args) -> int:
    """Station 1: settings, keys and the project's own tests at the base commit."""
    from evobench.m1_reverse_engineering.preflight import baseline

    settings = load_settings(args.models, require_keys=not args.no_keys)
    target = load_target(args.target)
    print("AI models in use:")
    for agent, choice in settings.declared_models().items():
        print(f"  {agent:<12} {choice}")
    tests = baseline(target, refresh=args.refresh)
    print(f"{target.repository} @ {target.base_tag} ({target.base_commit[:12]}): {len(tests)} existing tests pass")
    return 0


def _scan_target(args):
    """The project to scan: the given folder; else the --target file; else (a person at the keyboard) ask."""
    import os

    from evobench.m1_reverse_engineering import detect

    folder = args.folder
    if not folder and not args.target and not os.environ.get("EVOBENCH_TARGET_FILE") and sys.stdin.isatty():
        folder = input("Where is your codebase? Paste the folder path (Enter = the project in config/target.yaml): ")
    if not folder.strip():
        return load_target(args.target)
    target = detect.detect(folder, args.package)
    path = detect.save(target)
    where = {"": "none found", ".": "next to the code"}.get(target.test_dir, target.test_dir)
    print(f"found {target.name} {target.base_tag}: tests: {where}; "
          f"tests need: {', '.join(target.test_requires) or 'only pytest'}")
    print(f"saved: config/{path.name}   (use it with: evobench --target config/{path.name} <command>)")
    return target


def cmd_scan(args) -> int:
    """Station 2 (plain code): map the project's files, functions and which tests cover what."""
    from evobench.m1_reverse_engineering import architecture, project_map, req_sources
    from evobench.m1_reverse_engineering.detect import DetectError
    from evobench.m1_reverse_engineering.source import checkout
    from evobench.shared.sandbox import SandboxError

    try:
        target = _scan_target(args)
    except DetectError as err:
        print(f"STOPPED: {err}")
        return 1
    from evobench.shared import size as sizes, story

    with_coverage = not args.no_coverage and bool(target.test_dir)
    story.tell("step", f"map the code of {target.name}: every file, function, link and test (plain code, no AI)")
    story.tell("doing", "reading every Python file of the project (nothing is run or imported)"
               + ("; then running the project's own tests to see which code each test uses" if with_coverage else ""))
    try:
        pmap = project_map.build(target, with_coverage=with_coverage, refresh=args.refresh)
    except (SandboxError, subprocess.SubprocessError) as err:
        print(f"WARNING: the project's tests could not be measured, so the graph has no test links. Reason:\n{err}")
        pmap = project_map.build(target, with_coverage=False)
    saved = project_map.out_dir(pmap) / "project-map.json"
    if pmap.coverage is None and saved.exists():
        # Lesson (3 Dec): `scan --no-coverage` once wrote the map without the coverage numbers measured earlier.
        old = project_map.load(saved)
        if old.commit == pmap.commit and old.coverage is not None:
            pmap.coverage = old.coverage
            print("kept the coverage numbers measured earlier (scan --no-coverage measures nothing new)")
    root = checkout(target)
    for m in pmap.modules:
        story.tell("found", f"read {m.path}: {m.lines} lines, {len(m.functions)} functions, {len(m.classes)} classes, "
                            f"{len(m.constants)} module-level names",
                   more="\n".join([f"function {f.id.split(':')[-1]}" for f in m.functions[:25]]
                                  + [f"class {c.id.split(':')[-1]}" for c in m.classes[:15]]))
    tests = sum(len(f.tests) for f in pmap.test_files)
    story.tell("found", f"found {len(pmap.test_files)} test file(s) with {tests} tests",
               more="\n".join(f"{f.path}: {len(f.tests)} tests" for f in pmap.test_files[:40]))
    if pmap.coverage:
        c = pmap.coverage
        story.tell("found", f"ran the project's own tests: {c.tests_passed} passed, {c.tests_failed} failed; together "
                            f"they run {100 * c.covered / max(c.statements, 1):.0f}% of the code")
    size = sizes.measure(pmap, root)
    sizes.tell(size, target.name)
    story.tell("doing", "collecting what the project promises: its documents, change notes, descriptions and tests")
    sources = req_sources.collect(root, pmap)
    story.tell("found", "requirement sources: " + ", ".join(f"{n} {k}" for k, n in sources.counts().items()))
    written = project_map.save(pmap, sources)
    from evobench.m1_reverse_engineering import atlas, code_graph, reader

    story.tell("doing", "building the map: who calls whom, who uses what, which test runs which code")
    graph = code_graph.load_or_build(target, refresh=True)   # the queryable map M3 uses to choose what a builder sees
    written["code-graph.json"] = code_graph.graph_path(pmap, project_map.CACHE_DIR)
    written[atlas.FILE] = atlas.build(target, graph)
    written["graph.html"] = written[atlas.FILE].with_name("graph.html")
    print(f"code graph: {len(graph.nodes)} nodes, {len(graph.edges)} links -> code-graph.json")
    story.tell("found", f"the map is built: {len(graph.nodes)} pieces of code, {len(graph.edges)} links between them; "
                        "saved as the atlas (a searchable file) for every later step", note=str(written["graph.html"]))
    if pmap.skipped:
        print(f"WARNING: {len(pmap.skipped)} file(s) are not valid Python 3 and were left out: "
              + ", ".join(pmap.skipped[:5]))
    fns = list(pmap.functions())
    links = architecture.module_links(pmap)
    print(f"{pmap.repository} @ {pmap.commit[:12]}: {len(pmap.modules)} modules, "
          f"{sum(1 for _ in pmap.classes())} classes, {len(fns)} functions ({sum(f.public for f in fns)} public), "
          f"{sum(1 for _ in pmap.tests())} test functions")
    if pmap.coverage:
        c = pmap.coverage
        print(f"coverage: {100 * c.covered / max(c.statements, 1):.1f}% of {c.statements} statements; "
              f"{c.tests_passed} tests passed, {c.tests_failed} failed")
    print(f"{'module':<26}{'lines':>7}{'tests':>7}{'cover':>7}{'never run':>11}")
    for a in project_map.feature_areas(pmap):
        cov = "n/a" if a.line_coverage is None else f"{100 * a.line_coverage:.0f}%"
        untested = "n/a" if pmap.coverage is None else str(len(a.untested_public))
        print(f"{a.module:<26}{a.lines:>7}{a.tests_naming_it:>7}{cov:>7}{untested:>11}")
    print(f"module links drawn: {len(links)} ({sum(k == 'runtime' for *_, k in links)} on load, "
          f"{sum(k == 'lazy' for *_, k in links)} inside functions)")
    print("requirement sources: " + ", ".join(f"{n} {k}" for k, n in sources.counts().items()))
    print(f"written to {project_map.out_dir(pmap)}:")
    for name in written:
        print(f"  {name}")
    print(f"open this page to see the graph: {written['graph.html']}")
    tokens = reader.estimate_tokens(sources, sum(m.lines for m in pmap.modules))
    print(f"next (uses AI): `evobench --target ... understand`, about {tokens:,} tokens")
    return 0


def cmd_ask(args) -> int:
    """Ask the atlas (no AI, 0 tokens): everything about a function, or where a feature is."""
    from evobench.m1_reverse_engineering import atlas

    try:
        book = atlas.load(load_target(args.target))
    except FileNotFoundError:
        print("STOPPED: this project has no atlas yet. Run `scan` first.")
        return 1
    question = " ".join(args.question)
    if question:
        vector = None
        if args.meaning:
            from evobench.shared.llm.embeddings import Embedder

            vector = Embedder(load_settings(args.models).embedding).embed([question])[0]
        print(book.answer(question, vector))
    else:
        print("Riskiest code to change:")
        for r in book.riskiest():
            print(f"  {r['risk']:<7}{r['id']}  ({r['file']}:{r['line']}; {r['depend_on_it']} depend on it, "
                  f"{r['tests']} tests run it)")
    book.close()
    return 0


def cmd_missing(args) -> int:
    """First step of M2 alone: which features does the project not have yet?"""
    import os

    from evobench.m1_reverse_engineering import atlas, project_map
    from evobench.m1_reverse_engineering.analyst import ArchitectureTwin
    from evobench.m1_reverse_engineering.reader import RequirementList, SavedSummary
    from evobench.m2_opportunity import gap_finder, opportunity
    from evobench.shared.agent_runner import AgentRejectedError
    from evobench.shared.llm.cache import ReplayMissError
    from evobench.shared.llm.errors import AIUnavailableError, HandoffPending
    from evobench.shared.config import CACHE_DIR

    settings = load_settings(args.models, require_keys=os.environ.get("EVOBENCH_LLM_MODE") != "replay")
    target = load_target(args.target)
    folder = CACHE_DIR / "understand" / f"{target.name}-{target.base_commit[:12]}"
    if not all((folder / n).exists() for n in ("architecture.json", "reader-summary.json", "requirements.json")):
        print("STOPPED: M1 is not finished for this project. Run `understand` first.")
        return 1
    pmap = project_map.load(folder / "project-map.json")
    try:
        twin = gap_finder.fill(
            settings, pmap, ArchitectureTwin.model_validate_json(read_text(folder / "architecture.json")),
            SavedSummary.model_validate_json(read_text(folder / "reader-summary.json")).summary,
            RequirementList.model_validate_json(read_text(folder / "requirements.json")),
            opportunity.out_dir(pmap), refresh=args.again)
    except (AIUnavailableError, AgentRejectedError, ReplayMissError, HandoffPending) as err:
        print(f"STOPPED: {err}")
        return 2
    atlas.build(target, settings=settings)               # the new ideas join the project's graph
    for g in twin.gaps:
        print(f"  missing: {g.description}")
    for g in twin.gaps_likely_existing:
        print(f"  exists already: {g.description}")
    return 0


def cmd_opportunity(args) -> int:
    """Stage 2: personas propose ideas, code selects, the spec writer writes instruction.md."""
    import os

    from evobench.m2_opportunity import opportunity
    from evobench.shared.llm.cache import ReplayMissError
    from evobench.shared.llm.errors import AIUnavailableError

    replay = os.environ.get("EVOBENCH_LLM_MODE") == "replay"
    settings = load_settings(args.models, require_keys=not replay)
    target = load_target(args.target)
    try:
        result = opportunity.run(target, settings, n_tasks=args.tasks, more=args.more,
                                 verify=not args.no_verify)
    except AIUnavailableError as err:
        print(f"STOPPED: the AI could not answer ({err.reason}): {err.meaning}.")
        return 2
    except ReplayMissError as err:
        print(f"STOPPED: replay mode has no saved AI answer ({err}).")
        return 2
    print(f"outputs: {result.folder}")
    # which task texts THIS request chose (new ones, or an existing one the same idea led to): the build step of
    # `go` works on these only, unless the person also asked for the tasks of earlier runs
    write_text(Path(result.folder) / "requested.json",
               json.dumps({"tasks": args.tasks, "accepted": result.accepted, "pending": len(result.pending)}))
    for slug in result.accepted:
        print(f"  task question ready: {slug}")
    for r in result.rejected:
        print(f"  rejected: {r}")
    if result.pending:
        print(f"WAITING: {len(result.pending)} question(s) need an answer file (manual mode):")
        for q in result.pending:
            print(f"  {q}")
        return 3
    return 0 if len(result.accepted) >= args.tasks else 1


def cmd_verify(args) -> int:
    """Checks the tamper-evident seal of task folders and prints one combined fingerprint."""
    from evobench.m6_package_and_judge.seal import MANIFEST, combined, verify

    roots = [Path(p) for p in (args.paths or ["tasks"])]
    tasks = sorted({d for r in roots for d in ([r] if (r / "task.toml").exists() else
                                                 [p.parent for p in r.glob(f"*/{MANIFEST}")] +
                                                 [p.parent for p in r.glob("*/task.toml")])})
    problems = [p for t in tasks for p in verify(t)]
    for t in tasks:
        print(f"  {'OK ' if not verify(t) else 'BAD'} {t}")
    if problems:
        print("TAMPERED or UNSEALED:\n  " + "\n  ".join(problems))
        return 1
    print(f"{len(tasks)} task(s) intact. Combined fingerprint: {combined(tasks)}")
    return 0


def cmd_upstream(args) -> int:
    """What the newest upstream code already has that our pinned commit does not (novelty check input)."""
    from evobench.m1_reverse_engineering import project_map
    from evobench.m2_opportunity import upstream
    from evobench.m1_reverse_engineering.scanner import scan_target
    from evobench.shared.textio import write_text

    target = load_target(args.target)
    base = scan_target(target)
    diff = upstream.compare(target, base, ref=args.ref)
    path = project_map.out_dir(base) / "upstream.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    write_text(path, diff.model_dump_json(indent=1))
    print(f"upstream {args.ref} = {diff.upstream_commit[:12]} vs pinned {diff.base_commit[:12]}")
    print(f"new public names: {', '.join(diff.new_public_names) or 'none'}")
    print(f"removed public names: {', '.join(diff.removed_public_names) or 'none'}")
    print(f"new public classes/functions: {len(diff.new_objects)}")
    print(f"change-log entries in newer versions: {len(diff.newer_changes)}")
    print(f"written: {path}")
    return 0


def cmd_understand(args) -> int:
    """Station 2 with its AI agents: Analyst (architecture) and Reader (summary, existing requirements)."""
    import os

    from evobench.m1_reverse_engineering import understand
    from evobench.shared.agent_runner import AgentRejectedError
    from evobench.shared.llm.cache import ReplayMissError
    from evobench.shared.llm.errors import AIUnavailableError

    replay = os.environ.get("EVOBENCH_LLM_MODE") == "replay"
    settings = load_settings(args.models, require_keys=not replay)
    target = load_target(args.target)
    steps = tuple(s.strip() for s in args.only.split(",")) if args.only else understand.STEPS
    try:
        result = understand.run(target, settings, steps=steps, with_coverage=not args.no_coverage)
    except AIUnavailableError as err:
        print(f"STOPPED: the AI could not answer ({err.reason}): {err.meaning}.")
        print("Nothing from the AI was saved for the unfinished step. Re-run when the AI is available.")
        return 2
    except AgentRejectedError as err:
        print(f"STOPPED: {err}")
        return 1
    except ReplayMissError as err:
        print(f"STOPPED: replay mode has no saved AI answer for this step ({err}).")
        return 2
    if "report.html" in result.written:
        print(f"\nopen this page to read the result: {result.written['report.html'].resolve()}")
    if result.pending:
        print(f"WAITING: {len(result.pending)} question(s) need an answer file (manual mode):")
        for q in result.pending:
            print(f"  {q}")
        print("Write each answer as <id>.answer.json next to its question, then run the same command again.")
        return 3
    if result.failed:
        print("INCOMPLETE: " + "; ".join(result.failed) + " (see requirements.json -> failed)")
        return 1
    return 0


EVIDENCE_ONLY = "EVIDENCE-ONLY.txt"     # a task text kept for comparison only (e.g. another laptop's run)


def _slugs(target, given: list[str]) -> list[str]:
    from evobench.m3_forward_engineering.station import specs_dir

    if given:
        return given
    folder = specs_dir(target)
    return sorted(p.name for p in folder.iterdir() if (p / "instruction.md").exists()
                  and not (p / EVIDENCE_ONLY).exists()) if folder.exists() else []   # evidence-only: never built


def cmd_build(args) -> int:
    """Stage 3: Developer, Alternative developer and Tester build each task, blind to each other."""
    import os

    from evobench.m3_forward_engineering import station
    from evobench.m3_forward_engineering.workspace import ROLES
    from evobench.shared.llm.cache import ReplayMissError
    from evobench.shared.llm.errors import AIUnavailableError

    replay = os.environ.get("EVOBENCH_LLM_MODE") == "replay"
    settings = load_settings(args.models, require_keys=not replay)
    target = load_target(args.target)
    only = tuple(args.roles.split(",")) if args.roles else ROLES
    from evobench.shared.parallel import together

    waiting = failed = 0
    slugs = _slugs(target, args.slugs)
    fresh = tuple(args.fresh.split(",")) if args.fresh else ()

    def build(slug: str):
        spec_json = station.specs_dir(target) / slug / "spec.json"
        modules = json.loads(read_text(spec_json)).get("idea", {}).get("modules", []) if spec_json.exists() else []
        return station.run(target, settings, slug, only=only, modules=modules, fresh=fresh)

    if len(slugs) > 1:
        station.prepare_shared(target)       # once, before the tasks build at the same time
    for slug, get in zip(slugs, together([lambda s=s: build(s) for s in slugs]), strict=True):
        try:
            res = get()
        except AIUnavailableError as err:
            print(f"STOPPED: the AI could not answer ({err.reason}): {err.meaning}.")
            return 2
        except ReplayMissError as err:
            print(f"STOPPED: replay mode has no saved AI answer ({err}).")
            return 2
        print(f"{slug}:")
        for role in res.done:
            print(f"  done     {role}")
        for role, folder in res.pending.items():
            print(f"  WAITING  {role}: brief in {folder / 'BRIEF.md'}")
        for role, problems in res.failed.items():
            print(f"  REJECTED {role}:")
            for p in problems[:20]:
                print(f"      - {p}")
        waiting += len(res.pending)
        failed += len(res.failed)
    return 3 if waiting else (1 if failed else 0)


def cmd_evaluate(args) -> int:
    """Stage 3 Evaluator: compare the two blind answer keys (plain code) and decide."""
    from evobench.m4_verification import evaluate
    target = load_target(args.target)
    code = 0
    for slug in _slugs(target, args.slugs):
        print(f"{slug}: " + ("re-applying the rules to saved measurements" if args.rules_only
                             else "evaluating (Docker, a few minutes) ..."))
        try:
            ev = evaluate.redecide(target, slug) if args.rules_only else evaluate.evaluate(target, slug)
        except FileNotFoundError as err:
            print(f"  not ready: {err}")
            code = 1
            continue
        folder = evaluate.save(target, ev)
        print(f"  verdict {ev.verdict}; answer key: {ev.answer_key or 'none'}; diversity {ev.diversity.score}; "
              f"probes agree {ev.probes_agree}/{ev.probes_compared}; findings {len(ev.findings)}")
        print(f"  report: {folder / 'evaluation.md'}")
        code = code or (0 if ev.answer_key else 1)
    return code


def cmd_fairness(args) -> int:
    """Fairness Check: outside AI students solve packed tasks from their text alone (costs money; has a hard limit)."""
    import os

    from evobench.m4_verification import fairness
    from evobench.shared.llm.errors import AIUnavailableError

    settings = load_settings(args.models, require_keys=not args.dry_run)
    target, students = load_target(args.target), settings.fairness_students
    if args.dry_run:
        from evobench.m1_reverse_engineering.source import checkout, git_snapshot

        source, total = git_snapshot(target)[0] if target.local_path else checkout(target), 0.0
        for task in map(Path, args.tasks):
            prompt = fairness.prompt_for(target, read_text(task / "instruction.md"), source)
            costs = {c.model: fairness.estimate_usd(c, prompt) for c in students}
            total += sum(v or 0 for v in costs.values())
            print(f"{task.name}: {len(prompt) // 4:,} tokens in; "
                  + ", ".join(f"{m} " + (f"${v:.3f}" if v is not None else "price unknown") for m, v in costs.items()))
        print(f"about ${total:.2f} if every first answer is usable (up to 3 times that if not). Nothing was spent.")
        return 0
    os.environ["EVOBENCH_USD_BUDGET"], os.environ["EVOBENCH_BUDGET_ID"] = str(args.budget), "fairness"
    for task in map(Path, args.tasks):
        print(f"{task.name}:")
        try:
            rep = fairness.check_task(target, students, task)    # kept apart: difficulty is the task's size
        except AIUnavailableError as err:
            print(f"  STOPPED: {err}")
            return 2
        print(f"  solved by {rep.solve_rate} students; fairness {rep.fairness} over "
              f"{rep.probes_compared} inputs; findings {len(rep.findings)}")
    return 0


def cmd_evidence(args) -> int:
    """Proof sheets for packed tasks, from the saved check results (free)."""
    from evobench.m6_package_and_judge import evidence

    tasks = [t for a in map(Path, args.tasks) for t in ([a] if (a / "task.toml").exists() else sorted(a.iterdir()))
             if (t / "task.toml").exists()]
    embedding = load_settings(args.models, require_keys=False).embedding    # meaning for the variety table, if set
    rows = evidence.build(load_target(args.target), tasks, embedding=embedding)
    print(f"{len(rows)} proof sheets written: evidence/README.md")
    return 0


def cmd_size(args) -> int:
    """Difficulty of packed tasks = task size, counted by plain code; each task is sealed again (free)."""
    from evobench.m6_package_and_judge.package import set_size

    tasks = [t for a in map(Path, args.tasks) for t in ([a] if (a / "task.toml").exists() else sorted(a.iterdir()))
             if (t / "task.toml").exists()]
    for task in tasks:
        size = set_size(task)
        print(f"{task.name}: {size.label} ({size.source()})")
    return 0


def cmd_mutate(args) -> int:
    """Judge station: plant mistakes in the answer keys and check the hidden tests catch them."""
    import os

    from evobench.m4_verification import mutation
    replay = os.environ.get("EVOBENCH_LLM_MODE") == "replay"
    settings = load_settings(args.models, require_keys=not replay)
    target = load_target(args.target)
    code = 0
    for slug in _slugs(target, args.slugs):
        print(f"{slug}:")
        rep, waiting, problems = mutation.run(target, settings, slug)
        if waiting:
            print(f"  WAITING  mutator: brief in {waiting / 'BRIEF.md'}")
            code = 3
            continue
        if problems:
            print("  REJECTED mutator:\n      - " + "\n      - ".join(problems[:20]))
            code = code or 1
            continue
        folder = mutation.save(target, rep)
        scores = ", ".join(f"{s.key} {s.score:.0%} ({s.killed}/{s.total})" for s in rep.code_scores)
        print(f"  {'PASSED' if rep.passed else 'NOT PASSED'}: requirement mistakes caught "
              f"{rep.requirement_mutants_killed}, cheats failing {rep.cheats_failed}, code mistakes {scores}")
        print(f"  report: {folder / 'mutation.md'}")
        code = code or (0 if rep.passed else 1)
    return code


def cmd_repair(args) -> int:
    """Repair station: route each blocking finding to the part at fault (wording or tests), max 2 rounds."""
    from evobench.m5_self_healing import repair
    settings = load_settings(args.models, require_keys=False)
    target = load_target(args.target)
    code = 0
    for slug in _slugs(target, args.slugs):
        out = repair.run(target, settings, slug)
        print(f"{slug}: round {out.round} {out.status.upper()}" + (f" - {out.message}" if out.message else ""))
        if out.waiting:
            print(f"  brief: {out.waiting}")
        for p in out.problems[:20]:
            print(f"      - {p}")
        code = max(code, {"waiting": 3, "rejected": 1, "discarded": 1}.get(out.status, 0))
    return code


def _unchanged_tests(test_src: str, instruction: str) -> frozenset[str]:
    """Feature tests tagged ONLY with requirements that say existing behaviour is unchanged."""
    import ast

    from evobench.m3_forward_engineering import roles

    only = roles.unchanged_requirements(instruction)
    out = set()
    for name, node in roles._test_functions(ast.parse(test_src)):
        tags = roles._tags(ast.get_docstring(node))
        if tags and set(tags) <= only:
            out.add(name)
    return frozenset(out)


def cmd_judge(args) -> int:
    """Pack the chosen answer key + hidden tests as a Harbor task, seal it, and run nop / oracle."""
    from evobench.m4_verification import evaluate
    from evobench.m3_forward_engineering.station import instruction_for, specs_dir
    from evobench.m4_verification.finalize import measure
    from evobench.m6_package_and_judge.judge import nop_oracle
    from evobench.m6_package_and_judge.package import TaskSpec, write_task

    target = load_target(args.target)
    code = 0
    for slug in _slugs(target, args.slugs):
        ev_path = evaluate.out_dir(target, slug) / "evaluation.json"
        if not ev_path.exists():
            print(f"{slug}: run `evobench evaluate {slug}` first")
            code = 1
            continue
        ev = evaluate.Evaluation.model_validate_json(read_text(ev_path))
        if not ev.answer_key:
            print(f"{slug}: no answer key was chosen ({ev.verdict}); not packed")
            code = 1
            continue
        dev, alt, tester = evaluate.load_results(target, slug)
        key = dev if ev.answer_key == "developer" else alt
        instruction = instruction_for(target, slug)
        m = measure(target, key.patch, tester.test_file,
                    unchanged_tests=_unchanged_tests(tester.test_file, instruction))
        print(f"{slug}: fail->pass {len(m.fail_to_pass)}, existing kept {len(m.pass_to_pass)}"
              + (f" ({m.note})" if m.note else ""))
        if not m.ok:
            print("  REJECTED:\n    " + "\n    ".join(m.problems))
            code = 1
            continue
        spec = json.loads(read_text(specs_dir(target) / slug / "spec.json"))
        idea = spec.get("idea", {})
        title = instruction.splitlines()[0].lstrip("# ").strip()
        task = TaskSpec(task_id=slug, title=title, instruction=instruction, solution_patch=key.patch,
                        feature_test=tester.test_file, fail_to_pass=m.fail_to_pass, pass_to_pass=m.pass_to_pass,
                        family=idea.get("kind", "general"),
                        keywords=[idea.get("kind", "general"), idea.get("area", "")])
        task_dir = write_task(task, target, args.out)
        print(f"  written and sealed: {task_dir}")
        if args.no_harbor:
            continue
        verdict = nop_oracle(task_dir, Path(args.jobs) / slug, target=target)
        print(f"  harbor nop {verdict['nop_reward']}  oracle {verdict['oracle_reward']}  "
              f"{'PASSED' if verdict['passed'] else 'FAILED'}")
        code = code or (0 if verdict["passed"] else 1)
    return code


def cmd_pack_example(args) -> int:
    """Packs a hand-written example (instruction.md, solution.patch, test_task_feature.py) and judges it."""
    from evobench.m4_verification.finalize import measure
    from evobench.m6_package_and_judge.judge import nop_oracle
    from evobench.m6_package_and_judge.package import TaskSpec, write_task

    target = load_target(args.target)
    src = Path(args.example)
    instruction = read_text(src / "instruction.md")
    patch = read_text(src / "solution.patch")
    feature = read_text(src / target.feature_test_file)

    m = measure(target, patch, feature)
    print(f"feature tests (fail->pass): {len(m.fail_to_pass)}   existing tests kept: {len(m.pass_to_pass)}")
    if not m.ok:
        print("REJECTED:\n  " + "\n  ".join(m.problems))
        return 1
    title = instruction.splitlines()[0].lstrip("# ").strip()
    spec = TaskSpec(task_id=src.name, title=title, instruction=instruction, solution_patch=patch,
                    feature_test=feature, fail_to_pass=m.fail_to_pass, pass_to_pass=m.pass_to_pass,
                    family=args.family, difficulty=args.difficulty)
    task_dir = write_task(spec, target, args.out)
    print(f"written: {task_dir}")
    if args.no_judge:
        return 0
    verdict = nop_oracle(task_dir, Path(args.jobs) / src.name, target=target)
    print(json.dumps(verdict, indent=2))
    return 0 if verdict["passed"] else 1


def cmd_run(args) -> int:
    """Drive tasks through build -> evaluate -> repair loop -> judge, in parallel, resuming from disk."""
    from evobench import orchestrator

    target = load_target(args.target)
    slugs = _slugs(target, args.slugs) if (args.slugs or args.all) else []
    if not slugs:
        print("Name the tasks (slugs), or pass --all for every task question.")
        return 1
    if not args.dry_run:          # what all tasks share (project copy, passing tests, code graph) is made once
        from evobench.m3_forward_engineering import station

        station.prepare_shared(target)
    rec = orchestrator.run(target, slugs, models=args.models or "", target_file=args.target or "",
                           out=Path(args.out), jobs=args.jobs, budget=args.budget, dry_run=args.dry_run)
    for slug, t in rec["tasks"].items():
        steps = " | ".join(f"{s['step']}" + ("" if s["exit"] is None else f": exit {s['exit']}") for s in t["steps"])
        print(f"{slug}: {t['state']}" + (f"   [{steps}]" if steps else ""))
    print(f"new AI tokens this run: {rec['usage_new_tokens']:,}   report: {rec['folder']}")
    if not args.dry_run and any(t["state"].startswith("waiting for Claude Code") for t in rec["tasks"].values()):
        return 3          # Claude Code mode only: some tasks wait for work by Claude Code sessions
    return 0 if all(t["state"] in orchestrator.END_STATES or args.dry_run for t in rec["tasks"].values()) else 1


STAGE_OF = {"check": "map", "scan": "map", "ask": "map", "understand": "M1", "missing": "M2", "opportunity": "M2",
            "upstream": "M2", "build": "M3", "evaluate": "M4", "mutate": "M4", "fairness": "M4", "evidence": "M6",
            "repair": "M5", "judge": "M6",
            "verify": "M6", "pack-example": "M6"}


def cmd_go(args) -> int:
    """One question (the folder), then every step runs and the live page shows it."""
    from evobench import go

    folder = args.folder
    if not folder.strip():
        folder = input("Which project folder? Paste the path: ") if sys.stdin.isatty() else ""
    if not folder.strip():
        print("Give the project folder: evobench go \"C:\\path\\to\\project\"")
        return 1
    code = go.go(folder, models=args.models or go.DEFAULT_MODELS, tasks=args.tasks, jobs=args.jobs,
                 limit=args.limit, page=not args.no_page, fresh=args.fresh, effort=args.effort,
                 with_earlier=args.with_earlier, harder=args.harder)
    if args.pause and sys.stdin.isatty():       # a window opened by the live page: keep the last lines readable
        with contextlib.suppress(EOFError):
            input("\nPress Enter to close this window.")
    return code


def main(argv: list[str] | None = None) -> int:
    # Lesson (3 Dec, `go` with its output in a file): Windows wrote the screen in cp1252 and a "✓" in a report line
    # crashed understand AFTER all its work. A sign the screen cannot show is now replaced, never a crash.
    for stream in (sys.stdout, sys.stderr):
        with contextlib.suppress(AttributeError, ValueError):
            stream.reconfigure(errors="replace")
    p = argparse.ArgumentParser(prog="evobench")
    p.add_argument("--models", help="AI model settings file (default config/models.yaml)")
    p.add_argument("--target", help="project settings file (default config/target.yaml)")
    sub = p.add_subparsers(dest="command", required=True)

    c = sub.add_parser("check", help="check settings, keys and the project's own tests")
    c.add_argument("--no-keys", action="store_true", help="do not require API keys")
    c.add_argument("--refresh", action="store_true", help="re-run the baseline tests")
    c.set_defaults(func=cmd_check)

    s = sub.add_parser("scan", help="map the project: files, functions, tests and coverage (station 2)")
    s.add_argument("folder", nargs="?", default="", help="the folder of any Python project (found out by itself)")
    s.add_argument("--package", help="which package, when the folder holds several (default: the main one)")
    s.add_argument("--no-coverage", action="store_true", help="do not run the project's tests")
    s.add_argument("--refresh", action="store_true", help="re-run the coverage measurement")
    s.set_defaults(func=cmd_scan)

    o = sub.add_parser("opportunity", help="stage 2: persona ideas -> selection -> instruction.md")
    o.add_argument("--tasks", type=int, default=6, help="how many task questions to produce (default 6)")
    o.add_argument("--more", action="store_true",
                   help="a further idea round: earlier ideas count as taken; --tasks is the total incl. existing")
    o.add_argument("--no-verify", action="store_true",
                   help="skip the AI idea check (exists / copy) before task texts are written")
    o.set_defaults(func=cmd_opportunity)

    v = sub.add_parser("verify", help="check the tamper-evident seal of task folders")
    v.add_argument("paths", nargs="*", help="task folders or a folder of tasks (default: tasks)")
    v.set_defaults(func=cmd_verify)

    up = sub.add_parser("upstream", help="what the newest upstream code already has (novelty check input)")
    up.add_argument("--ref", default="refs/heads/main", help="branch or tag to compare with (default: main)")
    up.set_defaults(func=cmd_upstream)

    u = sub.add_parser("understand", help="station 2 with AI: architecture parts, summary, existing requirements")
    u.add_argument("--only", help="comma-separated steps: analyst,summary,requirements,check (default: all)")
    u.add_argument("--no-coverage", action="store_true", help="skip the Docker coverage step")
    u.set_defaults(func=cmd_understand)
    ak = sub.add_parser("ask", help="ask about the project's code, 0 tokens (no question = the riskiest code)")
    ak.add_argument("question", nargs="*", help='a name ("add") or plain words ("which code does division")')
    ak.add_argument("--meaning", action="store_true", help="also compare by meaning (about 10 tokens per question)")
    ak.set_defaults(func=cmd_ask)
    ms = sub.add_parser("missing", help="station 3, first step (AI): which features does the project not have yet?")
    ms.add_argument("--again", action="store_true", help="ask again, also when a list is saved")
    ms.set_defaults(func=cmd_missing)

    b = sub.add_parser("build", help="stage 3: developer, alternative developer and tester, blind")
    b.add_argument("slugs", nargs="*", help="task folders under .cache/opportunity/.../specs (default: all)")
    b.add_argument("--roles", help="comma-separated: developer,alt_developer,tester (default: all)")
    b.add_argument("--fresh", help="comma-separated roles to throw away and rebuild (next round)")
    b.set_defaults(func=cmd_build)

    sz = sub.add_parser("size", help="difficulty of packed tasks = task size (plain code), sealed again")
    sz.add_argument("tasks", nargs="*", default=["tasks"], help="packed task folders or a folder of them")
    sz.set_defaults(func=cmd_size)

    ev = sub.add_parser("evaluate", help="stage 3: compare the two answer keys and decide (plain code)")
    ev.add_argument("slugs", nargs="*")
    ev.add_argument("--rules-only", action="store_true", help="re-apply the rules to saved measurements (no Docker)")
    ev.set_defaults(func=cmd_evaluate)

    mu = sub.add_parser("mutate", help="plant mistakes in the answer keys; the hidden tests must catch them")
    mu.add_argument("slugs", nargs="*")
    mu.set_defaults(func=cmd_mutate)

    pr = sub.add_parser("evidence", help="write a proof sheet per packed task (free)")
    pr.add_argument("tasks", nargs="+", help="packed task folders, or folders of them")
    pr.set_defaults(func=cmd_evidence)

    fa = sub.add_parser("fairness", help="outside AI students solve packed tasks from the text alone (costs money)")
    fa.add_argument("tasks", nargs="+", help="packed task folders, e.g. tasks/ip-address-parameter-type")
    fa.add_argument("--budget", type=float, default=1.0, help="total dollars all fairness runs may spend (default 1)")
    fa.add_argument("--dry-run", action="store_true", help="only estimate the cost (free)")
    fa.set_defaults(func=cmd_fairness)

    rp = sub.add_parser("repair", help="fix the part at fault (wording or tests) for blocking findings, max 2 rounds")
    rp.add_argument("slugs", nargs="*")
    rp.set_defaults(func=cmd_repair)

    j = sub.add_parser("judge", help="pack the chosen answer key + tests, seal, run harbor nop/oracle")
    j.add_argument("slugs", nargs="*")
    j.add_argument("--out", default="tasks")
    j.add_argument("--jobs", default="jobs")
    j.add_argument("--no-harbor", action="store_true")
    j.set_defaults(func=cmd_judge)

    r = sub.add_parser("run", help="all stages for the named tasks, in parallel; resumes from saved files")
    r.add_argument("slugs", nargs="*")
    r.add_argument("--all", action="store_true", help="every task question under specs")
    r.add_argument("--out", default="tasks", help="where packed tasks go (default: tasks)")
    r.add_argument("--jobs", type=int, default=3, help="tasks at the same time (default 3)")
    r.add_argument("--budget", type=int, default=0, help="token limit for this run (0 = no own limit)")
    r.add_argument("--dry-run", action="store_true", help="only show the next step of each task; no AI calls")
    r.set_defaults(func=cmd_run)

    g = sub.add_parser("go", help="ONE command: give a folder; everything runs and shows live (money limit $25)")
    g.add_argument("folder", nargs="?", default="", help="the project folder (no folder: it asks)")
    g.add_argument("--tasks", type=int, default=6, help="how many NEW tasks to make (default 6; 0 = none)")
    g.add_argument("--harder", action="store_true",
                   help="harder tasks: ideas that change 3 or more modules, task texts with 8 to 15 rules")
    g.add_argument("--with-earlier", action="store_true",
                   help="also build and pack every task from earlier runs of this project (finished ones are "
                        "packed again for free)")
    g.add_argument("--jobs", type=int, default=3, help="tasks built at the same time (default 3)")
    g.add_argument("--limit", type=float, default=25.0, help="dollars before it asks for more (default 25)")
    g.add_argument("--no-page", action="store_true", help="do not open the live page")
    g.add_argument("--fresh", action="store_true",
                   help="start from first: old results of this project are moved to .cache/backup and the AI is "
                        "asked again (default: go on and reuse saved work)")
    g.add_argument("--effort", default="", choices=["", "minimal", "low", "medium", "high"],
                   help="how long a thinking model (gpt-5, gpt-6.2-sol) thinks first (default: as its settings file)")
    g.add_argument("--pause", action="store_true", help=argparse.SUPPRESS)   # the live page's start button
    g.set_defaults(func=cmd_go)

    e = sub.add_parser("pack-example", help="pack and judge a hand-written example task")
    e.add_argument("example", help="folder with instruction.md, solution.patch, test_task_feature.py")
    e.add_argument("--out", default="tasks")
    e.add_argument("--jobs", default="jobs")
    e.add_argument("--family", default="general")
    e.add_argument("--difficulty", default="medium")
    e.add_argument("--no-judge", action="store_true")
    e.set_defaults(func=cmd_pack_example)

    args = p.parse_args(argv)
    import os

    # every story line of this command says which module it belongs to (the live page groups by it)
    os.environ["EVOBENCH_STAGE"] = STAGE_OF.get(args.command, "")
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
