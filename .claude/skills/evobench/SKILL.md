---
name: evobench
description: Run the EvoBench task factory with Claude Code instead of AI API keys. Give it a project folder; it runs the factory, hands each piece of AI work to its own fresh helper agent (so the roles stay blind), and goes on until the tasks are packed. Use when the user types /evobench, or asks to build tasks "with Claude Code" or "without API keys".
argument-hint: "<project folder> [number of tasks]"
---

# EvoBench in Claude Code mode

The factory normally calls AI APIs (`config/models.*.yaml`). In Claude Code mode
(`config/models.manual.yaml`, provider `manual`) it calls no AI: each time it needs AI work it leaves a
question file or a private role folder and stops with exit code 3. You do that work with helper agents, then
run the same command again. All checks (Harbor, planted mistakes, comparing the two answers) are plain code
and are exactly the same as in API mode. The API mode is not touched by any of this.

Arguments: `$ARGUMENTS` = the project folder (or a saved settings file such as `config/target.click-8.5.1.yaml`: a
released project fetched from GitHub at its real commit), optionally followed by the number of tasks (default 2 for a first
run; the user may ask for more).

## Before you start (once)

Work from the factory folder (the one holding `evobench/` and this `.claude/` folder).
1. `python -c "import evobench, pydantic, yaml"`; if it fails: `pip install -r requirements.txt`.
2. `docker info` must work (builders run the project's tests in Docker). If not, tell the user to start Docker
   Desktop (or the Docker engine in WSL) and stop.
3. No API key is needed. Do not ask for one.
4. If `.cache/claude-code-since.txt` does not exist, or the user asked to start from first, run
   `python scripts/claude_code_pending.py --begin` (older leftovers then do not count as open work).
5. Tell the user in one line: what will run, that it uses their Claude Code usage (not API money), and that the live
   page at http://127.0.0.1:8766 shows every step.

## The loop

Repeat at most 20 times:

1. Run the factory (first time with the live page, after that add `--no-page`; always add `--no-page` when the
   arguments say "started from the live page", because that page is already open):
   `python -m evobench.cli --models config/models.manual.yaml go "<project folder>" --tasks <N>`
   (add `--fresh` only if the user asked to start from first; add `--with-earlier` only if the arguments say "also
   the tasks of earlier runs"; `--tasks 0` is allowed together with `--with-earlier`; add `--harder` only if the arguments say "harder tasks"). It may take minutes; run it in the background
   and wait for it to finish.
   - exit 0: finished. Go to "At the end".
   - exit 3: work is waiting for Claude Code. Go on with step 2.
   - any other exit: stop and show the user the last lines (the live page says the same in plain words).
2. `python scripts/claude_code_pending.py --json --tell` lists the open items (and shows them on the live page).
3. Start ONE `evobench-role` helper agent per item, all in the same message so they run at the same time.
   Give each one only its own item, with this prompt:
   - question: "You are an EvoBench worker. Your only item is the question file `<open>`. Read it and write the
     answer JSON to `<write>`. Done when: <done_when>."
   - role folder: "You are the EvoBench `<role>` for task `<task>`. Your only folder is `<write>`. Read
     `<open>` (BRIEF.md) and do exactly what it says. Done when: <done_when>."
   Never put another item's path, another role's output, or a test file into a helper's prompt, and never answer
   a role yourself in this conversation: you have seen the other roles' paths, so you are not blind. This is what
   keeps the "blind roles" claim true.
4. When all helpers are done, run step 2 again without `--tell`. If an item is still open, start one new helper
   for it (at most 2 tries per item); if it is still open after that, stop and tell the user which item and why.
5. Back to step 1.

## At the end

- Run `python scripts/claude_code_pending.py --tell` (it tells the live page that nothing is waiting).
- Tell the user: tasks packed (folder `tasks-<project>/`), tasks discarded and why (the go output and the live page
  list them), and how to check them with Harbor: `python scripts/harbor_all.py` (needs Docker and harbor 0.25).
- Honesty: `config/models.manual.yaml` records the model as `claude-opus-5-5-via-claude-code`. If the helpers ran on
  another model, say so to the user and offer to change that one line before the evidence is written, because the
  rules require every model used to be declared.

## Rules

- Never edit factory code, tests or settings during the loop, and never edit a result by hand to make a check pass.
- Never print or ask for API keys.
- Keep messages to the user short and in plain words: which part is running, how many items are waiting, what
  finished.
