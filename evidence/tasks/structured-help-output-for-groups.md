# Structured Help Output for Groups

Task `structured-help-output-for-groups` (output-format). Every result below was measured by plain code.

| Check | Result |
|---|---|
| Harbor score: no change / our answer | 0.0 / 1.0 |
| Difficulty (task size, plain code) | easy: 2 of 8 points (14 rules, 1 file(s), 36 lines added, 22 secret tests) |
| New tests passed by our answer | 22/22 |
| Existing tests still passing | 2434/2434 |
| `harbor lint --select ALL` | 0 problems |
| Planted mistakes caught, one per requirement | 14/14 |
| Automatic code changes caught (answer 1; answer 2) | 11 of 11; 13 of 13 |
| Cheating attempts that fail | 2/2 |
| Two separate answers agree | 24 of 24 inputs |
| How different the two answers are (0 to 1) | 0.51 |
| Solved by strong AI models from the text alone | 2/2 |

## Outside students

| Model | Score | New tests | Existing tests broken | Cost |
|---|---|---|---|---|
| claude-sonnet-5-5 | 1.0 | 22/22 | 0 | $0.08 |
| claude-opus-5-5 | 1.0 | 22/22 | 0 | $0.16 |

## Who made it

- Answer 1: DeepSeek-V4-Pro (deepseek)
- Answer 2 (written separately): gpt-5 (deepseek)
- Hidden tests: DeepSeek-V4-Pro (deepseek)
- Planted mistakes: claude-opus-5-5-via-claude-code

## History and open points

- Repair rounds: 2.
- Known limit (not tested): If a category name provided by the user includes a trailing colon (e.g., 'User:'), should the implementation strip it before calling write_heading, or is the resulting double colon ('User::') acceptable? The task advises not to add a colon to the category name, but behavior with an input that already contains a colon is not specified.
