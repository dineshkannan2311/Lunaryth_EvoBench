# Evaluation: redact-conversion-errors-for-sensitive-options

**Verdict:** strong. **Answer key:** alt_developer.

- both independent keys pass every hidden test and keep all existing tests; the simpler one (alt_developer, 65 vs 74 changed lines) becomes the answer key

| | developer | alternative |
|---|---|---|
| model | deepseek/gpt-6.2-sol | deepseek/gpt-6.2-sol |
| hidden tests passed | 31/31 | 31/31 |
| existing tests kept | 2356 (broken 0) | 2356 (broken 0) |
| lines added / removed | 48 / 26 | 45 / 20 |
| branch points added | 22 | 17 |
| files | src/click/core.py, src/click/exceptions.py, src/click/termui.py | src/click/core.py, src/click/termui.py |

**Diversity score:** 0.46 (files overlap 0.67, functions overlap 0.4, text similarity 0.55; cross-vendor: no).
**Probes:** 10 of 10 agree; 0 unstable.
**Hidden tests:** 31; passing without the feature: 0.
**Mutation testing:** not run yet (Judge stage).

## Findings

- none

## Approaches

**developer:** Store sensitivity as a keyword-only option attribute; the existing decorator already forwards it.
Skip help-only default lookup and suppress default previews without changing the defaults used for prompting.
Treat the boolean confirmation bracket as a default preview, leaving yes/no parsing and Enter behavior intact.
Redact at the option processing boundary shared by parsing and prompt retries, preserving MissingParameter.
Mark only replacement errors so prompt retries bypass hidden-input masking without changing other errors.

**alternative:** Route both normal parsing and prompt validation through one private processing wrapper, preserving their existing order and source handling.
Replace eligible BadParameter errors with a fresh error whose hint uses only the declared spellings; leave MissingParameter and other exceptions unchanged.
Mark replaced errors so prompt retries skip hidden-input masking only for those errors.
Suppress default previews without changing the underlying defaults, and skip the help-only default lookup for sensitive options.
