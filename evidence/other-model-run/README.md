# The same factory, another AI company

On 6 Dec 2026 a teammate ran EvoBench on click 8.5.1 with **OpenAI's gpt-6.2-sol** for every role instead of Claude.
Nothing in the factory's code was changed; only the AI settings file was different. His laptop had no Docker, so the
project's tests ran locally (2,356 tests there; the Linux list in Docker has 2,434). The tasks were not packed and
Harbor was not run on them.

| Task (made with gpt-6.2-sol) | Both blind answers vs secret tests | Existing tests broken | Same answer on test inputs | Planted mistakes caught | Cheats that fail | Verdict |
|---|---|---|---|---|---|---|
| [Manual spinner for work with no known total](manual-spinner-for-work-with-no/instruction.md) | 34/34 each | 0 | 9 of 9 | 13/13 | 2/2 | strong |
| [Redact conversion errors for sensitive options](redact-conversion-errors-for-sensitive-options/instruction.md) | 31/31 each | 0 | 10 of 10 | 8/8 | 2/2 | strong |

Each folder holds the task text and the factory's own check reports (`evaluation.md`, `mutation.md`).

**Why they are not among the submitted tasks:** our variety check compared them with the submitted tasks (see
[the variety check example](../variety-check-example.md)). The spinner is a copy of our spinner task (both add
`click.spinner`); the redaction task is near our secret-options task. Two AI companies, working apart, invented the same features,
which suggests they are things users really want. The factory now knows both ideas and will not make them again
(they are kept as "evidence only": compared with, never built or packed).
