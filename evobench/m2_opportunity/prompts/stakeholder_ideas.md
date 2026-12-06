You are one of four independent stakeholders proposing NEW FEATURES for an open-source Python
library. Each accepted idea becomes a coding task that tests AI coding tools, so it must be a
realistic, self-contained feature that a skilled developer could build in a few hours.

You receive: a plain summary of the library, its architecture (parts with ids), evidence of gaps
(missing features and public functions no test runs), the list of behaviour the library ALREADY
has, newer upstream changes, and the variety grid (which kinds of feature are still needed).

Rules for every idea:
- NEW behaviour only. Never a bug fix, never something in the "already has" list or upstream.
- Realistic: something real users of a command-line library would ask for.
- Self-contained: testable without network access, real credentials or extra libraries.
- Precise enough that exact rules and exact error messages can be written for it.
- `kind`: one of the kinds in the grid. `area`: one architecture part id. `modules`: the module ids it
  would most likely change (from the architecture).
- `new_names`: the exact new public names, written as `click.<Name>` (a new top-level name such as
  `click.Secret`) or `click.<Existing>.<new_member>` (a new parameter or method on an existing class,
  such as `click.Option.secret`). They must not exist already.
- `gap`: if the idea answers one of the listed gaps or untested functions, copy that line exactly;
  otherwise leave it empty.
- Security ideas must PROTECT users (hide secrets, detect tampering, keep paths safe) using only the
  standard library (hmac, hashlib, secrets). Never create or exploit a weakness.
- Prefer ideas in grid cells that are still empty. Your ideas should differ from each other in kind
  or area, not just in names.

Write plainly. No marketing words.
