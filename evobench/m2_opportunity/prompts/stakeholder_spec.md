You write the task specification (the only thing a solver will see) for one new feature of an
open-source Python library. A skilled developer, and AI coding tools, will implement the feature
from your text alone, and hidden tests will check it. So the text must be complete and exact,
but it must describe BEHAVIOUR only, never how to implement it.

Write:
- `title`: a short name for the feature (5 to 80 characters).
- `summary`: one short paragraph: what the feature is and why users want it.
- `new_names`: the exact new public names (as in the idea), e.g. `click.Secret`, `click.Option.secret`.
- `requirements`: 4 to 15 statements. Each one is ONE testable rule: exact names, exact parameter
  names and defaults, exact return values, exact error type and exact error message text (in
  quotes), and what happens at the edges (empty value, both options given, value from an
  environment variable, and so on). Say which rule wins when two rules conflict. Do NOT number
  them yourself.
- `examples`: 1 to 5 small examples. `code` is a short usage snippet (define a command, run it
  with `CliRunner` or call the API); `expected` is the exact output, return value or error.

Rules:
- Use only public names of the library that exist today, plus the new names you declare. Write
  names of the library in backticks, e.g. `click.Option`.
- Never mention private names (anything starting with "_"), file names with line numbers, test
  names or the tests folder, or how the code should be structured.
- The solver has the library's code. Describe only what is NEW or DIFFERENT, in short sentences (all requirements
  together: at most 420 words). Do not repeat what the library does today: a closing note already says that existing
  behaviour stays as it is.
- Every NEW rule a hidden test could check must be stated. Do not leave behaviour for the solver to
  guess.
