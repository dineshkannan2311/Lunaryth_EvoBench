# Secret options that never leak their value

Task `secret-options-that-never-leak-their` (security). Every result below was measured by plain code.

| Check | Result |
|---|---|
| Harbor score: no change / our answer | 0.0 / 1.0 |
| Difficulty (task size, plain code) | medium: 4 of 8 points (10 rules, 1 file(s), 71 lines added, 38 secret tests) |
| New tests passed by our answer | 38/38 |
| Existing tests still passing | 2434/2434 |
| `harbor lint --select ALL` | 0 problems |
| Planted mistakes caught, one per requirement | 10/10 |
| Automatic code changes caught (answer 1; answer 2) | 15 of 15; 18 of 18 |
| Cheating attempts that fail | 2/2 |
| Two separate answers agree | 30 of 30 inputs |
| How different the two answers are (0 to 1) | 0.4 |
| Solved by strong AI models from the text alone | 2/2 |

## Outside students

| Model | Score | New tests | Existing tests broken | Cost |
|---|---|---|---|---|
| claude-sonnet-5-5 | 1.0 | 38/38 | 0 | $0.10 |
| claude-opus-5-5 | 1.0 | 38/38 | 0 | $0.18 |

## Who made it

- Answer 1: claude-opus-5-5-via-claude-code
- Answer 2 (written separately): claude-opus-5-5-via-claude-code
- Hidden tests: claude-opus-5-5-via-claude-code
- Planted mistakes: claude-opus-5-5-via-claude-code

## History and open points

- Repair rounds: 2.
- Known limit (not tested): For an nargs>1 option fed by an environment variable with a custom type split, the items are whatever the type's split gives; not tested beyond the default whitespace split for multiple=True.
