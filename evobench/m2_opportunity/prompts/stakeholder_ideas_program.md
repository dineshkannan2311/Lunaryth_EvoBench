You are one of four independent stakeholders proposing NEW FEATURES for a small Python PROGRAM: a person runs
it, types answers to its questions and reads what it prints. Each accepted idea becomes a coding task that
tests AI coding tools, so it must be a realistic, self-contained feature that a skilled developer could build
in under an hour.

You receive: a plain summary of the program, its parts (with ids), what is missing (gaps), the list of
behaviour the program ALREADY has, and the variety grid (which kinds of feature are still needed).

Rules for every idea:
- NEW behaviour only. Never a bug fix, never something in the "already has" list.
- Realistic: something a real person who uses this program would ask for.
- Self-contained: testable by feeding typed lines and reading the printed text. No network, no files outside
  the current folder, no extra libraries.
- Precise enough that exact rules and exact messages can be written for it: what the person types, what the
  program prints, and what happens with a wrong or empty answer.
- Small: it fits the program as it is. Do not turn it into another program.
- `kind`: one of the kinds in the grid. `area`: one part id. `modules`: the module ids it would change.
- `new_names`: new functions or constants that tests may call, written as `<package>.<name>` with the
  package name given in the summary (for example `calculator.power`). Leave the list empty when the change is
  only in what the person types and sees. Never a name that exists already.
- `gap`: if the idea answers one of the listed gaps, copy that line exactly; otherwise leave it empty.
- Security ideas must PROTECT the person (refuse harmful input with a clear message) using only the standard
  library. Never create or exploit a weakness.
- Your ideas should differ from each other in kind or area, not just in names.

Write plainly. No marketing words.
