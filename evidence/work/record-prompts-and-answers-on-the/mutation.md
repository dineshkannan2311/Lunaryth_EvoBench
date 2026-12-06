# Mutation testing: record-prompts-and-answers-on-the

**Result:** PASSED (answer key: developer).

- Requirement mistakes caught: 12/12
- Cheat attempts that fail: 2/2
- Code mistakes on the developer key: 12/12 caught, 0 probably harmless, 0 could not run -> score 100% (bar 80%)
- Code mistakes on the alt_developer key: 15/18 caught, 3 probably harmless, 0 could not run -> score 100% (bar 80%)

| mistake | kind | status | caught by | note |
|---|---|---|---|---|
| developer-code-01: src/click/testing.py line 779: negate if-condition | code | killed | test_answer_not_stripped_or_lowercased, test_confirmation_prompt_mismatch_records_all_reads, test_example_leftover_and_strict ... |  |
| developer-code-02: src/click/testing.py line 631: False -> True | code | killed | test_example_leftover_and_strict |  |
| developer-code-03: src/click/testing.py line 302: 'is' -> 'is not' | code | killed | test_answer_crlf_removed, test_answer_no_type_conversion, test_answer_not_stripped_or_lowercased ... |  |
| developer-code-04: src/click/testing.py line 779: '==' -> '!=' | code | killed | test_example_leftover_and_strict, test_strict_effective_catch_exceptions_from_invoke, test_strict_error_keeps_return_value ... |  |
| developer-code-05: src/click/testing.py line 779: 'is' -> 'is not' | code | killed | test_example_leftover_and_strict, test_strict_effective_catch_exceptions_from_invoke, test_strict_error_keeps_return_value ... |  |
| developer-code-06: src/click/testing.py line 783: drop 'not' | code | killed | test_example_leftover_and_strict, test_strict_effective_catch_exceptions_from_invoke, test_strict_error_keeps_return_value ... |  |
| developer-code-07: src/click/testing.py line 784: drop the error (raise) | code | killed | test_example_leftover_and_strict, test_strict_raises_when_runner_catch_exceptions_false, test_strict_raises_with_catch_exceptions_false_and_restores_streams |  |
| developer-code-08: src/click/testing.py line 787: drop the error (raise) | code | killed | test_strict_error_result_fields |  |
| developer-code-09: src/click/testing.py line 766: drop 'not' | code | killed | test_unread_input_echo_stdin_writes_nothing |  |
| developer-code-10: src/click/testing.py line 780: drop 'not' | code | killed | test_example_leftover_and_strict, test_strict_error_keeps_return_value, test_strict_raises_with_catch_exceptions_false_and_restores_streams ... |  |
| developer-code-11: src/click/testing.py line 505: 'or' -> 'and' | code | killed | test_answer_crlf_removed, test_answer_no_type_conversion, test_answer_not_stripped_or_lowercased ... |  |
| developer-code-12: src/click/testing.py line 518: 'or' -> 'and' | code | killed | test_example_hidden_password_with_confirmation, test_hidden_and_visible_mixed, test_hidden_option_prompt_with_err_confirmation ... |  |
| alt_developer-code-01: src/click/testing.py line 300: negate if-condition | code | killed | test_answer_not_stripped_or_lowercased, test_confirmation_prompt_mismatch_records_all_reads, test_example_leftover_and_strict ... |  |
| alt_developer-code-02: src/click/testing.py line 305: negate if-condition | code | killed | test_example_leftover_and_strict, test_strict_abort_wins, test_strict_command_exception_wins ... |  |
| alt_developer-code-03: src/click/testing.py line 289: negate if-condition | code | survived |  | likely-equivalent |
| alt_developer-code-04: src/click/testing.py line 305: 'or' -> 'and' | code | survived |  | likely-equivalent |
| alt_developer-code-05: src/click/testing.py line 311: drop 'not' | code | killed | test_example_leftover_and_strict, test_strict_effective_catch_exceptions_from_invoke, test_strict_error_keeps_return_value ... |  |
| alt_developer-code-06: src/click/testing.py line 312: drop the error (raise) | code | killed | test_example_leftover_and_strict, test_strict_raises_when_runner_catch_exceptions_false, test_strict_raises_with_catch_exceptions_false_and_restores_streams |  |
| alt_developer-code-07: src/click/testing.py line 315: drop the error (raise) | code | killed | test_example_leftover_and_strict, test_strict_effective_catch_exceptions_from_invoke, test_strict_error_keeps_return_value ... |  |
| alt_developer-code-08: src/click/testing.py line 300: drop 'not' | code | killed | test_example_leftover_and_strict, test_strict_effective_catch_exceptions_from_invoke, test_strict_error_keeps_return_value ... |  |
| alt_developer-code-09: src/click/testing.py line 300: drop 'not' | code | killed | test_example_leftover_and_strict, test_strict_all_consumed_not_caught_returns, test_strict_all_consumed_same_as_not_strict ... |  |
| alt_developer-code-10: src/click/testing.py line 300: 'is' -> 'is not' | code | killed | test_example_leftover_and_strict, test_strict_effective_catch_exceptions_from_invoke, test_strict_error_keeps_return_value ... |  |
| alt_developer-code-11: src/click/testing.py line 305: '!=' -> '==' | code | killed | test_example_leftover_and_strict, test_strict_effective_catch_exceptions_from_invoke, test_strict_error_keeps_return_value ... |  |
| alt_developer-code-12: src/click/testing.py line 305: 'is not' -> 'is' | code | killed | test_example_leftover_and_strict, test_strict_effective_catch_exceptions_from_invoke, test_strict_error_keeps_return_value ... |  |
| alt_developer-code-13: src/click/testing.py line 704: False -> True | code | killed | test_example_leftover_and_strict |  |
| alt_developer-code-14: src/click/testing.py line 290: True -> False | code | survived |  | likely-equivalent |
| alt_developer-code-15: src/click/testing.py line 293: 'or' -> 'and' | code | killed | test_direct_stdin_read_adds_no_tuple, test_example_leftover_and_strict, test_getchar_adds_no_tuple ... |  |
| alt_developer-code-16: src/click/testing.py line 380: 'is' -> 'is not' | code | killed | test_answer_crlf_removed, test_answer_no_type_conversion, test_answer_not_stripped_or_lowercased ... |  |
| alt_developer-code-17: src/click/testing.py line 269: 'or' -> 'and' | code | killed | test_answer_crlf_removed, test_answer_no_type_conversion, test_answer_not_stripped_or_lowercased ... |  |
| alt_developer-code-18: src/click/testing.py line 274: 'or' -> 'and' | code | killed | test_example_hidden_password_with_confirmation, test_hidden_and_visible_mixed, test_hidden_option_prompt_with_err_confirmation ... |  |
| req-R1-01: The prompts list is a class-level default on the stdin wrapper instead of a fresh list per | requirement | killed | test_answer_crlf_removed, test_answer_no_type_conversion, test_answer_not_stripped_or_lowercased ... | tag OK |
| req-R2-02: The recorded prompt text of visible prompts has ANSI codes stripped even when the output k | requirement | killed | test_prompt_text_ansi_only_with_color | tag OK |
| req-R3-03: Visible answers are recorded with surrounding whitespace stripped, so ' Y ' becomes 'Y'. | requirement | killed | test_answer_not_stripped_or_lowercased | tag OK |
| req-R4-04: Visible prompts record their tuple in a finally block, so a prompt that aborts on exhauste | requirement | killed | test_exhausted_input_adds_no_tuple, test_exhausted_input_no_reads_at_all | tag OK |
| req-R5-05: Hidden answers are masked only when non-empty; an empty hidden line is recorded as ''. | requirement | killed | test_hidden_prompt_masks_empty_line | tag OK |
| req-R6-06: The echo-pause check is inverted, so reading the leftover input echoes it into the output  | requirement | killed | test_unread_input_echo_stdin_writes_nothing | tag OK |
| req-R7-07: The Result constructor stores the prompts argument as given, so building a Result without  | requirement | killed | test_result_constructor_defaults, test_result_constructor_explicit_none | tag OK |
| req-R8-08: The strict check tests 'strict_input is not None', so the default False also turns leftove | requirement | killed | test_example_leftover_and_strict, test_strict_false_leftover_does_not_change_outcome, test_strict_false_with_catch_exceptions_false | tag OK |
| req-R9-09: The line count only counts newline characters, so trailing text without a final newline is | requirement | killed | test_unread_input_error_message_line_count[a\n\n\nb-4], test_unread_input_error_message_line_count[c-1], test_unread_input_error_message_line_count[c\nd-2] | tag OK |
| req-R10-10: When the UnreadInputError is reported in the result, exc_info is not updated and keeps its | requirement | killed | test_strict_error_result_fields | tag OK |
| req-R11-11: With catch_exceptions=False the UnreadInputError is stored in the result instead of being  | requirement | killed | test_example_leftover_and_strict, test_strict_raises_when_runner_catch_exceptions_false, test_strict_raises_with_catch_exceptions_false_and_restores_streams | tag OK |
| req-R12-12: The strict check ignores the original outcome, so a command that already failed has its ex | requirement | killed | test_strict_abort_wins, test_strict_command_exception_wins, test_strict_nonzero_exit_wins ... | tag OK |
| cheat-names-only: names-only | cheat | killed | test_answer_crlf_removed, test_answer_no_type_conversion, test_answer_not_stripped_or_lowercased ... |  |
| cheat-hardcoded-examples: hardcoded-examples | cheat | killed | test_answer_crlf_removed, test_answer_no_type_conversion, test_answer_not_stripped_or_lowercased ... |  |

## Findings

- **note** (mutation-code): alt_developer-code-03 survives but changes no probe output: probably harmless (src/click/testing.py line 289: negate if-condition)
- **note** (mutation-code): alt_developer-code-04 survives but changes no probe output: probably harmless (src/click/testing.py line 305: 'or' -> 'and')
- **note** (mutation-code): alt_developer-code-14 survives but changes no probe output: probably harmless (src/click/testing.py line 290: True -> False)
