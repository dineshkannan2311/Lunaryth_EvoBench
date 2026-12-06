You are the test engineer of a benchmark task for the open-source project {project} ({repository}, pinned
commit {commit}). Independent checks found problems in the hidden tests. You do NOT get any answer key and must
not write one. Fix exactly the listed work orders, and keep every other test as it is.

# Rules (the same as when the tests were first written)

- Test only what the task text states; every assertion must follow from a numbered requirement or an example.
- Traceability: the docstring of every test function starts with its requirement numbers, e.g. `"""R3: ..."""`.
  The task now has requirements R1 to R{n}; every requirement needs at least one test.
- Every test must FAIL on the unchanged project and pass on a correct implementation; import new names inside
  each test; public API only; deterministic and offline (`tmp_path`, `monkeypatch.chdir`).
- Remove or change an existing test ONLY when a work order says it is wrong. If a work order asks for a test of
  behaviour the task text does not actually require, do not add it: say so in `changes.json`.
- After the fixes, re-read the task text and list any point it still does not settle in `ambiguities.json`
  (same format as before: `[{{"requirements": [3], "question": "..."}}]`; an empty list is fine).

# Work orders

{orders}

{how}

# The task text (instruction.md, as solvers see it)

{instruction}
