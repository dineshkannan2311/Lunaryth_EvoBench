# EvoBench: a factory that makes coding tasks

[![ci](https://github.com/dineshkannan2311/Lunaryth_EvoBench/actions/workflows/ci.yml/badge.svg)](https://github.com/dineshkannan2311/Lunaryth_EvoBench/actions/workflows/ci.yml)

Team Lunaryth · Innodata AI Hackathon · Track 1: Coding Task Factory

**[Video](https://drive.google.com/file/d/1EyD2cquCxqUpCMZJvGZPt7AVMdQ1oQO_/view?usp=sharing)** ·
**[Live replay](https://dineshkannan2311.github.io/Lunaryth_EvoBench/)** ·
**[Deck (PDF)](media/EvoBench-deck.pdf)** ·
**[Evidence](evidence/README.md)** ·
**[Technical write-up](TECHNICAL.md)**

EvoBench reads a real Python project and produces new coding tasks for it: a feature request, a working solution, and
hidden tests that grade any other solution. The tasks here are for [pallets/click](https://github.com/pallets/click)
8.5.1 (commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`), in Harbor 0.25 format.

![The EvoBench live page replaying a real run](media/live-page.png)
*The live page replaying a real run: progress (left), what the AI is doing in plain words (middle), and the
architecture acting it out (right).*

**Contents:** [Results](#results) · [What makes it different](#what-makes-it-different) ·
[Check one task in 3 minutes](#check-one-task-in-3-minutes) · [Check every task](#check-every-task-no-ai-no-keys) ·
[How a task is made](#how-a-task-is-made) · [Watch it](#watch-it) · [Run the factory](#run-the-factory-on-a-project) ·
[Cost](#cost) · [Where things are](#where-things-are) · [Models and tools](#ai-models-and-tools-used) ·
[Known limits](#known-limits)

## Results

| 12 tasks | 0.0 → 1.0 | 132 / 132 | 387 / 387 | 0 |
|:---:|:---:|:---:|:---:|:---:|
| for click 8.5.1 | Harbor 0.25.0, every task | planted mistakes caught | inputs where both blind answers agree | of 2,434 old click tests broken |

- **Difficulty measured from each task**, not guessed: 2 easy, 7 medium, 3 hard. No two tasks are alike, and every
  cheating attempt fails.
- **One task (the spinner) was made end to end in one run**, with no hand edits.

Every task has a one-page proof sheet: [evidence/README.md](evidence/README.md). The same factory with another AI
company (gpt-6.2-sol), and the variety check catching a copy on real data:
[evidence/other-model-run](evidence/other-model-run/README.md),
[evidence/variety-check-example.md](evidence/variety-check-example.md).

## What makes it different

- **Two blind answers, compared on the same inputs.** Two answers are written without seeing the tests. Both must
  pass, and the same inputs run through both; any difference points to unclear wording or a missing test.
- **Plain code makes every pass or fail decision.** AI invents, writes and repairs. It never judges.
- **Two ways to run.** With AI keys through the API, or inside Claude Code with no keys at all. The checks and the
  evidence are the same in both.
- **Self-correcting AI, kept cheap.** Plain code checks every AI answer and sends a refused one back with the exact
  problems. Prompt caching bills the repeated text at 5% of the normal price, so retries cost little.
- **A variety check by meaning.** Embeddings compare every new idea with the earlier tasks. It caught a real copy made
  by another AI company ([example](evidence/variety-check-example.md)).

## Check one task in 3 minutes

Docker running, then (any task folder under `tasks/` works):

```bash
pip install -r requirements.txt
harbor run -p tasks/spinner-indeterminate-progress-indicator -a nop    -k 1 -o jobs/nop    --no-delete -y   # must be 0.0
harbor run -p tasks/spinner-indeterminate-progress-indicator -a oracle -k 1 -o jobs/oracle --no-delete -y   # must be 1.0
```

## Check every task (no AI, no keys)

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

- **Blind roles.** The AIs that write the answers never see the tests. The AI that writes the tests never sees an
  answer.
- **Two answers.** Both must pass the hidden tests and keep click's existing tests passing. The same inputs run through
  both, and any difference points to unclear wording or a missing test.
- **Planted mistakes.** One realistic mistake per requirement, automatic code changes, and two cheating attempts. The
  tests must notice them, or they are made stronger.
- **Repairs that cannot run away.** Fixed rules decide whether the text or the tests are at fault. If a repair adds a
  rule that neither answer follows, plain code takes it back.
- **Outside students.** AI models that had no part in making a task solve it from its text alone. This shows whether
  the text is fair and how hard the task is.
- **Safe grading.** Solutions are graded in a fresh container with no internet. Only the solver's `src` folder is
  carried over, so editing the tests does not help.

## Watch it

```bash
python scripts/live.py              # then open http://127.0.0.1:8766
```

Three parts: the tasks of a run and every finished task with its proof (left), what the factory is doing in plain
words (middle), and a 3D arena where cute planet toys act out the architecture as it runs (right). It replays any
recorded run, and without one it shows a guided tour that is clearly marked as an example. One page does everything:
**New run** (top right) starts a run in its own window (the money question is asked there) and the page then follows
that run live. If a browser cannot show 3D, the left and middle parts still work and the right side says why.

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

## Cost

Measured on our real runs with Claude Sonnet 5.5: about **$1.68** for a whole new click task once the project has been
read (reading click the first time cost $3.14, paid once). Checking a task with two outside AI models costs about
$0.30. Replaying a run from the saved answers costs **$0** and needs no key.

## Where things are

| Folder | Contents |
|---|---|
| `tasks/` | The 12 finished tasks |
| `evidence/` | Proof sheets, the raw files behind them, Harbor results, and the outside students' solutions |
| `evobench/` | The factory, one folder per station (`m1_` to `m6_`) |
| `config/` | AI and project settings |
| `tests/` | The factory's own unit tests |
| `media/` | The deck (PDF) and the screenshot above |

## AI models and tools used

Each proof sheet names the models behind that task.

| Used for | Models and tools |
|---|---|
| Writing answers, tests and planted mistakes | DeepSeek-V4-Pro, gpt-5, Claude Sonnet 5.5 (API), Claude Opus 5.5 (through Claude Code) |
| Repairs | gpt-5, Claude Sonnet 5.5 (API), Claude Opus 5.5 (through Claude Code) |
| Outside students | Claude Sonnet 5.5, Claude Opus 5.5 (Nemotron 3 Ultra once, on 4 Dec) |
| Searching code by meaning | text-embedding-3-large |
| Building the factory | Claude Code |
| Running and grading | Harbor 0.25, Docker, pytest, coverage.py |
| The 3D arena page | three.js 0.170 (MIT licence, copied into `scripts/static/three/`) |

## Known limits

- **Top models solve most tasks.** Claude Sonnet 5.5 and Claude Opus 5.5 each solved 11 of the 12 from the text
  alone. The tasks are sound, but they do not yet separate the strongest models.
- **One AI company per task.** The two answers of a task usually come from the same company, and so do the outside
  students, so a blind spot they share could go unnoticed.

The full list, including every manual step, is in [TECHNICAL.md](TECHNICAL.md), section 8.
