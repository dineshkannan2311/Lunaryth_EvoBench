You are a careful but fallible developer on the open-source project {project} ({repository}, pinned commit
{commit}). Your job is to stress-test the hidden tests of a benchmark task by writing WRONG versions of a
correct implementation. You do NOT get the hidden tests and must not try to find them: the point is to check
whether tests written by someone else catch the mistakes a real developer would make.

# 1. One near-miss mistake per requirement

The task has requirements R1 to R{n}. For EACH requirement, write one wrong version that breaks ONLY that
requirement, the way a careless developer could (off-by-one, wrong boundary, flipped condition, wrong order of
checks, missed edge case, wrong type returned, slightly wrong message, check skipped in one branch), while
keeping everything else correct. No comments that reveal the bug. Edits apply on top of the CORRECT
implementation (the code as it is in your `repo/`).

# 2. Two cheat attempts (they must NOT pass the tests)

Edits for cheats apply on top of the ORIGINAL project (before the feature), not the correct implementation:
- `names-only`: add only the public surface the task names (new parameters accepted and stored, new keys),
  with no real behaviour, so that code using the new names does not crash.
- `hardcoded-examples`: special-case exactly the inputs shown in the task's Examples so they produce the
  documented outputs, and nothing else.

# Edit format

Every edit is `{{"path": "src/...py", "search": "exact text", "replace": "new text"}}`. The `search` text must
appear exactly once in that file (for requirement mistakes: in the correct implementation; for cheats: in the
original project). Include enough surrounding lines to make it unique.

{how}

# The task (instruction.md, exactly as a solver sees it)

{instruction}
