# EvoBench: technical explanation

Team Lunaryth, Innodata AI Hackathon 2026, Track 1 (Coding Task Factory).

This document covers how the factory works, why it is built this way, what we assumed, and which models, tools and
reused parts it depends on. It also explains how the tasks are made to differ, and what is still limited.
Results are in [evidence/README.md](evidence/README.md). How to run it is in [README.md](README.md).

---

## 1. What the factory does

EvoBench takes one real project at a pinned commit and turns it into Harbor 0.25 task packages. Each package holds a
feature request (`instruction.md`), a reference solution (`solution/`), hidden feature tests plus the project's own
tests as regression checks (`tests/`), a Docker environment and `task.toml`.

- **Target:** `pallets/click` 8.5.1, commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` (the release tag).
- **Output:** 12 tasks in `tasks/`. All 12 score 0.0 with no change and 1.0 with the reference solution in real
  Harbor 0.25.0. All 12 pass `harbor lint --select ALL` with 0 findings.
- **The rule we built around:** AI does the creative work. **Plain code makes every pass or fail decision.** No model
  ever decides whether a task is valid.

## 2. The pipeline

Six stations, run in order by a plain-Python orchestrator (`evobench/orchestrator.py`, one command:
`python -m evobench.cli go <project folder or settings file>`). Each station saves its results to disk, so a stopped
run carries on from where it stopped.

| Station | Folder | AI does | Plain code does |
|---|---|---|---|
| Map | `m1_reverse_engineering/` (scan) | nothing | Reads every file with `ast`; finds functions, classes, public API, tests; runs the test suite under coverage and records which test runs which function; records real call links from a test run; writes one SQLite "atlas" per project |
| M1 Understand | `m1_reverse_engineering/` | Reader lists what the project does today; Analyst groups the code into parts; Reviewer checks each statement next to its code | Rejects any statement whose cited proof line does not exist; computes all links between parts from facts, never from the AI |
| M2 Opportunity | `m2_opportunity/` | 4 personas (user, analyst, architect, QA) each propose features; an idea check asks "does this already exist?"; a spec writer writes `instruction.md` | Drops duplicates and anything in click upstream (pinned and newest `main`); scores ideas; picks a varied set (section 5); checks each spec's form (requirements, examples, real public names, no leaks) |
| M3 Build | `m3_forward_engineering/` | Before building, unclear points in the text are settled. Then three **blind** roles work at the same time: Developer and Alternative developer each write a solution without seeing tests; Tester writes the tests and "probes" without seeing any solution | Gives each role a private copy of the project and only the inputs it may see (fingerprinted in `role.json`); checks patches (source only, parses, line endings) and tests (each test tagged with its requirement `R<n>`, every requirement covered, public API only, no network, clock or randomness) |
| M4 Verify | `m4_verification/` | Mutator writes one realistic mistake per requirement and two cheats, without seeing the tests | Runs the hidden tests with no change and with each solution; runs the full existing suite per solution; runs the same probe inputs through both solutions and compares the outputs; plants the mistakes and automatic code mutations and checks the tests catch them; routes every finding by fixed rules |
| M5 Self-heal | `m5_self_healing/` | Repairs only the part found at fault: the wording, or the tests | Decides who is at fault; checks each repair; takes back rules a repair invented that neither solution follows (`undo.py`); stops after 2 rounds and records why |
| M6 Package | `m6_package_and_judge/` | nothing | Writes the Harbor folder, seals it (`MANIFEST.sha256`), runs Harbor nop/oracle, writes a one-page proof sheet |

### How a finding is routed (M4 → M5)

| What plain code sees | Who is at fault | What happens |
|---|---|---|
| A test fails with BOTH independent solutions | the test | repair the tests |
| The two solutions give different outputs for the same probe input, and the text never says which is right | the wording | repair the text, then add a test for the settled point |
| A planted mistake is not caught | the tests | make the tests stronger (own round limit; never discards a task) |
| A solution breaks an existing click test | that solution | the other solution is used, or the task is rebuilt |
| The text breaks existing behaviour | the task | the task is discarded with the reason |

## 3. Design decisions, and why

1. **Blind roles, enforced by code.** The solution writers never see the tests, and the test writer never sees a
   solution. Each role gets its own folder and a list of what is withheld. A task where both sides agree was not made to
   agree.
2. **Two independent solutions.** One reference solution can be wrong in a way its own author's tests share. Two
   solutions run on the same inputs (probes) expose gaps in the text and in the tests. Most teams generate the question,
   solution and tests in one AI job. We found no other team comparing two finished solutions on the same inputs.
3. **Plain code is the judge.** Model scores are not stable enough to decide validity, so every gate is a rule:
   Harbor rewards, test counts, mutation kills, probe agreement, seal checks.
4. **Mutation testing at two levels.** The first level is automatic code mutants on the lines each solution adds
   (comparisons, and/or, negations, dropped raises). The second is one AI-written realistic mistake per requirement,
   plus two cheats: a "names only" stub and a "hard-coded examples" version. The bar is: every requirement mistake
   caught, both cheats fail, and at least 80% of the code mutants caught.
5. **Hardened grader.** `tests/test.sh` restores the original tests from the base commit before grading. Tests run as
   an unprivileged user. Grading runs in Harbor's separate verifier container with no network, and only `/app/src` is
   carried over. We attacked our own grader with 6 fake solutions (`scripts/attack_grader.py`); all 6 score 0.0.
6. **Any AI, chosen in a settings file.** `config/models.*.yaml` sets the provider and model per role (Anthropic,
   OpenAI-compatible gateways, Gemini, DeepSeek, OpenRouter). There is a dollar limit that stops and asks before
   spending more.
7. **Claude Code mode (no API keys).** With `config/models.manual.yaml` the factory calls no AI. It leaves a question
   file or a private role folder and stops with exit code 3. The `/evobench` skill gives each open item to a fresh,
   separate Claude Code helper, so blindness is kept, and then re-runs the same command. The same plain-code checks
   apply. A refused answer goes back to the same helper with the problems listed, up to 3 tries, exactly like the API
   mode.
8. **Replay cache.** Every AI answer is saved (`.cache/llm.sqlite`), keyed by the exact question. A run can be repeated
   without keys, and an unchanged step costs nothing.
9. **Docker for everything.** Tests, probes and AI-written code run in offline containers without the AI keys in their
   environment. A local project folder goes into its image as a git bundle, so it builds the same way a GitHub project does.
10. **Careful use of AI.** A project is read once and every later task reuses that understanding. Every step gets at
    most 3 tries, and the checker tells the AI exactly what to fix. Saved answers make re-runs free. With Claude,
    **prompt caching** marks the long part of a question that is sent again: a builder's brief is shared by its look-up
    rounds and its final answer, and a retry repeats the question with the problems added at the end. Anthropic then
    bills that part at the cache rate (Sonnet 5.5: 5% of the input price). The saved-answer keys do not change, so replay
    still works.
11. **Live view.** `scripts/live.py` shows each run as it happens: what each role is doing, the decisions in plain
    words, and a 3D view of the stations. It only reads the run's story file. It also replays any past run.

## 4. Assumptions

- **Base commit.** click 8.5.1 (the release tag) is the clean, stable starting point. Its suite passes in our pinned
  image: **2,434 tests pass on Linux.** 27 tests that only run on Windows are not in `pass_to_pass`, because they
  cannot pass on Linux (`config/linux-tests/`).
- **Image.** All tasks use `python:3.12` pinned by digest, `pytest==8.4.1`, and click installed editable from `/app`.
- **What counts as new.** A feature is new if click 8.5.1 does not have it, the newest click `main` does not have it
  (`upstream.json`), it is not in the change log, and none of our earlier tasks covers
  it. This is checked by name lookups plus an AI "already exists?" review whose verdict only drops ideas (it never
  accepts one).
- **No network in tasks.** Feature tests, the reference solution and grading need no network.
- **Behaviour change, not bug fixes.** The idea prompts ask for new behaviour only and rule out bug fixes; every
  task adds a public feature (section 5).

## 5. How the tasks differ (variation strategy)

Variation is planned in code before any task text is written, not left to the AI:

- Every idea gets a **kind** (value-type, validation-rules, configuration, output-format, interaction,
  testing-tooling, security) and an **area** (the click module it lives in).
- The selector takes at most one idea per (area, kind) cell and at most 2 per kind or area. At least one task must be a
  security task. Ideas close to an existing task, or to what other teams built, are ranked lower.
- Duplicates across the 4 personas are merged before selection. An idea that repeats an earlier task is dropped by
  the idea check.
- **Variety is checked by plain code at three points** (`evobench/shared/variety.py`), with three signals: meaning
  (cosine of text-embedding-3-large vectors), shared rare words, and the same new public name. A **copy** (meaning
  >= 0.85, words >= 0.50, or the same new name) is refused; a **near** one (meaning >= 0.72 or words >= 0.40) is ranked
  down. (1) While choosing: every idea is compared with all earlier tasks of the project, and with the ideas already
  chosen. (2) When a task text is written: a text that is a copy of an earlier task is refused and a spare takes its
  place. (3) In the evidence: `evidence/README.md` shows each task's closest other task. Our 12: highest meaning 0.64
  (Path within / Option.requires), average 0.50, highest word overlap 0.34; no pair is near or a copy. A
  13th task (assert a prompt was shown) was removed on 6 Dec: it was close in topic to "record prompts" (both about
  prompts in CliRunner, meaning 0.68). It is kept in the archive and the variety check still compares with it.
- **Bigger tasks are preferred:** an idea estimated medium or hard gets +2, a small one -1, and at most 1 in every 3
  chosen tasks may be small (relaxed only when nothing else is left). The final difficulty is still measured from the
  finished task (task size).

The result for the 12 tasks:

| Task | Kind | click code changed by the reference | Feature tests |
|---|---|---|---|
| `click.Path(within=...)` rejects paths that escape a base folder | security | `types.py` | 54 |
| Secret options that never leak their value | security | `core.py` | 38 |
| IP address parameter type | value-type | `types.py`, `__init__.py` | 30 |
| `Option.requires`: options that must be given together | validation-rules | `core.py` | 82 |
| Report all parameter errors at once (`Context.collect_errors`) | validation-rules | `core.py`, `exceptions.py`, `__init__.py` | 62 |
| Descriptions for `Choice` values in help and completion | interaction | `core.py`, `types.py` | 59 |
| Selection menu for the terminal | interaction | `termui.py`, `__init__.py` | 34 |
| `click.spinner`: indeterminate progress indicator | interaction | `termui.py`, `__init__.py` | 34 |
| `click.echo_table` prints aligned tables | output-format | `termui.py`, `__init__.py` | 52 |
| Structured help output for groups | output-format | `core.py` | 22 |
| True color detection utility | configuration | `_compat.py`, `__init__.py` | 11 |
| Record prompts and unread input on the `CliRunner` result | testing-tooling | `testing.py` | 65 |

That is 7 kinds over 7 click modules, and each task changes behaviour, not wording. (Within one run at most 2 tasks
share a kind; across runs "interaction" now has 3: Choice descriptions, selection menu, spinner.)

**Difficulty belongs to the task and is counted by plain code** (`evobench/m6_package_and_judge/size.py`), so it does
not depend on which AI models are available. Four counts give 0, 1 or 2 points each: rules in the task text (1 point
from 9, 2 from 12), files the reference changes (2 / 3), lines it adds (40 / 70) and secret tests (30 / 60). Total
0-2 = easy, 3-5 = medium, 6-8 = hard. It is written into `task.toml` (`difficulty`, with the counts in
`difficulty_source`) when a task is packed. Result: **2 easy, 7 medium, 3 hard** (Option.requires, report all errors,
spinner).

Separately, two strong outside AI "students" (Claude Sonnet 5.5 and Claude Opus 5.5) solve each task from its text
alone, in one try ("Solved by" on the proof sheets): each solved 11 of 12. They check that the text is enough for an
outsider, and show how today's top models do; they do not set the difficulty label. For bigger tasks, `go --harder`
asks for features that change 3 or more modules with 8 to 15 rules; plain code refuses smaller ideas.

## 6. Validation evidence

Everything below was measured by plain code. It can be repeated without AI or keys (commands in README.md).

| Check | Result for the 12 tasks |
|---|---|
| Harbor 0.25.0, no change (`-a nop`) | 0.0 for all 12 |
| Harbor 0.25.0, reference solution (`-a oracle`) | 1.0 for all 12; about 60–85 s per run |
| Existing click tests kept by the reference | 2,434 of 2,434 (2,435 in two tasks) |
| `harbor lint --select ALL` | 0 findings |
| Planted requirement mistakes caught | 132 of 132 |
| Cheats that fail (names-only, hard-coded examples) | 24 of 24 |
| Grader attacks blocked | 6 of 6 |
| Two separate solutions agree on probe inputs | 387 of 387 inputs |
| Difficulty (task size, plain code) | 2 easy, 7 medium, 3 hard |
| Outside students (all 12 tasks) | Claude Sonnet 5.5 solved 11 of 12; Claude Opus 5.5 solved 11 of 12 (different ones) |
| Seal | `python -m evobench.cli verify tasks`: 12 intact, combined fingerprint `a795d7d6…cd195bfd` |

**The same factory with another AI company** ([evidence/other-model-run](evidence/other-model-run/README.md)): a
teammate ran the unchanged factory with OpenAI's gpt-6.2-sol for every role. It produced two complete tasks (both blind
answers passed every secret test, planted mistakes caught 13/13 and 8/8, both cheats failed, verdict strong). Only the
settings file differed. Our variety check then rated them a **copy** of our spinner task (same new name `click.spinner`, meaning
0.84) and **near** our secret-options task (meaning 0.76), so they were not submitted ([evidence/variety-check-example.md](evidence/variety-check-example.md)).
They are kept as "evidence only": future runs compare new ideas with them but never build or pack them.

Failure cases are part of the evidence. Tasks the factory threw away, and why, are in
`reports/rejection-audit.md`. Each proof sheet (`evidence/tasks/<task>.md`) lists its repair rounds and any known
limits. The raw files behind every number are in `evidence/work/<task>/`.

## 7. Models, tools and reused parts (full declaration)

### AI models

| Used for | Model | How it was reached |
|---|---|---|
| Understanding click (M1); ideas, task texts, solutions, tests and repairs (M2–M5) for 6 tasks (echo-table, path-within, choice descriptions, option-requires, record-prompts, report-all) | Claude Opus 5.5 | Claude Code (Claude Code mode, separate helper per role) |
| Solutions and tests for 4 tasks (ip-address, selection-menu, structured-help, true-color); ideas and task texts for those tasks | DeepSeek-V4-Pro | OpenAI-compatible Azure gateway |
| Second solution of structured-help; repairs | gpt-5 | the same gateway |
| The secret-options task: reading click, the idea and the task text, in the end-to-end run of 5 Dec | Claude Sonnet 5.5 | Anthropic API |
| The secret-options task: both solutions, tests, wording repair, test repairs (6 Dec) | Claude Opus 5.5 | Claude Code (separate helper per role) |
| The spinner task: every role, end to end in one run (6 Dec) | Claude Sonnet 5.5 | Anthropic API |
| Planted mistakes for every task except the spinner | Claude Opus 5.5 | Claude Code |
| Outside students (6 Dec, all 12 tasks) | Claude Sonnet 5.5 and Claude Opus 5.5 | Anthropic API |
| Earlier student (4 Dec only, replaced; no longer in the proof sheets) | NVIDIA Nemotron 3 Ultra (free) | OpenRouter |
| Ordering search results by meaning (feature index) | text-embedding-3-large | the same gateway; vectors saved once |
| Building this factory (writing and reviewing its code) | Claude Code (Claude Opus 5.5) | developer tool |

Each task's proof sheet names the exact model behind each of its parts. Each run records the provider and model per
role in `runs/<id>/` and in the replay cache.

Also tried, not used: Qwen3-Embedding-0.6B (a free local embedding model), compared with text-embedding-3-large on our
own data. It is not part of the factory.

### Tools and libraries

| Tool | Use |
|---|---|
| Harbor 0.25.0 | official task format, lint, nop/oracle grading |
| Docker 28 | every test, probe and grading run |
| Python 3.12, pytest 8.4.1, coverage.py 7.18.0 + pytest-cov 7.1.0 | test runs, the per-test coverage map |
| pydantic, PyYAML, python-dotenv | settings and checked AI answers |
| anthropic, openai, google-genai SDKs | AI calls (only the provider in use) |
| ruff | code checks of the factory |
| three.js 0.170 (MIT licence, copied into `scripts/static/three/`) | the 3D view of the live page |
| Claude Code skill + agent files (`.claude/`) | Claude Code mode |

### Reused parts and ideas

- **Harbor templates:** the task layout, `task.toml` fields and the reward rule follow the official Harbor 0.25 format
  and the participant guide.
- **Ideas from other teams' public repositories** (studied 1–4 Dec): the `task.toml` settings that make `harbor lint`
  clean (separate verifier, no network, non-root agent user, pinned image) follow what the strongest public entries
  did. Features other teams already built are allowed but ranked lower in M2. No code was copied.
- **click** itself (BSD-3-Clause) is the target project and is not changed outside the tasks.

## 8. Known limits, and where people stepped in

We list these openly:

- **Big is not the same as unsolvable.** By task size 3 tasks are hard, yet each strong student solved 11 of 12 tasks
  (both solved the 3 hard ones). Size measures how much a solver must get right; the tasks separate today's strongest
  models only a little. The students are one AI company (Anthropic), so they may share blind spots.
- **Same AI family on both sides** in several tasks (both solutions written by DeepSeek-V4-Pro, or both by Claude
  Opus 5.5). Their shared blind spots could hide a gap. Mitigations: the strict "different route" brief for the
  second solution, a measured diversity score, and outside students from another model.
- **Students answer without running code.** A full coding agent would probably score higher.
- **Human steps during development.** The 11 tasks were made from 2 to 4 Dec while the factory was still being built,
  so a few steps were done by hand and are recorded:
  - The first 6 task texts (DeepSeek, 2 Dec) were checked against click's source, and wrong example outputs were
    corrected (`scripts/spec_review.py`; old versions kept). This led to the automatic code-facts step in M2.
  - One reference solution (true-color) was corrected after an independent check found it ignored a requirement. Its
    proof sheet says so, and the correction is kept in its evidence folder.
  - Five tasks were first made on click's unreleased `main`, then moved to the 8.5.1 release without AI. They were
    re-measured there (all hidden tests, probes and Harbor).

  Most of these steps now have an automatic equivalent in the factory: code facts in the spec writer's prompt, the
  clarify step before building, and the undo rule for invented requirements. The secret-options task was made by the finished
  factory end to end with no hand edits: the click run of 5 Dec (API) read click, invented and wrote it, and stopped
  at its money limit while building; on 6 Dec the same factory finished it in Claude Code mode (blind builders,
  wording and test repairs, planted mistakes 10 of 10, Harbor 0.0 / 1.0). The spinner task was made in ONE run of
  the finished factory with the Anthropic API (6 Dec, about $1.68 including re-reading click): new idea (2 copies of
  earlier tasks dropped by the variety check), task text, blind build, 1 repair round, planted mistakes 12 of 12,
  packed; Harbor 0.0 / 1.0. No hand edits.
- **Grader limit:** the code under test runs in the same Python process as the tests, so a cheat that recognised our
  trap tests could still get past them.

## 9. Run it

### On a computer with Python and Docker

```bash
pip install -r requirements.txt
python scripts/harbor_all.py                   # Harbor lint + nop + oracle for every task (no AI, no keys)
python scripts/recheck.py <task>               # plant the mistakes again for one task (no AI)
python -m evobench.cli verify tasks            # seal check
python -m evobench.cli go config/target.click-8.5.1.yaml --tasks 1   # make a new task (AI keys in .env; asks at $25)
python scripts/live.py                         # live page: http://127.0.0.1:8766
```

### Run it in Docker

The factory itself has a Dockerfile. Inside the container it uses the computer's Docker through the socket, so the
project folder must be mounted at the **same path** (use Linux, macOS or WSL):

```bash
docker build -t evobench .
docker run --rm evobench                       # the factory's unit tests
mkdir -p .cache/tmp                            # the factory's temporary files (shared with Docker)
docker run --rm -it -v /var/run/docker.sock:/var/run/docker.sock -v "$PWD:$PWD" -w "$PWD" \
    -e TMPDIR="$PWD/.cache/tmp" evobench python scripts/harbor_all.py
# making new tasks also needs the keys:  add  --env-file .env  and run  python -m evobench.cli go ...
```

Tested on 5 Dec 2026 from WSL Ubuntu 22.04 with Docker 28.3.2: inside the container the unit tests pass (3 Windows-only
tests skipped), and `harbor_all.py` gave `true-color-detection-utility` 0.0 / 1.0 with 2,434 of 2,434 old tests kept.

## 10. Where things are

| Path | Contents |
|---|---|
| `tasks/` | the 12 Harbor task packages |
| `evidence/` | proof sheets, Harbor results, mutation and fairness raw files, grader attacks |
| `evobench/` | the factory: `shared/`, `m1_` … `m6_`, `orchestrator.py`, `go.py`, `cli.py` |
| `config/` | project settings (`target.*.yaml`) and AI settings (`models.*.yaml`) |
| `scripts/` | Harbor runner, recheck, grader attacks, live page, helper scripts for Claude Code roles |
| `tests/` | the factory's own unit tests |
| `reports/` | rejection audit, search check, click story diagram |
