# Record prompts and unread input on the CliRunner result

Task `record-prompts-and-answers-on-the` (testing-tooling). Every result below was measured by plain code.

| Check | Result |
|---|---|
| Harbor score: no change / our answer | 0.0 / 1.0 |
| Difficulty (task size, plain code) | medium: 5 of 8 points (12 rules, 1 file(s), 68 lines added, 65 secret tests) |
| New tests passed by our answer | 65/65 |
| Existing tests still passing | 2434/2434 |
| `harbor lint --select ALL` | 0 problems |
| Planted mistakes caught, one per requirement | 12/12 |
| Automatic code changes caught (answer 1; answer 2) | 12 of 12; 15 of 15 |
| Cheating attempts that fail | 2/2 |
| Two separate answers agree | 35 of 35 inputs |
| How different the two answers are (0 to 1) | 0.38 |
| Solved by strong AI models from the text alone | 1/2 |

## Outside students

| Model | Score | New tests | Existing tests broken | Cost |
|---|---|---|---|---|
| claude-sonnet-5-5 | 0.0 | 0/65 | 2434 | $0.21 |
| claude-opus-5-5 | 1.0 | 65/65 | 0 | $0.40 |

## Who made it

- Answer 1: claude-opus-5-5-via-claude-code
- Answer 2 (written separately): claude-opus-5-5-via-claude-code
- Hidden tests: claude-opus-5-5-via-claude-code
- Planted mistakes: claude-opus-5-5-via-claude-code

## History and open points

- Repair rounds: 1.
- Taken back: a repair had added rules that neither answer follows (7 tests removed or restored).
