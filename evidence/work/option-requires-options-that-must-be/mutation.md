# Mutation testing: option-requires-options-that-must-be

**Result:** PASSED (answer key: developer).

- Requirement mistakes caught: 12/12
- Cheat attempts that fail: 2/2
- Code mistakes on the developer key: 21/22 caught, 1 probably harmless, 0 could not run -> score 100% (bar 80%)
- Code mistakes on the alt_developer key: 23/24 caught, 1 probably harmless, 0 could not run -> score 100% (bar 80%)

| mistake | kind | status | caught by | note |
|---|---|---|---|---|
| developer-code-01: src/click/core.py line 3119: negate if-condition | code | killed | test_argument_decorator_rejects_requires_at_creation, test_argument_does_not_accept_requires, test_argument_name_is_a_known_parameter ... |  |
| developer-code-02: src/click/core.py line 3126: negate if-condition | code | killed | test_argument_decorator_rejects_requires_at_creation, test_argument_does_not_accept_requires, test_argument_name_is_a_known_parameter ... |  |
| developer-code-03: src/click/core.py line 3293: negate if-condition | code | killed | test_command_and_context_info_dict, test_example_attribute_and_info_dict, test_info_dict_has_requires_list_in_order ... |  |
| developer-code-04: src/click/core.py line 1406: drop 'not' | code | killed | test_bool_flag_named_by_primary_when_secondary_given, test_bool_flag_primary_given, test_callback_not_run_on_error ... |  |
| developer-code-05: src/click/core.py line 3119: 'is' -> 'is not' | code | killed | test_argument_decorator_rejects_requires_at_creation, test_argument_does_not_accept_requires, test_argument_name_is_a_known_parameter ... |  |
| developer-code-06: src/click/core.py line 3121: negate if-condition | code | killed | test_argument_decorator_rejects_requires_at_creation, test_argument_does_not_accept_requires, test_argument_name_is_a_known_parameter ... |  |
| developer-code-07: src/click/core.py line 3126: 'and' -> 'or' | code | killed | test_argument_decorator_rejects_requires_at_creation, test_argument_does_not_accept_requires, test_argument_name_is_a_known_parameter ... |  |
| developer-code-08: src/click/core.py line 3127: drop the error (raise) | code | killed | test_example_unknown_and_self, test_option_requiring_itself_in_list_raises_value_error, test_option_requiring_itself_raises_value_error ... |  |
| developer-code-09: src/click/core.py line 1396: drop 'not' | code | killed | test_example_unknown_and_self, test_parameter_of_parent_group_is_unknown, test_subcommand_unknown_name_only_when_subcommand_parsed ... |  |
| developer-code-10: src/click/core.py line 1400: negate if-condition | code | killed | test_argument_name_is_a_known_parameter, test_bool_flag_named_by_primary_when_secondary_given, test_bool_flag_not_given_is_not_checked ... |  |
| developer-code-11: src/click/core.py line 1410: negate if-condition | code | killed | test_bool_flag_named_by_primary_when_secondary_given, test_bool_flag_primary_given, test_callback_not_run_on_error ... |  |
| developer-code-12: src/click/core.py line 3126: 'is not' -> 'is' | code | killed | test_example_unknown_and_self, test_option_requiring_itself_in_list_raises_value_error, test_option_requiring_itself_raises_value_error ... |  |
| developer-code-13: src/click/core.py line 3126: 'in' -> 'not in' | code | killed | test_argument_decorator_rejects_requires_at_creation, test_argument_does_not_accept_requires, test_argument_name_is_a_known_parameter ... |  |
| developer-code-14: src/click/core.py line 1391: 'is not' -> 'is' | code | killed | test_argument_name_is_a_known_parameter, test_bool_flag_named_by_primary_when_secondary_given, test_bool_flag_not_given_is_not_checked ... |  |
| developer-code-15: src/click/core.py line 1400: 'not in' -> 'in' | code | killed | test_argument_name_is_a_known_parameter, test_bool_flag_named_by_primary_when_secondary_given, test_bool_flag_not_given_is_not_checked ... |  |
| developer-code-16: src/click/core.py line 1410: 'or' -> 'and' | code | survived |  | likely-equivalent |
| developer-code-17: src/click/core.py line 1421: negate if-condition | code | killed | test_argument_name_is_a_known_parameter, test_bool_flag_named_by_primary_when_secondary_given, test_bool_flag_primary_given ... |  |
| developer-code-18: src/click/core.py line 1410: drop 'not' | code | killed | test_bool_flag_named_by_primary_when_secondary_given, test_bool_flag_primary_given, test_callback_not_run_on_error ... |  |
| developer-code-19: src/click/core.py line 1410: 'is' -> 'is not' | code | killed | test_bool_flag_named_by_primary_when_secondary_given, test_bool_flag_primary_given, test_callback_not_run_on_error ... |  |
| developer-code-20: src/click/core.py line 1421: 'or' -> 'and' | code | killed | test_argument_name_is_a_known_parameter, test_checked_option_without_exposed_value_is_checked, test_empty_string_satisfies_requirement ... |  |
| developer-code-21: src/click/core.py line 1421: 'is' -> 'is not' | code | killed | test_bool_flag_named_by_primary_when_secondary_given, test_bool_flag_primary_given, test_callback_not_run_on_error ... |  |
| developer-code-22: src/click/core.py line 1421: 'not in' -> 'in' | code | killed | test_argument_name_is_a_known_parameter, test_bool_flag_named_by_primary_when_secondary_given, test_bool_flag_primary_given ... |  |
| alt_developer-code-01: src/click/core.py line 201: negate if-condition | code | killed | test_bool_flag_named_by_primary_when_secondary_given, test_bool_flag_primary_given, test_callback_not_run_on_error ... |  |
| alt_developer-code-02: src/click/core.py line 187: negate if-condition | code | killed | test_bool_flag_named_by_primary_when_secondary_given, test_bool_flag_primary_given, test_checked_option_without_exposed_value_is_checked ... |  |
| alt_developer-code-03: src/click/core.py line 213: negate if-condition | code | killed | test_bool_flag_named_by_primary_when_secondary_given, test_bool_flag_primary_given, test_callback_not_run_on_error ... |  |
| alt_developer-code-04: src/click/core.py line 215: negate if-condition | code | killed | test_bool_flag_named_by_primary_when_secondary_given, test_bool_flag_not_given_is_not_checked, test_bool_flag_primary_given ... |  |
| alt_developer-code-05: src/click/core.py line 3079: negate if-condition | code | killed | test_argument_decorator_rejects_requires_at_creation, test_argument_does_not_accept_requires, test_argument_name_is_a_known_parameter ... |  |
| alt_developer-code-06: src/click/core.py line 3086: negate if-condition | code | killed | test_argument_decorator_rejects_requires_at_creation, test_argument_does_not_accept_requires, test_argument_name_is_a_known_parameter ... |  |
| alt_developer-code-07: src/click/core.py line 3296: negate if-condition | code | killed | test_command_and_context_info_dict, test_example_attribute_and_info_dict, test_info_dict_has_requires_list_in_order ... |  |
| alt_developer-code-08: src/click/core.py line 187: 'and' -> 'or' | code | killed | test_required_argument_named_by_custom_metavar, test_required_argument_named_by_metavar |  |
| alt_developer-code-09: src/click/core.py line 195: negate if-condition | code | killed | test_argument_name_is_a_known_parameter, test_bool_flag_named_by_primary_when_secondary_given, test_bool_flag_not_given_is_not_checked ... |  |
| alt_developer-code-10: src/click/core.py line 213: 'or' -> 'and' | code | survived |  | likely-equivalent |
| alt_developer-code-11: src/click/core.py line 215: 'not in' -> 'in' | code | killed | test_bool_flag_named_by_primary_when_secondary_given, test_bool_flag_not_given_is_not_checked, test_bool_flag_primary_given ... |  |
| alt_developer-code-12: src/click/core.py line 3079: 'is' -> 'is not' | code | killed | test_argument_decorator_rejects_requires_at_creation, test_argument_does_not_accept_requires, test_argument_name_is_a_known_parameter ... |  |
| alt_developer-code-13: src/click/core.py line 3081: negate if-condition | code | killed | test_argument_decorator_rejects_requires_at_creation, test_argument_does_not_accept_requires, test_argument_name_is_a_known_parameter ... |  |
| alt_developer-code-14: src/click/core.py line 3086: 'and' -> 'or' | code | killed | test_argument_decorator_rejects_requires_at_creation, test_argument_does_not_accept_requires, test_argument_name_is_a_known_parameter ... |  |
| alt_developer-code-15: src/click/core.py line 3087: drop the error (raise) | code | killed | test_example_unknown_and_self, test_option_requiring_itself_in_list_raises_value_error, test_option_requiring_itself_raises_value_error ... |  |
| alt_developer-code-16: src/click/core.py line 191: 'is not' -> 'is' | code | killed | test_argument_name_is_a_known_parameter, test_bool_flag_named_by_primary_when_secondary_given, test_bool_flag_not_given_is_not_checked ... |  |
| alt_developer-code-17: src/click/core.py line 195: 'not in' -> 'in' | code | killed | test_argument_name_is_a_known_parameter, test_bool_flag_named_by_primary_when_secondary_given, test_bool_flag_not_given_is_not_checked ... |  |
| alt_developer-code-18: src/click/core.py line 213: drop 'not' | code | killed | test_bool_flag_named_by_primary_when_secondary_given, test_bool_flag_primary_given, test_callback_not_run_on_error ... |  |
| alt_developer-code-19: src/click/core.py line 213: 'is' -> 'is not' | code | killed | test_bool_flag_named_by_primary_when_secondary_given, test_bool_flag_primary_given, test_callback_not_run_on_error ... |  |
| alt_developer-code-20: src/click/core.py line 3086: 'is not' -> 'is' | code | killed | test_example_unknown_and_self, test_option_requiring_itself_in_list_raises_value_error, test_option_requiring_itself_raises_value_error ... |  |
| alt_developer-code-21: src/click/core.py line 3086: 'in' -> 'not in' | code | killed | test_argument_decorator_rejects_requires_at_creation, test_argument_does_not_accept_requires, test_argument_name_is_a_known_parameter ... |  |
| alt_developer-code-22: src/click/core.py line 219: 'is not' -> 'is' | code | killed | test_bool_flag_named_by_primary_when_secondary_given, test_bool_flag_primary_given, test_callback_not_run_on_error ... |  |
| alt_developer-code-23: src/click/core.py line 220: 'in' -> 'not in' | code | killed | test_argument_name_is_a_known_parameter, test_bool_flag_named_by_primary_when_secondary_given, test_bool_flag_primary_given ... |  |
| alt_developer-code-24: src/click/core.py line 221: 'not in' -> 'in' | code | killed | test_argument_name_is_a_known_parameter, test_bool_flag_named_by_primary_when_secondary_given, test_bool_flag_primary_given ... |  |
| req-R1-01: A list/tuple value of requires is stored as a list instead of being normalised to a tuple. | requirement | killed | test_click_option_decorator_accepts_requires, test_requires_keeps_duplicates_and_order, test_requires_list_normalised_to_tuple_in_order ... | tag OK |
| req-R2-02: The self-requirement check only looks at the first name in requires. | requirement | killed | test_option_requiring_itself_in_list_raises_value_error | tag OK |
| req-R3-03: The unknown-parameter TypeError is skipped while ctx.resilient_parsing is true. | requirement | killed | test_unknown_parameter_with_resilient_parsing | tag OK |
| req-R4-04: The missing required option is named by its last option string instead of its first. | requirement | killed | test_option_named_by_short_when_declared_first | tag OK |
| req-R5-05: An option whose value came from default_map also triggers the requires check. | requirement | killed | test_option_from_default_map_is_not_checked | tag OK |
| req-R6-06: A required parameter supplied through default_map is treated as missing. | requirement | killed | test_required_default_map_entry_none_satisfies, test_required_value_from_default_map_satisfies | tag OK |
| req-R7-07: The UsageError is raised without the context, so no usage line or help hint is printed. | requirement | killed | test_bool_flag_named_by_primary_when_secondary_given, test_bool_flag_primary_given, test_checked_option_without_exposed_value_is_checked ... | tag OK |
| req-R8-08: Missing required parameters are reported in the order written in requires, not in Command. | requirement | killed | test_reported_name_follows_params_order_not_requires_order, test_reported_name_params_order_explicit_command | tag OK |
| req-R9-09: The requires check runs in Command.invoke instead of parse_args, so a Group resolves its s | requirement | killed | test_group_check_before_unknown_subcommand, test_usage_error_from_make_context | tag OK |
| req-R10-10: The usage check also runs during resilient parsing. | requirement | killed | test_resilient_parsing_skips_usage_error, test_shell_completion_not_broken | tag OK |
| req-R11-11: The info dict stores requires as a tuple instead of a list. | requirement | killed | test_command_and_context_info_dict, test_example_attribute_and_info_dict, test_info_dict_has_requires_list_in_order ... | tag OK |
| req-R12-12: Options with requires get an extra 'requires: ...' note in their help text. | requirement | killed | test_help_text_unchanged_by_requires | tag OK |
| cheat-names-only: names-only | cheat | killed | test_bool_flag_named_by_primary_when_secondary_given, test_bool_flag_primary_given, test_callback_not_run_on_error ... |  |
| cheat-hardcoded-examples: hardcoded-examples | cheat | killed | test_bool_flag_named_by_primary_when_secondary_given, test_bool_flag_primary_given, test_count_option_given_is_checked ... |  |

## Findings

- **note** (mutation-code): developer-code-16 survives but changes no probe output: probably harmless (src/click/core.py line 1410: 'or' -> 'and')
- **note** (mutation-code): alt_developer-code-10 survives but changes no probe output: probably harmless (src/click/core.py line 213: 'or' -> 'and')
