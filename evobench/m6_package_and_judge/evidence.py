"""Proof sheets: one page per packed task plus a summary, made by plain code from the saved check results.

Reads  the packed tasks, evidence/harbor/results.json (scripts/harbor_all.py), evidence/fairness/<task>/report.json and
       evidence/work/<task>/: the raw evaluation, mutation and repair files, copied from .cache (not in the repository).
Writes evidence/README.md and evidence/tasks/<task>.md. A check that has not run is written as "not run":
a missing result is never shown as a pass.
"""

from __future__ import annotations

import json
import re
import shutil
import tomllib
from pathlib import Path

from evobench.m3_forward_engineering.station import specs_dir
from evobench.m3_forward_engineering.workspace import build_root
from evobench.shared.config import CACHE_DIR, PROJECT_ROOT
from evobench.shared.target import Target
from evobench.m6_package_and_judge import size as task_size
from evobench.shared.textio import read_text, write_text

NOT_RUN = "not run"
ROLE_NAMES = {"developer": "Answer 1", "alt_developer": "Answer 2 (written separately)", "tester": "Hidden tests",
              "mutator": "Planted mistakes"}


def _json(path: Path):
    return json.loads(read_text(path)) if path.exists() else None


RAW = ("evaluation.json", "mutation.json", "mutation.md", "repair-history.json", "known-limits.json", "known-gaps.json",
       "CORRECTIONS.json", "clarity.json", *(f"{r}/{f}" for r in ROLE_NAMES for f in ("result.json", "role.json",
                                                                                      "BRIEF.md")))


def save_work(target: Target, slug: str, evidence: Path, cache_dir: Path = CACHE_DIR) -> Path:
    """Copies the raw files behind a proof sheet into evidence/work/<task>, without paths of this computer.
    Without the working files (a judge's computer) the saved copy stays as it is. scripts/recheck.py uses it."""
    source, dest = build_root(target, cache_dir) / slug, evidence / "work" / slug
    if not (source / "evaluation.json").exists():
        return dest
    if dest.exists():
        shutil.rmtree(dest)
    spec = specs_dir(target, cache_dir) / slug
    files = [(source / n, n) for n in RAW] + [(spec / n, f"spec/{n}") for n in ("instruction.md", "spec.json")]
    for src, name in files:
        if src.exists():
            (dest / name).parent.mkdir(parents=True, exist_ok=True)
            write_text(dest / name, _PATH.sub("<project>/", read_text(src)))
    return dest


_PATH = re.compile(r"[A-Za-z]:[\\\\/](?:[^\n\"'`|<>*?]*?[\\\\/])?(?:Lunaryth-milestone1|EvoBench)(?![\w-])[\\\\/]*")


def _models(folder: Path) -> dict[str, str]:
    out = {}
    for role in ROLE_NAMES:
        saved = _json(folder / role / "result.json")
        if saved:
            rec = saved["record"]
            out[role] = rec["model"] if rec["provider"] == "manual" else f"{rec['model']} ({rec['provider']})"
    return out


def collect(target: Target, task: Path, evidence: Path, cache_dir: Path = CACHE_DIR) -> dict:
    """Everything known about one packed task, as plain values."""
    work = save_work(target, task.name, evidence, cache_dir)
    meta = tomllib.loads(read_text(task / "task.toml"))["metadata"]
    harbor = next((t for t in (_json(evidence / "harbor" / "results.json") or {"tasks": []})["tasks"]
                   if t["task"] == task.name), None)
    history = _json(work / "repair-history.json") or {}
    return {"name": task.name, "title": read_text(task / "instruction.md").splitlines()[0].lstrip("# ").strip(),
            "kind": meta["family"], "harbor": harbor, "evaluation": _json(work / "evaluation.json"),
            "mutation": _json(work / "mutation.json"),
            "fairness": _json(evidence / "fairness" / task.name / "report.json"),
            "rounds": history.get("rounds", []), "undone": history.get("undone", []),
            "limits": _json(work / "known-limits.json") or [], "gaps": _json(work / "known-gaps.json") or [],
            "corrections": _json(work / "CORRECTIONS.json") or [], "models": _models(work),
            "size": task_size.of_task(task)}


