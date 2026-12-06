# Report all parameter errors at once with Context.collect_errors

Task `report-all-parameter-errors-at-once` (validation-rules). Every result below was measured by plain code.

| Check | Result |
|---|---|
| Harbor score: no change / our answer | 0.0 / 1.0 |
| Difficulty (task size, plain code) | hard: 7 of 8 points (12 rules, 3 file(s), 58 lines added, 62 secret tests) |
| New tests passed by our answer | 62/62 |
| Existing tests still passing | 2434/2434 |
| `harbor lint --select ALL` | 0 problems |
| Planted mistakes caught, one per requirement | 12/12 |
| Automatic code changes caught (answer 1; answer 2) | 13 of 13; 11 of 11 |
| Cheating attempts that fail | 2/2 |
| Two separate answers agree | 34 of 34 inputs |
| How different the two answers are (0 to 1) | 0.25 |
| Solved by strong AI models from the text alone | 2/2 |

## Outside students

| Model | Score | New tests | Existing tests broken | Cost |
|---|---|---|---|---|
| claude-sonnet-5-5 | 1.0 | 62/62 | 0 | $0.13 |
| claude-opus-5-5 | 1.0 | 62/62 | 0 | $0.24 |

## Who made it

- Answer 1: claude-opus-5-5-via-claude-code
- Answer 2 (written separately): claude-opus-5-5-via-claude-code
- Hidden tests: claude-opus-5-5-via-claude-code
- Planted mistakes: claude-opus-5-5-via-claude-code

## History and open points

- Repair rounds: 2.
- Taken back: a repair had added rules that neither answer follows (2 tests removed or restored).
- Known limit (not tested): When a parameter fails while collecting, should ctx.get_parameter_source(name) still change (today the source is recorded before conversion)? The text only settles ctx.params.
- Known limit (not tested): When two or more errors are raised, are UNSET placeholders in ctx.params already converted to None on the raised error's ctx? Not stated.
- Known limit (not tested): When a failed parameter shares its name with another parameter (feature-switch groups, flag_value options), may the other parameter still write that name into ctx.params, and does the failed one clear an existing value?
