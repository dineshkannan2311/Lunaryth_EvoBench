# The variety check on real data

The judges score how much the tasks differ. EvoBench checks variety with plain code (`evobench/shared/variety.py`),
using three signals: **meaning** (cosine of text-embedding-3-large vectors of the two task texts), **shared rare
words**, and **the same new public name**. A copy (meaning >= 0.85, words >= 0.50, or the same new name) is refused; a
near one (meaning >= 0.72 or words >= 0.40) is ranked down. The checks run while ideas are chosen, when a task text
is written, and in `evidence/README.md` ("How different the tasks are").

## A real case

On 6 Dec 2026 a teammate's laptop, using a different AI company (gpt-6.2-sol) and an older copy of our task list,
made two tasks (see [other-model-run](other-model-run/README.md)). Compared with our submitted tasks:

| New task (gpt-6.2-sol) | Closest submitted task | Meaning | Shared words | Same new public name | Verdict |
|---|---|---|---|---|---|
| Manual spinner for work with no known total | `spinner-indeterminate-progress-indicator` | 0.842 | 0.267 | yes: `click.spinner` | **copy** (refused) |
| Redact conversion errors for sensitive options | `secret-options-that-never-leak-their` | 0.761 | 0.254 | no (`click.Option.sensitive` vs `click.Option.secret`) | **near** (ranked down) |

Both were caught, so neither joined the submitted tasks. Among the 12 submitted tasks the closest pair is at meaning
0.64 and every pair is "different".

Repeat (free with the saved vectors): `python -m evobench.cli --models config/models.claude.yaml evidence tasks`
rebuilds the table in `evidence/README.md`.