def _mutation(d: dict) -> str:
    m = d["mutation"]
    return f"{m['requirement_mutants_killed']}" if m else NOT_RUN


def _harbor(d: dict) -> str:
    h = d["harbor"]
    return f"{h['nop']['reward']} / {h['oracle']['reward']}" if h else NOT_RUN


def sheet(d: dict) -> str:
    h, m, ev, fair = d["harbor"], d["mutation"], d["evaluation"], d["fairness"]
    out = [f"# {d['title']}", "", f"Task `{d['name']}` ({d['kind']}). Every result below was measured by plain code.",
           "",
           "| Check | Result |", "|---|---|", f"| Harbor score: no change / our answer | {_harbor(d)} |",
           f"| Difficulty (task size, plain code) | {d['size'].label}: {d['size'].points} of 8 points "
           f"({d['size'].rules} rules, {d['size'].files} file(s), {d['size'].added} lines added, "
           f"{d['size'].tests} secret tests) |"]
    if h:
        out += [f"| New tests passed by our answer | {h['oracle'].get('new_tests')} |",
                f"| Existing tests still passing | {h['oracle'].get('old_tests')} |",
                f"| `harbor lint --select ALL` | {'0 problems' if h['lint_clean'] else 'problems found'} |"]
    if m:
        code = "; ".join(f"{s['killed']} of {s['total'] - s['likely_equivalent'] - s['invalid']}"
                         for s in m["code_scores"])
        out += [f"| Planted mistakes caught, one per requirement | {m['requirement_mutants_killed']} |",
                f"| Automatic code changes caught (answer 1; answer 2) | {code} |",
                f"| Cheating attempts that fail | {m['cheats_failed']} |"]
    else:
        out.append(f"| Planted mistakes | {NOT_RUN} |")
    if ev:
        out += [f"| Two separate answers agree | {ev['probes_agree']} of {ev['probes_compared']} inputs |",
                f"| How different the two answers are (0 to 1) | {ev['diversity']['score']} |"]
    if fair:
        out.append(f"| Solved by strong AI models from the text alone | {fair['solve_rate']} |")
        out += ["", "## Outside students", "", "| Model | Score | New tests | Existing tests broken | Cost |",
                "|---|---|---|---|---|"]
        out += [f"| {s['model']} | {s['reward']} | {s['new_passed']}/{s['new_total']} | {len(s['broken_old'])} | "
                f"${s['usd'] or 0:.2f} |" for s in fair["students"]]
    out += ["", "## Who made it", ""] + [f"- {ROLE_NAMES[r]}: {name}" for r, name in d["models"].items()]
    out += ["", "## History and open points", ""]
    notes = [f"Repair rounds: {len(d['rounds'])}."] if d["rounds"] else ["No repair was needed."]
    notes += [f"Taken back: a repair had added rules that neither answer follows ({len(u['tests'])} tests removed or "
              "restored)." for u in d["undone"]]
    notes += [f"Corrected by hand, not blind ({c['date']}): {c['why']}." for c in d["corrections"]]
    notes += [f"Known limit (not tested): {x['detail']}" for x in d["limits"]]
    notes += [f"Known gap in the tests: {x}" for x in d["gaps"]]
    if fair:
        notes += [f"Not settled by the text (requirement {', '.join(map(str, f['requirements']))}); students read it "
                  "differently from us." for f in fair["findings"] if f["kind"] == "unclear-text"]
    return "\n".join(out + [f"- {n}" for n in notes]) + "\n"


