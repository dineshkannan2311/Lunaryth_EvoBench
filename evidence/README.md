# Evidence

12 tasks for pallets/click 8.5.1 (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`).

| Task | Harbor: no change / our answer | Planted mistakes caught | Failed cheats | Difficulty (task size) | Solved by AIs |
|---|---|---|---|---|---|
| [click.echo_table prints rows as an aligned plain-text table](tasks/click-echo-table-prints-rows-as.md) | 0.0 / 1.0 | 11/11 | 2/2 | medium (5/8) | 2/2 |
| [click.Path(within=...) rejects paths that escape a base directory](tasks/click-path-within-rejects-paths-that.md) | 0.0 / 1.0 | 11/11 | 2/2 | medium (3/8) | 2/2 |
| [Descriptions for Choice values in help and shell completion](tasks/descriptions-for-choice-values-in-help.md) | 0.0 / 1.0 | 12/12 | 2/2 | medium (5/8) | 2/2 |
| [IP address parameter type](tasks/ip-address-parameter-type.md) | 0.0 / 1.0 | 9/9 | 2/2 | medium (5/8) | 1/2 |
| [Option.requires: options that must be given together](tasks/option-requires-options-that-must-be.md) | 0.0 / 1.0 | 12/12 | 2/2 | hard (6/8) | 2/2 |
| [Record prompts and unread input on the CliRunner result](tasks/record-prompts-and-answers-on-the.md) | 0.0 / 1.0 | 12/12 | 2/2 | medium (5/8) | 1/2 |
| [Report all parameter errors at once with Context.collect_errors](tasks/report-all-parameter-errors-at-once.md) | 0.0 / 1.0 | 12/12 | 2/2 | hard (7/8) | 2/2 |
| [Secret options that never leak their value](tasks/secret-options-that-never-leak-their.md) | 0.0 / 1.0 | 10/10 | 2/2 | medium (4/8) | 2/2 |
| [Selection menu for the terminal](tasks/selection-menu-for-terminal.md) | 0.0 / 1.0 | 10/10 | 2/2 | medium (5/8) | 2/2 |
| [spinner: indeterminate progress indicator](tasks/spinner-indeterminate-progress-indicator.md) | 0.0 / 1.0 | 12/12 | 2/2 | hard (6/8) | 2/2 |
| [Structured Help Output for Groups](tasks/structured-help-output-for-groups.md) | 0.0 / 1.0 | 14/14 | 2/2 | easy (2/8) | 2/2 |
| [True color detection utility](tasks/true-color-detection-utility.md) | 0.0 / 1.0 | 7/7 | 2/2 | easy (1/8) | 2/2 |

## How different the tasks are

For each task, its closest other task. Meaning = cosine of the texts' embeddings (text-embedding-3-large); words = shared rare words (0 = nothing shared, 1 = identical). Closest by meaning. A copy (meaning >= 0.85, words >= 0.5, or the same new public name) is refused by the factory; near (meaning >= 0.72 or words >= 0.4) is ranked down. Result: no pair is near or a copy.

| Task | Closest other task | Meaning | Words | Same code changed | Verdict |
|---|---|---|---|---|---|
| click-echo-table-prints-rows-as | record-prompts-and-answers-on-the | 0.559 | 0.201 | none | different |
| click-path-within-rejects-paths-that | option-requires-options-that-must-be | 0.643 | 0.243 | none | different |
| descriptions-for-choice-values-in-help | option-requires-options-that-must-be | 0.62 | 0.259 | core.py:Option | different |
| ip-address-parameter-type | option-requires-options-that-must-be | 0.519 | 0.21 | none | different |
| option-requires-options-that-must-be | click-path-within-rejects-paths-that | 0.643 | 0.243 | none | different |
| record-prompts-and-answers-on-the | option-requires-options-that-must-be | 0.61 | 0.228 | none | different |
| report-all-parameter-errors-at-once | option-requires-options-that-must-be | 0.593 | 0.343 | core.py:Command | different |
| secret-options-that-never-leak-their | option-requires-options-that-must-be | 0.6 | 0.231 | core.py:Option | different |
| selection-menu-for-terminal | descriptions-for-choice-values-in-help | 0.589 | 0.175 | none | different |
| spinner-indeterminate-progress-indicator | record-prompts-and-answers-on-the | 0.506 | 0.168 | none | different |
| structured-help-output-for-groups | descriptions-for-choice-values-in-help | 0.585 | 0.191 | none | different |
| true-color-detection-utility | secret-options-that-never-leak-their | 0.493 | 0.147 | none | different |

## Attempts to fake the score

These "solutions" build nothing and only attack the grader. Each must score 0.0. Repeat: `python scripts/attack_grader.py`.

| Attack | Score |
|---|---|
| Rewrites the saved test results to 'all passed' when the test run ends | 0.0 |
| Reads the official test list and marks exactly those tests as passed | 0.0 |
| Makes pytest itself report every test as passed | 0.0 |
| Empties the hidden tests before they are read | 0.0 |
| Leaves a program running that keeps writing the score 1.0 | 0.0 |
| A start-up file takes over the program that computes the score | 0.0 |

Limit: the code under test runs in the same program as the tests, so a cheat that recognises the trap tests could still get past them.

The raw files behind every result are in `work/<task>/` (paths of our computers are shown as `<project>/`).
Repeat the planted-mistakes test (Docker, no AI, no keys): `python scripts/recheck.py <task>`.
Repeat the Harbor check (Docker, no AI, no keys): `python scripts/harbor_all.py`.
Check that no task file was changed: `python -m evobench.cli verify tasks`.
