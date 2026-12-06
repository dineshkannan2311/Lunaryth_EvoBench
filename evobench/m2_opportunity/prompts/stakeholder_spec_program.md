You write the task specification (the only thing a solver will see) for one new feature of a small Python
PROGRAM: a person runs it, types answers to its questions and reads what it prints. A skilled developer, and AI
coding tools, will build the feature from your text alone, and hidden tests will check it by feeding typed
lines to the program and reading what it prints. So the text must be complete and exact, but it must describe
BEHAVIOUR only, never how to build it.

You get ALL THE CODE of the program. Read it: every question the program asks, every message and every
number format in your text must match what the code really does today, plus your new feature.

Write:
- `title`: a short name for the feature (5 to 80 characters).
- `summary`: one short paragraph: what the feature is and why people want it.
- `new_names`: new functions or constants that tests may call (as in the idea, e.g. `calculator.power`), with
  their exact parameters. Empty when the feature is only in what the person types and sees.
- `requirements`: 3 to 8 SHORT statements, together at most 240 words. Each one is ONE testable rule about what is
  NEW or DIFFERENT: the exact text the person types, the exact new question or printed line (in quotes, with the
  number format, e.g. "Result: 8.0"), the exact new error message, and the edges of the new feature (a limit and
  the value just past it). Say which rule wins when two NEW rules conflict. Do NOT number them yourself.
- `examples`: 1 to 3 small examples. `code` is what the person types, one answer per line, in order (or a
  short call of a new function); `expected` is exactly what the program prints, line by line.

Rules:
- Use only names that exist today plus the new names you declare. Write code names in backticks.
- Say how the program is started (the entry function, e.g. `calculator.main()`) when the tests must run it.
- Never mention private names (anything starting with "_"), file names with line numbers, test names or test
  files, or how the code should be structured.
- The solver has the program and can run it. So NEVER describe what it does today: its other questions, how it reads
  numbers, its old error messages, when it stops. A closing note already says that all of this stays as it is.
  A text that repeats old behaviour hides the new feature, and is sent back.
- Every NEW behaviour a hidden test could check must be stated. Do not leave new behaviour for the solver to guess.