def variety_table(tasks: list[Path], embedding=None) -> list[str]:
    """For each task: its closest other task (by meaning when an embedding model is set and its vectors are saved,
    else by shared words), the overlap numbers, and the code both reference solutions change (plain code)."""
    from evobench.m2_opportunity.atlas_facts import meanings
    from evobench.shared import variety

    if len(tasks) < 2:
        return []
    texts = [read_text(t / "instruction.md") for t in tasks]
    code = [variety.changed_code(read_text(next((t / "solution").glob("*.patch")))) for t in tasks]
    embedder = None
    if embedding is not None:
        from evobench.shared.llm.embeddings import Embedder
        embedder = Embedder(embedding)
    vecs = meanings(texts, embedder)
    by = "meaning" if all(v is not None for v in vecs) else "words"
    rows, worst = [], "different"
    for i, t in enumerate(tasks):
        cmp = [(j, variety.compare(texts[i], texts[j], vecs[i], vecs[j])) for j in range(len(tasks)) if j != i]
        j, c = max(cmp, key=lambda x: (x[1]["meaning"] or 0) if by == "meaning" else x[1]["words"])
        same = sorted(code[i] & code[j])
        worst = "copy" if "copy" in (worst, c["verdict"]) else "near" if "near" in (worst, c["verdict"]) else worst
        rows.append(f"| {t.name} | {tasks[j].name} | {c['meaning'] if c['meaning'] is not None else '-'} | "
                    f"{c['words']} | {', '.join(same) if same else 'none'} | {c['verdict']} |")
    return ["", "## How different the tasks are", "",
            "For each task, its closest other task. Meaning = cosine of the texts' embeddings "
            "(text-embedding-3-large); words = shared rare words (0 = nothing shared, 1 = identical). "
            f"Closest by {by}. A copy (meaning >= {variety.MEANING_COPY}, words >= {variety.WORDS_COPY}, "
            "or the same new public name) is "
            f"refused by the factory; near (meaning >= {variety.MEANING_NEAR} or words >= {variety.WORDS_NEAR}) is "
            f"ranked down. Result: {'no pair is near or a copy' if worst == 'different' else 'see the verdicts'}.",
            "", "| Task | Closest other task | Meaning | Words | Same code changed | Verdict |",
            "|---|---|---|---|---|---|", *rows]


def build(target: Target, tasks: list[Path], evidence: Path = PROJECT_ROOT / "evidence",
          cache_dir: Path = CACHE_DIR, embedding=None) -> list[dict]:
    rows = [collect(target, t, evidence, cache_dir) for t in tasks]
    (evidence / "tasks").mkdir(parents=True, exist_ok=True)
    for d in rows:
        write_text(evidence / "tasks" / f"{d['name']}.md", sheet(d))
    where = f"{target.repository} {target.base_tag} (`{target.base_commit}`)"
    out = ["# Evidence", "", f"{len(rows)} tasks for {where}.", "",
           "| Task | Harbor: no change / our answer | Planted mistakes caught | Failed cheats | "
           "Difficulty (task size) | Solved by AIs |",
           "|---|---|---|---|---|---|"]
    for d in rows:
        fair, m = d["fairness"], d["mutation"]
        out.append(f"| [{d['title']}](tasks/{d['name']}.md) | {_harbor(d)} | {_mutation(d)} | "
                   f"{m['cheats_failed'] if m else NOT_RUN} | {d['size'].label} ({d['size'].points}/8) | "
                   f"{fair['solve_rate'] if fair else NOT_RUN} |")
    out += variety_table(tasks, embedding)
    attacks = _json(evidence / "attacks" / "results.json") or []
    if attacks:
        out += ["", "## Attempts to fake the score", "",
                "These \"solutions\" build nothing and only attack the grader. Each must score 0.0. "
                "Repeat: `python scripts/attack_grader.py`.", "", "| Attack | Score |", "|---|---|"]
        out += [f"| {a['what'][0].upper() + a['what'][1:]} | {a['score']} |" for a in attacks]
        out += ["", "Limit: the code under test runs in the same program as the tests, so a cheat that recognises the "
                "trap tests could still get past them."]
    out += ["", "The raw files behind every result are in `work/<task>/` (paths of our computers are shown as "
            "`<project>/`).",
            "Repeat the planted-mistakes test (Docker, no AI, no keys): `python scripts/recheck.py <task>`.",
            "Repeat the Harbor check (Docker, no AI, no keys): `python scripts/harbor_all.py`.",
            "Check that no task file was changed: `python -m evobench.cli verify "
            + " ".join(sorted({t.parent.name for t in tasks})) + "`."]
    write_text(evidence / "README.md", "\n".join(out) + "\n")
    return rows
