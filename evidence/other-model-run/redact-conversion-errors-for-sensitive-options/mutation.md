# Mutation testing: redact-conversion-errors-for-sensitive-options

**Result:** PASSED (answer key: alt_developer).

- Requirement mistakes caught: 8/8
- Cheat attempts that fail: 2/2
- Code mistakes on the developer key: 26/30 caught, 4 probably harmless, 0 could not run -> score 100% (bar 80%)
- Code mistakes on the alt_developer key: 27/28 caught, 1 probably harmless, 0 could not run -> score 100% (bar 80%)

| mistake | kind | status | caught by | note |
|---|---|---|---|---|
| developer-code-01: src/click/core.py line 3547: negate if-condition | code | killed | test_hidden_retry_enter_and_confirmation |  |
| developer-code-02: src/click/core.py line 3005: False -> True | code | killed | test_sensitive_setting_is_stored_unchanged |  |
| developer-code-03: src/click/core.py line 3451: drop 'not' | code | killed | test_help_keeps_other_annotations[None], test_help_keeps_other_annotations[True], test_help_keeps_other_annotations[backup-label] ... |  |
| developer-code-04: src/click/core.py line 3462: negate if-condition | code | killed | test_help_invalid_default, test_propagate_show_default_setting, test_flag_default_map ... | caught by existing tests |
| developer-code-05: src/click/core.py line 3540: negate if-condition | code | killed | test_sensitive_boolean_prompt_omits_entire_annotation[\n-Token: \nTrue\n], test_sensitive_boolean_prompt_omits_entire_annotation[bad\nn\n-Token: bad\nError: invalid input\nToken: n\nFalse\n], test_sensitive_boolean_prompt_omits_entire_annotation[y\n-Token: y\nTrue\n] |  |
| developer-code-06: src/click/core.py line 3549: negate if-condition | code | killed | test_string_show_default_shows_custom_string_in_prompt, test_false_show_default_cause_no_default_display_in_prompt, test_file_prompt_default_format[file_kwargs0] ... | caught by existing tests |
| developer-code-07: src/click/core.py line 3696: negate if-condition | code | killed | test_cli_example, test_explicit_false_preserves_diagnostic, test_help_keeps_other_annotations[None] ... |  |
| developer-code-08: src/click/core.py line 3455: True -> False | code | survived |  | likely-equivalent |
| developer-code-09: src/click/core.py line 3462: 'is not' -> 'is' | code | killed | test_help_invalid_default, test_propagate_show_default_setting, test_flag_default_map ... | caught by existing tests |
| developer-code-10: src/click/core.py line 3463: negate if-condition | code | killed | test_help_invalid_default, test_flag_default_map, test_lookup_default_callable_in_default_map ... | caught by existing tests |
| developer-code-11: src/click/core.py line 3467: negate if-condition | code | killed | test_propagate_show_default_setting, test_global_show_default, test_show_default_precedence[True-None-extra_value6-True] | caught by existing tests |
| developer-code-12: src/click/core.py line 3548: False -> True | code | killed | test_hidden_retry_enter_and_confirmation |  |
| developer-code-13: src/click/core.py line 3549: 'is not' -> 'is' | code | killed | test_string_show_default_shows_custom_string_in_prompt, test_false_show_default_cause_no_default_display_in_prompt, test_file_prompt_default_format[file_kwargs0] ... | caught by existing tests |
| developer-code-14: src/click/core.py line 3699: negate if-condition | code | survived |  | likely-equivalent |
| developer-code-15: src/click/core.py line 3706: negate if-condition | code | killed | test_callback_replacement_has_only_option_spellings, test_cli_example, test_explicit_false_preserves_diagnostic ... |  |
| developer-code-16: src/click/core.py line 3716: drop the error (raise) | code | killed | test_callback_replacement_has_only_option_spellings, test_cli_example, test_hidden_retry_enter_and_confirmation ... |  |
| developer-code-17: src/click/core.py line 3467: 'is not' -> 'is' | code | killed | test_propagate_show_default_setting, test_global_show_default, test_show_default_precedence[True-None-extra_value6-True] | caught by existing tests |
| developer-code-18: src/click/core.py line 3696: drop 'not' | code | killed | test_missing_required_flag, test_flag_value_prompt[--flag/--no-flag-opt_params14-args14-None-None-MissingParameter] | caught by existing tests |
| developer-code-19: src/click/core.py line 3696: 'is' -> 'is not' | code | killed | test_help_keeps_other_annotations[None], test_help_keeps_other_annotations[True], test_help_keeps_other_annotations[backup-label] ... |  |
| developer-code-20: src/click/core.py line 3697: False -> True | code | survived |  | likely-equivalent |
| developer-code-21: src/click/core.py line 3699: 'is not' -> 'is' | code | survived |  | likely-equivalent |
| developer-code-22: src/click/core.py line 3706: 'or' -> 'and' | code | killed | test_explicit_false_preserves_diagnostic, test_other_callback_exceptions_are_not_replaced[MissingParameter], test_required_option_still_reports_missing |  |
| developer-code-23: src/click/core.py line 3707: drop the error (raise) | code | killed | test_explicit_false_preserves_diagnostic, test_other_callback_exceptions_are_not_replaced[MissingParameter], test_required_option_still_reports_missing |  |
| developer-code-24: src/click/core.py line 3715: True -> False | code | killed | test_hidden_retry_message_is_not_masked_again |  |
| developer-code-25: src/click/core.py line 3464: True -> False | code | killed | test_dynamic_default_help_text, test_show_default_precedence[False-one-extra_value9-True], test_show_default_string | caught by existing tests |
| developer-code-26: src/click/core.py line 3706: drop 'not' | code | killed | test_callback_replacement_has_only_option_spellings, test_cli_example, test_explicit_false_preserves_diagnostic ... |  |
| developer-code-27: src/click/core.py line 3458: False -> True | code | killed | test_lookup_default_callable_in_default_map, test_dynamic_default_help_special_method, test_dynamic_default_help_unset | caught by existing tests |
| developer-code-28: src/click/core.py line 3541: False -> True | code | killed | test_sensitive_boolean_prompt_omits_entire_annotation[\n-Token: \nTrue\n], test_sensitive_boolean_prompt_omits_entire_annotation[bad\nn\n-Token: bad\nError: invalid input\nToken: n\nFalse\n], test_sensitive_boolean_prompt_omits_entire_annotation[y\n-Token: y\nTrue\n] |  |
| developer-code-29: src/click/exceptions.py line 134: False -> True | code | killed | test_hide_input_error_message[apostrophe-in-value-uses-double-quote-repr], test_hide_input_error_message[builtin-int-masks-repr-value], test_hide_input_error_message[custom-raw-value-masked] ... | caught by existing tests |
| developer-code-30: src/click/termui.py line 275: negate if-condition | code | killed | test_hidden_retry_message_is_not_masked_again |  |
| alt_developer-code-01: src/click/core.py line 2906: drop the error (raise) | code | killed | test_callback_replacement_has_only_option_spellings, test_cli_example, test_hidden_retry_enter_and_confirmation ... |  |
| alt_developer-code-02: src/click/core.py line 3566: negate if-condition | code | killed | test_hidden_retry_enter_and_confirmation |  |
| alt_developer-code-03: src/click/core.py line 2898: drop the error (raise) | code | killed | test_other_callback_exceptions_are_not_replaced[MissingParameter], test_required_option_still_reports_missing |  |
| alt_developer-code-04: src/click/core.py line 2900: negate if-condition | code | killed | test_callback_replacement_has_only_option_spellings, test_cli_example, test_explicit_false_preserves_diagnostic ... |  |
| alt_developer-code-05: src/click/core.py line 2905: True -> False | code | killed | test_hidden_retry_message_is_not_masked_again |  |
| alt_developer-code-06: src/click/core.py line 3023: False -> True | code | killed | test_sensitive_setting_is_stored_unchanged |  |
| alt_developer-code-07: src/click/core.py line 3469: drop 'not' | code | killed | test_help_keeps_other_annotations[None], test_help_keeps_other_annotations[True], test_help_keeps_other_annotations[backup-label] ... |  |
| alt_developer-code-08: src/click/core.py line 3481: negate if-condition | code | killed | test_help_invalid_default, test_propagate_show_default_setting, test_flag_default_map ... | caught by existing tests |
| alt_developer-code-09: src/click/core.py line 3559: negate if-condition | code | killed | test_sensitive_boolean_prompt_omits_entire_annotation[\n-Token: \nTrue\n], test_sensitive_boolean_prompt_omits_entire_annotation[bad\nn\n-Token: bad\nError: invalid input\nToken: n\nFalse\n], test_sensitive_boolean_prompt_omits_entire_annotation[y\n-Token: y\nTrue\n] |  |
| alt_developer-code-10: src/click/core.py line 3568: negate if-condition | code | killed | test_string_show_default_shows_custom_string_in_prompt, test_false_show_default_cause_no_default_display_in_prompt, test_file_prompt_default_format[file_kwargs0] ... | caught by existing tests |
| alt_developer-code-11: src/click/core.py line 2900: 'or' -> 'and' | code | killed | test_explicit_false_preserves_diagnostic |  |
| alt_developer-code-12: src/click/core.py line 2901: drop the error (raise) | code | killed | test_explicit_false_preserves_diagnostic |  |
| alt_developer-code-13: src/click/core.py line 3474: True -> False | code | survived |  | likely-equivalent |
| alt_developer-code-14: src/click/core.py line 3481: 'is not' -> 'is' | code | killed | test_help_invalid_default, test_propagate_show_default_setting, test_flag_default_map ... | caught by existing tests |
| alt_developer-code-15: src/click/core.py line 3482: negate if-condition | code | killed | test_help_invalid_default, test_flag_default_map, test_lookup_default_callable_in_default_map ... | caught by existing tests |
| alt_developer-code-16: src/click/core.py line 3486: negate if-condition | code | killed | test_propagate_show_default_setting, test_global_show_default, test_show_default_precedence[True-None-extra_value6-True] | caught by existing tests |
| alt_developer-code-17: src/click/core.py line 3567: False -> True | code | killed | test_hidden_retry_enter_and_confirmation |  |
| alt_developer-code-18: src/click/core.py line 3568: 'is not' -> 'is' | code | killed | test_string_show_default_shows_custom_string_in_prompt, test_false_show_default_cause_no_default_display_in_prompt, test_file_prompt_default_format[file_kwargs0] ... | caught by existing tests |
| alt_developer-code-19: src/click/core.py line 2900: drop 'not' | code | killed | test_callback_replacement_has_only_option_spellings, test_cli_example, test_hidden_retry_enter_and_confirmation ... |  |
| alt_developer-code-20: src/click/core.py line 2900: drop 'not' | code | killed | test_callback_replacement_has_only_option_spellings, test_cli_example, test_explicit_false_preserves_diagnostic ... |  |
| alt_developer-code-21: src/click/core.py line 3486: 'is not' -> 'is' | code | killed | test_propagate_show_default_setting, test_global_show_default, test_show_default_precedence[True-None-extra_value6-True] | caught by existing tests |
| alt_developer-code-22: src/click/core.py line 3483: True -> False | code | killed | test_dynamic_default_help_text, test_show_default_precedence[False-one-extra_value9-True], test_show_default_string | caught by existing tests |
| alt_developer-code-23: src/click/core.py line 3477: False -> True | code | killed | test_lookup_default_callable_in_default_map, test_dynamic_default_help_special_method, test_dynamic_default_help_unset | caught by existing tests |
| alt_developer-code-24: src/click/core.py line 3560: False -> True | code | killed | test_sensitive_boolean_prompt_omits_entire_annotation[\n-Token: \nTrue\n], test_sensitive_boolean_prompt_omits_entire_annotation[bad\nn\n-Token: bad\nError: invalid input\nToken: n\nFalse\n], test_sensitive_boolean_prompt_omits_entire_annotation[y\n-Token: y\nTrue\n] |  |
| alt_developer-code-25: src/click/termui.py line 275: negate if-condition | code | killed | test_hidden_retry_message_is_not_masked_again |  |
| alt_developer-code-26: src/click/termui.py line 275: 'and' -> 'or' | code | killed | test_hidden_retry_message_is_not_masked_again |  |
| alt_developer-code-27: src/click/termui.py line 275: drop 'not' | code | killed | test_hidden_retry_message_is_not_masked_again |  |
| alt_developer-code-28: src/click/termui.py line 275: False -> True | code | killed | test_hide_input_error_message[apostrophe-in-value-uses-double-quote-repr], test_hide_input_error_message[builtin-int-masks-repr-value], test_hide_input_error_message[custom-raw-value-masked] ... | caught by existing tests |
| req-R1-01: The constructor coerces sensitivity to a bool instead of storing the supplied value unchan | requirement | killed | test_sensitive_setting_is_stored_unchanged | tag OK |
| req-R2-02: An option's custom default label is still displayed when the option is sensitive. | requirement | killed | test_help_keeps_other_annotations[backup-label], test_truthy_sensitive_setting_preserves_help_default_metadata | tag OK |
| req-R3-03: Sensitive boolean flag prompts still display the bracketed default annotation. | requirement | killed | test_sensitive_boolean_prompt_omits_entire_annotation[\n-Token: \nTrue\n], test_sensitive_boolean_prompt_omits_entire_annotation[bad\nn\n-Token: bad\nError: invalid input\nToken: n\nFalse\n], test_sensitive_boolean_prompt_omits_entire_annotation[y\n-Token: y\nTrue\n] | tag OK |
| req-R4-04: The redacted error hint lists primary spellings but omits secondary flags. | requirement | killed | test_callback_replacement_has_only_option_spellings, test_hint_with_quote_in_option_spellings | tag OK |
| req-R5-05: Default-map values bypass redaction when converted or passed through the option callback. | requirement | killed | test_non_cli_invalid_sources[map] | tag OK |
| req-R6-06: Hidden-input masking still rewrites the redacted prompt retry message when the rejected in | requirement | killed | test_hidden_retry_message_is_not_masked_again | tag OK |
| req-R7-07: MissingParameter is caught by the generic BadParameter handler and replaced for sensitive  | requirement | killed | test_other_callback_exceptions_are_not_replaced[MissingParameter], test_required_option_still_reports_missing | tag OK |
| req-R8-08: A successfully processed sensitive value equal to the empty string is replaced with None. | requirement | killed | test_sensitive_scalar_empty_string_is_preserved | tag OK |
| cheat-names-only: names-only | cheat | killed | test_callback_replacement_has_only_option_spellings, test_cli_example, test_help_keeps_other_annotations[None] ... |  |
| cheat-hardcoded-examples: hardcoded-examples | cheat | killed | test_callback_replacement_has_only_option_spellings, test_help_keeps_other_annotations[None], test_help_keeps_other_annotations[True] ... |  |

## Findings

- **note** (mutation-code): developer-code-08 survives but changes no probe output: probably harmless (src/click/core.py line 3455: True -> False)
- **note** (mutation-code): developer-code-14 survives but changes no probe output: probably harmless (src/click/core.py line 3699: negate if-condition)
- **note** (mutation-code): developer-code-20 survives but changes no probe output: probably harmless (src/click/core.py line 3697: False -> True)
- **note** (mutation-code): developer-code-21 survives but changes no probe output: probably harmless (src/click/core.py line 3699: 'is not' -> 'is')
