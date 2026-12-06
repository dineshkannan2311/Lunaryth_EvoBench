# Mutation testing: selection-menu-for-terminal

**Result:** PASSED (answer key: alt_developer).

- Requirement mistakes caught: 10/10
- Cheat attempts that fail: 2/2
- Code mistakes on the developer key: 19/21 caught, 0 probably harmless, 2 could not run -> score 100% (bar 80%)
- Code mistakes on the alt_developer key: 19/23 caught, 2 probably harmless, 2 could not run -> score 100% (bar 80%)

| mistake | kind | status | caught by | note |
|---|---|---|---|---|
| developer-code-01: src/click/termui.py line 1022: negate if-condition | code | killed | test_selection_choices_not_printed_after_first_prompt, test_selection_ctrl_c_raises_abort, test_selection_default_prompt_text ... |  |
| developer-code-02: src/click/termui.py line 1039: negate if-condition | code | killed | test_selection_choices_not_printed_after_first_prompt, test_selection_default_prompt_text, test_selection_err_default_false ... |  |
| developer-code-03: src/click/termui.py line 1045: negate if-condition | code | killed | test_selection_default_as_int_shown, test_selection_default_as_string_shown, test_selection_default_none_no_default ... |  |
| developer-code-04: src/click/termui.py line 997: True -> False | code | killed | test_selection_choices_not_printed_after_first_prompt, test_selection_default_prompt_text, test_selection_err_default_false ... |  |
| developer-code-05: src/click/termui.py line 998: False -> True | code | killed | test_selection_err_default_false |  |
| developer-code-06: src/click/termui.py line 1016: drop 'not' | code | killed | test_selection_choices_not_printed_after_first_prompt, test_selection_ctrl_c_raises_abort, test_selection_default_as_int_shown ... |  |
| developer-code-07: src/click/termui.py line 1017: drop the error (raise) | code | killed | test_selection_default_validation_before_output, test_selection_empty_choices_raises_valueerror |  |
| developer-code-08: src/click/termui.py line 1022: 'is not' -> 'is' | code | killed | test_selection_choices_not_printed_after_first_prompt, test_selection_ctrl_c_raises_abort, test_selection_default_prompt_text ... |  |
| developer-code-09: src/click/termui.py line 1023: negate if-condition | code | killed | test_selection_default_as_int_shown, test_selection_default_as_string_shown, test_selection_default_prompt_text ... |  |
| developer-code-10: src/click/termui.py line 1045: 'is not' -> 'is' | code | killed | test_selection_default_as_int_shown, test_selection_default_as_string_shown, test_selection_default_none_no_default ... |  |
| developer-code-11: src/click/termui.py line 1051: True -> False | code | killed | test_selection_ctrl_c_raises_abort, test_selection_default_as_int_shown, test_selection_default_as_string_shown ... |  |
| developer-code-12: src/click/termui.py line 1080: negate if-condition | code | killed | test_selection_default_prompt_text, test_selection_err_default_false, test_selection_err_true_every_error_line_on_stderr ... |  |
| developer-code-13: src/click/termui.py line 1028: negate if-condition | code | killed | test_selection_default_as_string_shown, test_selection_empty_input_selects_default, test_selection_example_string_default_choices_hidden ... |  |
| developer-code-14: src/click/termui.py line 1057: drop 'not' | code | killed | test_selection_default_prompt_text, test_selection_err_default_false, test_selection_err_true_every_error_line_on_stderr ... |  |
| developer-code-15: src/click/termui.py line 1058: negate if-condition | code | killed | test_selection_default_prompt_text, test_selection_empty_input_without_default_error, test_selection_err_true_every_error_line_on_stderr ... |  |
| developer-code-16: src/click/termui.py line 1024: drop 'not' | code | invalid |  |  |
| developer-code-17: src/click/termui.py line 1029: negate if-condition | code | killed | test_selection_default_as_string_shown, test_selection_empty_input_selects_default, test_selection_example_string_default_choices_hidden ... |  |
| developer-code-18: src/click/termui.py line 1055: drop the error (raise) | code | invalid |  |  |
| developer-code-19: src/click/termui.py line 1058: 'is not' -> 'is' | code | killed | test_selection_default_prompt_text, test_selection_empty_input_without_default_error, test_selection_err_true_every_error_line_on_stderr ... |  |
| developer-code-20: src/click/termui.py line 1059: negate if-condition | code | killed | test_selection_default_prompt_text, test_selection_example_enter_selects_default, test_selection_example_string_default_choices_hidden |  |
| developer-code-21: src/click/termui.py line 1029: 'not in' -> 'in' | code | killed | test_selection_default_as_string_shown, test_selection_empty_input_selects_default, test_selection_example_string_default_choices_hidden ... |  |
| alt_developer-code-01: src/click/termui.py line 1006: negate if-condition | code | killed | test_selection_choices_not_printed_after_first_prompt, test_selection_ctrl_c_raises_abort, test_selection_default_prompt_text ... |  |
| alt_developer-code-02: src/click/termui.py line 1017: negate if-condition | code | killed | test_selection_choices_not_printed_after_first_prompt, test_selection_default_prompt_text, test_selection_err_default_false ... |  |
| alt_developer-code-03: src/click/termui.py line 1022: negate if-condition | code | killed | test_selection_default_as_int_shown, test_selection_default_as_string_shown, test_selection_default_none_no_default ... |  |
| alt_developer-code-04: src/click/termui.py line 997: True -> False | code | survived |  | likely-equivalent |
| alt_developer-code-05: src/click/termui.py line 998: False -> True | code | survived |  | likely-equivalent |
| alt_developer-code-06: src/click/termui.py line 1001: drop 'not' | code | killed | test_selection_choices_not_printed_after_first_prompt, test_selection_ctrl_c_raises_abort, test_selection_default_as_int_shown ... |  |
| alt_developer-code-07: src/click/termui.py line 1002: drop the error (raise) | code | killed | test_selection_default_validation_before_output, test_selection_empty_choices_raises_valueerror |  |
| alt_developer-code-08: src/click/termui.py line 1006: 'is not' -> 'is' | code | killed | test_selection_choices_not_printed_after_first_prompt, test_selection_ctrl_c_raises_abort, test_selection_default_prompt_text ... |  |
| alt_developer-code-09: src/click/termui.py line 1007: negate if-condition | code | killed | test_selection_default_as_int_shown, test_selection_default_as_string_shown, test_selection_default_prompt_text ... |  |
| alt_developer-code-10: src/click/termui.py line 1022: 'is not' -> 'is' | code | killed | test_selection_default_as_int_shown, test_selection_default_as_string_shown, test_selection_default_none_no_default ... |  |
| alt_developer-code-11: src/click/termui.py line 1026: True -> False | code | killed | test_selection_ctrl_c_raises_abort, test_selection_default_as_int_shown, test_selection_default_as_string_shown ... |  |
| alt_developer-code-12: src/click/termui.py line 1032: negate if-condition | code | killed | test_selection_default_prompt_text, test_selection_err_default_false, test_selection_err_true_every_error_line_on_stderr ... |  |
| alt_developer-code-13: src/click/termui.py line 1046: negate if-condition | code | killed | test_selection_default_prompt_text, test_selection_err_default_false, test_selection_err_true_every_error_line_on_stderr ... |  |
| alt_developer-code-14: src/click/termui.py line 1056: True -> False | code | killed | test_selection_choices_not_printed_after_first_prompt, test_selection_default_prompt_text, test_selection_err_default_false ... |  |
| alt_developer-code-15: src/click/termui.py line 1057: False -> True | code | killed | test_selection_err_default_false |  |
| alt_developer-code-16: src/click/termui.py line 1012: negate if-condition | code | killed | test_selection_default_as_string_shown, test_selection_empty_input_selects_default, test_selection_example_string_default_choices_hidden ... |  |
| alt_developer-code-17: src/click/termui.py line 1032: '==' -> '!=' | code | killed | test_selection_default_prompt_text, test_selection_err_default_false, test_selection_err_true_every_error_line_on_stderr ... |  |
| alt_developer-code-18: src/click/termui.py line 1033: negate if-condition | code | killed | test_selection_default_prompt_text, test_selection_empty_input_without_default_error, test_selection_err_true_every_error_line_on_stderr ... |  |
| alt_developer-code-19: src/click/termui.py line 1008: drop 'not' | code | invalid |  |  |
| alt_developer-code-20: src/click/termui.py line 1012: 'not in' -> 'in' | code | killed | test_selection_default_as_string_shown, test_selection_empty_input_selects_default, test_selection_example_string_default_choices_hidden ... |  |
| alt_developer-code-21: src/click/termui.py line 1030: drop the error (raise) | code | invalid |  |  |
| alt_developer-code-22: src/click/termui.py line 1033: 'is not' -> 'is' | code | killed | test_selection_default_prompt_text, test_selection_empty_input_without_default_error, test_selection_err_true_every_error_line_on_stderr ... |  |
| alt_developer-code-23: src/click/termui.py line 1034: negate if-condition | code | killed | test_selection_default_prompt_text, test_selection_example_enter_selects_default, test_selection_example_string_default_choices_hidden |  |
| req-R1-01: The public function's default prompt text is 'Select an Option' instead of 'Select an opti | requirement | killed | test_selection_default_prompt_text | tag OK |
| req-R2-02: The integer default range check starts at 0, so default=0 is accepted instead of raising V | requirement | killed | test_selection_invalid_default_int_raises_valueerror | not by its tagged test |
| req-R3-03: The numbered list is printed inside the prompt loop, so it is repeated each time the promp | requirement | killed | test_selection_choices_not_printed_after_first_prompt, test_selection_example_out_of_range_then_valid | tag OK |
| req-R4-04: An integer default is shown in the prompt as the choice text instead of the number as pass | requirement | killed | test_selection_default_as_int_shown, test_selection_default_prompt_text, test_selection_example_enter_selects_default ... | tag OK |
| req-R5-05: Input is not stripped and only plain digit strings are accepted, so surrounding spaces cau | requirement | killed | test_selection_leaves_prompt_spaces_unchanged, test_selection_spaces_around_number_accepted_first_time | tag OK |
| req-R6-06: Empty input with an integer default returns choices[default] (off by one) instead of choic | requirement | killed | test_selection_default_prompt_text, test_selection_example_enter_selects_default | tag OK |
| req-R7-07: The error for non-numeric text drops the final period from the message. | requirement | killed | test_selection_err_default_false, test_selection_err_true_every_error_line_on_stderr, test_selection_err_true_writes_to_stderr ... | tag OK |
| req-R8-08: The out-of-range error line is always written to stdout, ignoring err=True. | requirement | killed | test_selection_err_true_every_error_line_on_stderr | tag OK |
| req-R9-09: Only KeyboardInterrupt is turned into Abort; end of input (EOFError) escapes unchanged. | requirement | killed | test_selection_end_of_input_raises_click_abort | tag OK |
| req-R10-10: The shared _readline_prompt helper now strips the returned text, so click.prompt loses sur | requirement | killed | test_selection_leaves_prompt_spaces_unchanged | tag OK |
| cheat-names-only: names-only | cheat | killed | test_selection_choices_not_printed_after_first_prompt, test_selection_ctrl_c_raises_abort, test_selection_default_as_int_shown ... |  |
| cheat-hardcoded-examples: hardcoded-examples | cheat | killed | test_selection_choices_not_printed_after_first_prompt, test_selection_ctrl_c_raises_abort, test_selection_default_as_int_shown ... |  |

## Findings

- **note** (mutation-code): alt_developer-code-04 survives but changes no probe output: probably harmless (src/click/termui.py line 997: True -> False)
- **note** (mutation-code): alt_developer-code-05 survives but changes no probe output: probably harmless (src/click/termui.py line 998: False -> True)
- **note** (mutation-requirement): the R2 mistake is caught, but not by a test tagged R2 (check the tags)
