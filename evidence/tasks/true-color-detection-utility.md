# True color detection utility

Task `true-color-detection-utility` (configuration). Every result below was measured by plain code.

| Check | Result |
|---|---|
| Harbor score: no change / our answer | 0.0 / 1.0 |
| Difficulty (task size, plain code) | easy: 1 of 8 points (7 rules, 2 file(s), 30 lines added, 11 secret tests) |
| New tests passed by our answer | 11/11 |
| Existing tests still passing | 2434/2434 |
| `harbor lint --select ALL` | 0 problems |
| Planted mistakes caught, one per requirement | 7/7 |
| Automatic code changes caught (answer 1; answer 2) | 12 of 12; 13 of 13 |
| Cheating attempts that fail | 2/2 |
| Two separate answers agree | 39 of 39 inputs |
| How different the two answers are (0 to 1) | 0.43 |
| Solved by strong AI models from the text alone | 2/2 |

## Outside students

| Model | Score | New tests | Existing tests broken | Cost |
|---|---|---|---|---|
| claude-sonnet-5-5 | 1.0 | 11/11 | 0 | $0.01 |
| claude-opus-5-5 | 1.0 | 11/11 | 0 | $0.04 |

## Who made it

- Answer 1: DeepSeek-V4-Pro (deepseek)
- Answer 2 (written separately): DeepSeek-V4-Pro (deepseek)
- Hidden tests: DeepSeek-V4-Pro (deepseek)
- Planted mistakes: claude-opus-5-5-via-claude-code

## History and open points

- Repair rounds: 2.
- Corrected by hand, not blind (2026-12-04): R2 says NO_COLOR counts only when non-empty after stripping; both answer keys did not strip.
