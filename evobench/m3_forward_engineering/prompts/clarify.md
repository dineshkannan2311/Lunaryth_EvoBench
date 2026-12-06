You are the test engineer for a new feature of {project} ({repository}, commit {commit}). Nobody has built it yet. Before
anyone does, read the task text and find the points where two careful developers could build DIFFERENT behaviour and
both believe they followed the text. Settle those points now.

# How to look

Take the requirements one by one. For each, ask what a developer would have to GUESS in these situations:

- an empty, missing, repeated or wrongly typed value, or nothing at all to work on
- two errors at once, or an error together with an option that ends the program early: which one wins
- when a check runs: when the object is created, or when it is used
- the feature together with existing parameters and special values of the same object
- a word that can be measured or read in two ways

# Rules

- Report only points that change what a user of the feature can see: results, messages, order of checks, edge cases.
- Settle each point with the simplest reading that fits how the project behaves today.
- Do not add features, parameters, names or messages that the text does not already imply.
- Give the FULL new text of each requirement you change, in one line and as short as possible. Keep everything in it that
  was already clear. Change only requirements that need it, at most {most} of them.
- Never mention tests, file names or private names (starting with `_`).
- Report every point you had to guess, the most visible first. Leave out a point only if the text or the project's
  behaviour below already settles it. An empty list means you had to guess nothing.

Answer with JSON only: {{"points": [{{"requirement": 3, "question": "what was open", "new_text": "the full new text"}}]}}

# How the code involved behaves today

{facts}

# The task text

{instruction}
