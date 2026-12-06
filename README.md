# EvoBench: a factory that makes coding tasks

[![ci](https://github.com/dineshkannan2311/Lunaryth_EvoBench/actions/workflows/ci.yml/badge.svg)](https://github.com/dineshkannan2311/Lunaryth_EvoBench/actions/workflows/ci.yml)

Team Lunaryth, Innodata AI Hackathon, Track 1 (Coding Task Factory).

EvoBench reads a real Python project and produces new coding tasks for it: a feature request, a working solution, and
hidden tests that grade any other solution. The tasks here are for [pallets/click](https://github.com/pallets/click)
8.5.1 (commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`), in Harbor 0.25 format.

**See the results first:** [evidence/README.md](evidence/README.md) lists every task with its checks and links to a
one-page proof sheet for each. **How it works, design choices, assumptions and every model and tool used:**
[TECHNICAL.md](TECHNICAL.md). The same factory with another AI company (gpt-6.2-sol), and the variety check catching
a copy on real data: [evidence/other-model-run](evidence/other-model-run/README.md),
[evidence/variety-check-example.md](evidence/variety-check-example.md).

## At a glance

- **12 tasks for click 8.5.1.** Each scores 0.0 untouched and 1.0 with its reference answer in Harbor 0.25.0, and keeps all 2,434 existing click tests passing.
- **132 of 132 planted mistakes caught**, and every cheating attempt fails.
- **Two answers written blind** (neither saw the tests) agree on 387 of 387 inputs.
- **Difficulty measured from each task**, not guessed: 2 easy, 7 medium, 3 hard. No two tasks are alike.
- **One task (the spinner) was made end to end in one run**, with no hand edits.

Proof for every task: [evidence/README.md](evidence/README.md). How it works: [TECHNICAL.md](TECHNICAL.md). Watch a real run: [the replay](https://dineshkannan2311.github.io/Lunaryth_EvoBench/).

## Check one task in 3 minutes

Docker running, then (any task folder under `tasks/` works):

```bash
pip install -r requirements.txt
harbor run -p tasks/spinner-indeterminate-progress-indicator -a nop    -k 1 -o jobs/nop    --no-delete -y   # must be 0.0
harbor run -p tasks/spinner-indeterminate-progress-indicator -a oracle -k 1 -o jobs/oracle --no-delete -y   # must be 1.0
```

## Check the tasks yourself (no AI, no keys)

You need Docker and Python 3.11 or newer. Allow about 2 minutes per task.

```bash
pip install -r requirements.txt
python scripts/harbor_all.py        # harbor lint, nop (must be 0.0) and oracle (must be 1.0) for every task
python scripts/recheck.py ip-address-parameter-type   # plants the mistakes again: do the tests notice them?
python -m evobench.cli verify tasks # no task file changed since it was sealed
python -m pytest -q tests           # the factory's own unit tests
```

Or in Docker, with nothing installed but Docker (Linux, macOS or WSL; details in TECHNICAL.md, section 9):

```bash
docker build -t evobench . && mkdir -p .cache/tmp
docker run --rm -it -v /var/run/docker.sock:/var/run/docker.sock -v "$PWD:$PWD" -w "$PWD" \
    -e TMPDIR="$PWD/.cache/tmp" evobench python scripts/harbor_all.py
```

## How a task is made

AI does the creative work. Plain code makes every pass or fail decision.

```mermaid
flowchart LR
    A[Project] --> B[Map the code and its tests]
    B --> C[Invent a feature click does not have]
    C --> D[Answer 1]
    C --> E[Answer 2, written separately]
    C --> T[Hidden tests]
    D --> V{Check}
    E --> V
    T --> V
    V -->|unclear text or weak tests| R[Repair only that part]
    R --> V
    V -->|sound| M{Plant mistakes}
    M -->|some not noticed| R
    M -->|all noticed| P[Pack and seal]
```

- **Blind roles.** The AIs that write the answers never see the tests. The AI that writes the tests never sees an answer.
- **Two answers.** Both must pass the hidden tests and keep click's existing tests passing. The same inputs run through
  both, and any difference points to unclear wording or a missing test.
- **Planted mistakes.** One realistic mistake per requirement, automatic code changes, and two cheating attempts. The tests
  must notice them, or they are made stronger.
- **Repairs that cannot run away.** Fixed rules decide whether the text or the tests are at fault. If a repair adds a rule
  that neither answer follows, plain code takes it back.
- **Outside students.** AI models that had no part in making a task solve it from its text alone. This shows whether the
  text is fair and how hard the task is.
- **Safe grading.** Solutions are graded in a fresh container with no internet. Only the solver's `src` folder is carried
  over, so editing the tests does not help.

## Watch it

```bash
python scripts/live.py              # then open http://127.0.0.1:8766
```

Three parts: the tasks of a run and every finished task with its proof (left), what the factory is doing in plain words
(middle), and a 3D arena where cute planet toys act out the architecture as it runs (right). It replays any recorded run,
and without one it shows a guided tour that is clearly marked as an example. One page does everything: **New run**
(top right) starts a run in its own window (the money question is asked there) and the page then follows that run
live. If a browser cannot show 3D, the left and middle parts still work and the right side says why.

## Run the factory on a project

```bash
cp .env.example .env                          # add your own AI keys; this file is never committed
python -m evobench.cli go "path/to/project"   # costs money; stops and asks at $25
```

`config/models.*.yaml` chooses the AI for each role. No code changes are needed.

### Two ways to run: AI keys or Claude Code

| | With AI keys | With Claude Code (no keys) |
|---|---|---|
| Start | `python -m evobench.cli go "path/to/project"`, or "▶ New run" on the page | open this folder in Claude Code and type `/evobench path/to/project`, or "▶ New run" → **Claude Code** |
| Who does the AI work | the models in `config/models.*.yaml`, called by the factory | separate Claude Code helper agents, one fresh agent per role |
| Cost | API money, with a dollar limit that asks before going on | the user's Claude Code usage |
| Checks | the same plain-code checks: Harbor, planted mistakes, two answers compared | the same |
| Live page | http://127.0.0.1:8766 | the same page; it also shows "waiting for Claude Code" and which role is open |

In Claude Code mode (`config/models.manual.yaml`) the factory calls no AI. When it needs AI work it leaves a question
file or a private folder for one role and stops. The `/evobench` skill (`.claude/skills/evobench/`) gives each open
item to its own fresh helper (`.claude/agents/evobench-role.md`) that sees only that item, so the answer writers never
see the tests and the test writer never sees an answer. Then it runs the same command again, until the tasks are
packed. `python scripts/claude_code_pending.py` lists what is waiting at any time. Most tasks in this repository were
built this way; each proof sheet names the model.

## Where things are

| Folder | Contents |
|---|---|
| `tasks/` | The 12 finished tasks |
| `evidence/` | Proof sheets, the raw files behind them, Harbor results, and the outside students' solutions |
| `evobench/` | The factory, one folder per station (`m1_` to `m6_`) |
| `config/` | AI and project settings |
| `tests/` | The factory's own unit tests |

## AI models and tools used

Each proof sheet names the models behind that task.

| Used for | Models and tools |
|---|---|
| Writing answers, tests and planted mistakes | DeepSeek-V4-Pro, gpt-5, Claude Opus 5.5 (through Claude Code) |
| Repairs | gpt-5, Claude Opus 5.5 (through Claude Code) |
| Outside students | Claude Sonnet 5.5, Claude Opus 5.5 (Nemotron 3 Ultra once, on 4 Dec) |
| Searching code by meaning | text-embedding-3-large |
| Building the factory | Claude Code |
| Running and grading | Harbor 0.25, Docker, pytest, coverage.py |
| The 3D arena page | three.js 0.170 (MIT licence, copied into `scripts/static/three/`) |

## Known limits

- Difficulty is the task's size, counted by plain code (2 easy, 7 medium, 3 hard). Top models still solve most tasks:
  Claude Sonnet 5.5 and Claude Opus 5.5 each solved 11 of the 12 from the text alone.
- In several tasks both answers come from the same AI company, so they may share a blind spot.
- Students answer without running code. A full coding agent would probably do better.
- One answer was corrected by hand after an independent check found a mistake. Its proof sheet says so.
- Making new tasks needs AI keys. The finished tasks can be checked without any.
