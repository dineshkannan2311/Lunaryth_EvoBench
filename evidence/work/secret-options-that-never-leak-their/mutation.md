# Mutation testing: secret-options-that-never-leak-their

**Result:** PASSED (answer key: alt_developer).

- Requirement mistakes caught: 10/10
- Cheat attempts that fail: 2/2
- Code mistakes on the developer key: 15/19 caught, 4 probably harmless, 0 could not run -> score 100% (bar 80%)
- Code mistakes on the alt_developer key: 18/24 caught, 4 probably harmless, 2 could not run -> score 100% (bar 80%)

| mistake | kind | status | caught by | note |
|---|---|---|---|---|
| developer-code-01: src/click/core.py line 3231: negate if-condition | code | killed | test_example_info_dict, test_info_dict_flag_keeps_flag_value, test_info_dict_non_secret_unchanged ... |  |
| developer-code-02: src/click/core.py line 3010: False -> True | code | killed | test_info_dict_flag_keeps_flag_value, test_info_dict_non_secret_unchanged, test_secret_parameter_default_false |  |
| developer-code-03: src/click/core.py line 3233: True -> False | code | killed | test_example_info_dict, test_info_dict_flag_keeps_flag_value, test_info_dict_secret_same_other_keys |  |
| developer-code-04: src/click/core.py line 3479: drop 'not' | code | killed | test_example_help_hides_default, test_help_hides_context_show_default, test_help_hides_string_show_default ... |  |
| developer-code-05: src/click/core.py line 3713: negate if-condition | code | survived |  | likely-equivalent |
| developer-code-06: src/click/core.py line 3750: drop the error (raise) | code | killed | test_callable_default_non_string_return_value, test_callable_default_raw_value_is_returned_value, test_callback_error_hidden ... |  |
| developer-code-07: src/click/core.py line 3707: drop 'not' | code | killed | test_missing_required_flag, test_flag_value_prompt[--flag/--no-flag-opt_params14-args14-None-None-MissingParameter] | caught by existing tests |
| developer-code-08: src/click/core.py line 3709: 'is' -> 'is not' | code | killed | test_example_help_hides_default, test_help_hides_context_show_default, test_help_hides_string_show_default ... |  |
| developer-code-09: src/click/core.py line 3711: False -> True | code | survived |  | likely-equivalent |
| developer-code-10: src/click/core.py line 3713: 'is not' -> 'is' | code | survived |  | likely-equivalent |
| developer-code-11: src/click/core.py line 3481: 'not in' -> 'in' | code | killed | test_help_hides_context_show_default |  |
| developer-code-12: src/click/core.py line 3724: drop 'not' | code | killed | test_callable_default_non_string_return_value, test_callable_default_raw_value_is_returned_value, test_callback_error_hidden ... |  |
| developer-code-13: src/click/core.py line 3725: 'is not' -> 'is' | code | killed | test_callable_default_non_string_return_value, test_callable_default_raw_value_is_returned_value, test_callback_error_hidden ... |  |
| developer-code-14: src/click/core.py line 3726: 'is not' -> 'is' | code | killed | test_callable_default_non_string_return_value, test_callable_default_raw_value_is_returned_value, test_callback_error_hidden ... |  |
| developer-code-15: src/click/core.py line 3747: negate if-condition | code | killed | test_callable_default_non_string_return_value, test_callable_default_raw_value_is_returned_value, test_callback_error_hidden ... |  |
| developer-code-16: src/click/core.py line 3728: 'or' -> 'and' | code | killed | test_empty_item_skipped, test_envvar_multiple_items_split_before_replacement, test_multiple_conversion_error_hidden ... |  |
| developer-code-17: src/click/core.py line 3728: '!=' -> '==' | code | killed | test_nargs_conversion_error_hidden, test_nargs_substring_item_given_first_longest_first |  |
| developer-code-18: src/click/core.py line 3746: True -> False | code | killed | test_multiple_substring_item_given_first_longest_first, test_nargs_substring_item_given_first_longest_first |  |
| developer-code-19: src/click/core.py line 3737: '!=' -> '==' | code | survived |  | likely-equivalent |
| alt_developer-code-01: src/click/core.py line 2211: negate if-condition | code | killed | test_callable_default_non_string_return_value, test_callable_default_raw_value_is_returned_value, test_callback_error_hidden ... |  |
| alt_developer-code-02: src/click/core.py line 2220: negate if-condition | code | invalid |  |  |
| alt_developer-code-03: src/click/core.py line 3263: negate if-condition | code | killed | test_example_info_dict, test_info_dict_flag_keeps_flag_value, test_info_dict_non_secret_unchanged ... |  |
| alt_developer-code-04: src/click/core.py line 3510: negate if-condition | code | killed | test_example_help_hides_default, test_help_hides_context_show_default, test_help_hides_string_show_default ... |  |
| alt_developer-code-05: src/click/core.py line 2211: 'is' -> 'is not' | code | killed | test_callable_default_non_string_return_value, test_callable_default_raw_value_is_returned_value, test_callback_error_hidden ... |  |
| alt_developer-code-06: src/click/core.py line 2211: 'is' -> 'is not' | code | killed | test_callable_default_non_string_return_value, test_callable_default_raw_value_is_returned_value, test_callback_error_hidden ... |  |
| alt_developer-code-07: src/click/core.py line 2220: 'and' -> 'or' | code | invalid |  |  |
| alt_developer-code-08: src/click/core.py line 2222: negate if-condition | code | killed | test_callable_default_non_string_return_value, test_callable_default_raw_value_is_returned_value, test_callback_error_hidden ... |  |
| alt_developer-code-09: src/click/core.py line 3042: False -> True | code | killed | test_info_dict_flag_keeps_flag_value, test_info_dict_non_secret_unchanged, test_secret_parameter_default_false |  |
| alt_developer-code-10: src/click/core.py line 2222: 'and' -> 'or' | code | survived |  | likely-equivalent |
| alt_developer-code-11: src/click/core.py line 2227: True -> False | code | killed | test_multiple_substring_item_given_first_longest_first, test_nargs_substring_item_given_first_longest_first |  |
| alt_developer-code-12: src/click/core.py line 3511: False -> True | code | killed | test_example_help_hides_default, test_help_hides_context_show_default, test_help_hides_string_show_default ... |  |
| alt_developer-code-13: src/click/core.py line 3746: negate if-condition | code | survived |  | likely-equivalent |
| alt_developer-code-14: src/click/core.py line 3754: negate if-condition | code | killed | test_callable_default_non_string_return_value, test_callable_default_raw_value_is_returned_value, test_callback_error_hidden ... |  |
| alt_developer-code-15: src/click/core.py line 3757: drop the error (raise) | code | killed | test_callable_default_non_string_return_value, test_callable_default_raw_value_is_returned_value, test_callback_error_hidden ... |  |
| alt_developer-code-16: src/click/core.py line 2222: 'is not' -> 'is' | code | killed | test_callable_default_non_string_return_value, test_callable_default_raw_value_is_returned_value, test_callback_error_hidden ... |  |
| alt_developer-code-17: src/click/core.py line 2222: 'is not' -> 'is' | code | killed | test_callable_default_non_string_return_value, test_callable_default_raw_value_is_returned_value, test_callback_error_hidden ... |  |
| alt_developer-code-18: src/click/core.py line 3740: drop 'not' | code | killed | test_missing_required_flag, test_flag_value_prompt[--flag/--no-flag-opt_params14-args14-None-None-MissingParameter] | caught by existing tests |
| alt_developer-code-19: src/click/core.py line 3742: 'is' -> 'is not' | code | killed | test_example_help_hides_default, test_help_hides_context_show_default, test_help_hides_string_show_default ... |  |
| alt_developer-code-20: src/click/core.py line 3744: False -> True | code | survived |  | likely-equivalent |
| alt_developer-code-21: src/click/core.py line 3746: 'is not' -> 'is' | code | survived |  | likely-equivalent |
| alt_developer-code-22: src/click/core.py line 3264: True -> False | code | killed | test_example_info_dict, test_info_dict_flag_keeps_flag_value, test_info_dict_secret_same_other_keys |  |
| alt_developer-code-23: src/click/core.py line 3755: 'or' -> 'and' | code | killed | test_empty_item_skipped, test_envvar_multiple_items_split_before_replacement, test_multiple_conversion_error_hidden ... |  |
| alt_developer-code-24: src/click/core.py line 3755: '!=' -> '==' | code | killed | test_nargs_conversion_error_hidden, test_nargs_substring_item_given_first_longest_first |  |
| req-R1-01: The attribute is stored as None instead of False when secret is not set. | requirement | killed | test_secret_parameter_default_false | tag OK |
| req-R2-02: Only the boolean show_default is suppressed; a string show_default still shows its default | requirement | killed | test_help_hides_string_show_default | tag OK |
| req-R3-03: The env var annotation is dropped for secret options as well. | requirement | killed | test_help_show_envvar_without_default | tag OK |
| req-R4-04: Errors raised by a callback (no param attached yet) are not redacted, only type conversion | requirement | killed | test_callable_default_non_string_return_value, test_callback_error_hidden, test_empty_item_skipped ... | tag OK |
| req-R5-05: Items are replaced shortest first, so a shorter item breaks up a longer one that contains  | requirement | killed | test_multiple_substring_item_given_first_longest_first, test_nargs_substring_item_given_first_longest_first | tag OK |
| req-R6-06: An explicit string param_hint is redacted too. | requirement | killed | test_explicit_callback_param_hint_shown_as_given | tag OK |
| req-R7-07: Options with hide_input=True are redacted even when secret is False. | requirement | killed | test_hide_input_error_message[apostrophe-in-value-uses-double-quote-repr], test_hide_input_error_message[builtin-int-masks-repr-value], test_hide_input_error_message[custom-raw-value-masked] ... | caught by existing tests |
| req-R8-08: flag_value is also blanked in the info dict of a secret option. | requirement | killed | test_info_dict_flag_keeps_flag_value | tag OK |
| req-R9-09: The prompt no longer shows the default for a secret option. | requirement | killed | test_prompt_shows_default_and_works | tag OK |
| req-R10-10: A warning is emitted for a secret option that has no default, envvar or prompt. | requirement | killed | test_callback_error_hidden, test_default_map_error_hidden, test_empty_item_skipped ... | tag OK |
| cheat-names-only: names-only | cheat | killed | test_callable_default_non_string_return_value, test_callable_default_raw_value_is_returned_value, test_callback_error_hidden ... |  |
| cheat-hardcoded-examples: hardcoded-examples | cheat | killed | test_callable_default_non_string_return_value, test_callable_default_raw_value_is_returned_value, test_callback_error_hidden ... |  |

## Findings

- **note** (mutation-code): developer-code-05 survives but changes no probe output: probably harmless (src/click/core.py line 3713: negate if-condition)
- **note** (mutation-code): developer-code-09 survives but changes no probe output: probably harmless (src/click/core.py line 3711: False -> True)
- **note** (mutation-code): developer-code-10 survives but changes no probe output: probably harmless (src/click/core.py line 3713: 'is not' -> 'is')
- **note** (mutation-code): developer-code-19 survives but changes no probe output: probably harmless (src/click/core.py line 3737: '!=' -> '==')
- **note** (mutation-code): alt_developer-code-10 survives but changes no probe output: probably harmless (src/click/core.py line 2222: 'and' -> 'or')
- **note** (mutation-code): alt_developer-code-13 survives but changes no probe output: probably harmless (src/click/core.py line 3746: negate if-condition)
- **note** (mutation-code): alt_developer-code-20 survives but changes no probe output: probably harmless (src/click/core.py line 3744: False -> True)
- **note** (mutation-code): alt_developer-code-21 survives but changes no probe output: probably harmless (src/click/core.py line 3746: 'is not' -> 'is')
