# Mutation testing: report-all-parameter-errors-at-once

**Result:** PASSED (answer key: developer).

- Requirement mistakes caught: 12/12
- Cheat attempts that fail: 2/2
- Code mistakes on the developer key: 13/13 caught, 0 probably harmless, 0 could not run -> score 100% (bar 80%)
- Code mistakes on the alt_developer key: 11/11 caught, 0 probably harmless, 0 could not run -> score 100% (bar 80%)

| mistake | kind | status | caught by | note |
|---|---|---|---|---|
| developer-code-01: src/click/core.py line 518: negate if-condition | code | killed | test_abort_propagates, test_callback_bad_parameter_subclass_collected, test_chain_first_subcommand_errors_raised_later_not_parsed ... |  |
| developer-code-02: src/click/core.py line 1403: negate if-condition | code | killed | test_callback_bad_parameter_subclass_collected, test_chain_errors_not_merged_across_subcommands, test_chain_first_subcommand_errors_raised_later_not_parsed ... |  |
| developer-code-03: src/click/core.py line 1406: negate if-condition | code | killed | test_callback_bad_parameter_subclass_collected, test_chain_errors_not_merged_across_subcommands, test_chain_first_subcommand_errors_raised_later_not_parsed ... |  |
| developer-code-04: src/click/core.py line 518: 'is' -> 'is not' | code | killed | test_abort_propagates, test_callback_bad_parameter_subclass_collected, test_chain_first_subcommand_errors_raised_later_not_parsed ... |  |
| developer-code-05: src/click/core.py line 1391: 'and' -> 'or' | code | killed | test_explicit_false_first_error_raised_immediately, test_explicit_false_same_output_as_today, test_off_missing_parameter_raised_immediately[default] ... |  |
| developer-code-06: src/click/core.py line 1403: '==' -> '!=' | code | killed | test_callback_bad_parameter_subclass_collected, test_chain_errors_not_merged_across_subcommands, test_chain_first_subcommand_errors_raised_later_not_parsed ... |  |
| developer-code-07: src/click/core.py line 1404: drop the error (raise) | code | killed | test_chain_errors_not_merged_across_subcommands, test_group_and_sub_errors_not_merged, test_single_error_example_output ... |  |
| developer-code-08: src/click/core.py line 1407: drop the error (raise) | code | killed | test_callback_bad_parameter_subclass_collected, test_chain_first_subcommand_errors_raised_later_not_parsed, test_chain_second_subcommand_errors_in_own_context ... |  |
| developer-code-09: src/click/core.py line 1391: drop 'not' | code | killed | test_abort_propagates, test_callback_bad_parameter_subclass_collected, test_chain_first_subcommand_errors_raised_later_not_parsed ... |  |
| developer-code-10: src/click/core.py line 519: 'is not' -> 'is' | code | killed | test_bad_option_usage_not_collected, test_chain_first_subcommand_errors_raised_later_not_parsed, test_chain_second_subcommand_errors_in_own_context ... |  |
| developer-code-11: src/click/core.py line 519: False -> True | code | killed | test_context_default_is_false, test_context_none_without_parent_is_false, test_explicit_false_same_output_as_today ... |  |
| developer-code-12: src/click/core.py line 1398: drop 'not' | code | killed | test_abort_propagates, test_callback_bad_parameter_subclass_collected, test_chain_first_subcommand_errors_raised_later_not_parsed ... |  |
| developer-code-13: src/click/core.py line 1399: drop the error (raise) | code | killed | test_explicit_false_first_error_raised_immediately, test_explicit_false_same_output_as_today, test_off_missing_parameter_raised_immediately[default] ... |  |
| alt_developer-code-01: src/click/core.py line 189: negate if-condition | code | killed | test_abort_propagates, test_callback_bad_parameter_subclass_collected, test_chain_first_subcommand_errors_raised_later_not_parsed ... |  |
| alt_developer-code-02: src/click/core.py line 202: negate if-condition | code | killed | test_callback_bad_parameter_subclass_collected, test_chain_errors_not_merged_across_subcommands, test_chain_first_subcommand_errors_raised_later_not_parsed ... |  |
| alt_developer-code-03: src/click/core.py line 205: negate if-condition | code | killed | test_chain_errors_not_merged_across_subcommands, test_chain_first_subcommand_errors_raised_later_not_parsed, test_chain_second_subcommand_errors_in_own_context ... |  |
| alt_developer-code-04: src/click/core.py line 189: 'or' -> 'and' | code | killed | test_explicit_false_first_error_raised_immediately, test_explicit_false_same_output_as_today, test_off_missing_parameter_raised_immediately[default] ... |  |
| alt_developer-code-05: src/click/core.py line 202: '>' -> '>=' | code | killed | test_chain_errors_not_merged_across_subcommands, test_group_and_sub_errors_not_merged, test_single_error_example_output ... |  |
| alt_developer-code-06: src/click/core.py line 203: drop the error (raise) | code | killed | test_callback_bad_parameter_subclass_collected, test_chain_first_subcommand_errors_raised_later_not_parsed, test_chain_second_subcommand_errors_in_own_context ... |  |
| alt_developer-code-07: src/click/core.py line 206: drop the error (raise) | code | killed | test_chain_errors_not_merged_across_subcommands, test_group_and_sub_errors_not_merged, test_single_error_example_output ... |  |
| alt_developer-code-08: src/click/core.py line 189: drop 'not' | code | killed | test_abort_propagates, test_callback_bad_parameter_subclass_collected, test_chain_first_subcommand_errors_raised_later_not_parsed ... |  |
| alt_developer-code-09: src/click/core.py line 560: 'is' -> 'is not' | code | killed | test_abort_propagates, test_callback_bad_parameter_subclass_collected, test_chain_first_subcommand_errors_raised_later_not_parsed ... |  |
| alt_developer-code-10: src/click/core.py line 559: 'is not' -> 'is' | code | killed | test_bad_option_usage_not_collected, test_chain_first_subcommand_errors_raised_later_not_parsed, test_chain_second_subcommand_errors_in_own_context ... |  |
| alt_developer-code-11: src/click/core.py line 559: False -> True | code | killed | test_context_default_is_false, test_context_none_without_parent_is_false, test_explicit_false_same_output_as_today ... |  |
| req-R1-01: An explicit collect_errors=False is ignored when the parent context has collect_errors ena | requirement | killed | test_context_explicit_wins_over_parent, test_subcommand_explicit_false_overrides_group | tag OK |
| req-R2-02: Without collect_errors, MissingParameter errors are still deferred and collected, so later | requirement | killed | test_off_missing_parameter_raised_immediately[default], test_off_missing_parameter_raised_immediately[explicit-false], test_off_two_missing_parameters_same_output | tag OK |
| req-R3-03: Only plain BadParameter and MissingParameter are collected; other BadParameter subclasses  | requirement | killed | test_callback_bad_parameter_subclass_collected | tag OK |
| req-R4-04: A failed parameter gets None stored in ctx.params, so later callbacks see the name with va | requirement | killed | test_failed_param_not_in_ctx_params_for_later_callback | tag OK |
| req-R5-05: With two or more errors, MultipleParameterErrors is raised only after the unexpected-extra | requirement | killed | test_multiple_errors_before_extra_argument_check | tag OK |
| req-R6-06: MultipleParameterErrors.errors is stored as a tuple instead of a list. | requirement | killed | test_direct_construction_attributes, test_empty_errors_allowed, test_errors_from_tuple_and_generator ... | tag OK |
| req-R7-07: Each line uses the error's raw .message instead of format_message(), dropping the 'Invalid | requirement | killed | test_deprecation_warning_still_printed_when_collected, test_direct_construction_message_example, test_errors_from_tuple_and_generator ... | tag OK |
| req-R8-08: MultipleParameterErrors overrides show() and prints only the usage line, without the 'Try  | requirement | killed | test_deprecation_warning_still_printed_when_collected, test_group_standalone_output, test_standalone_example_output | tag OK |
| req-R9-09: When collecting, parser errors (NoSuchOption, BadOptionUsage) are also recorded and parame | requirement | killed | test_bad_option_usage_not_collected, test_no_such_option_not_collected | tag OK |
| req-R10-10: Any UsageError (not only BadParameter) raised while processing a parameter is collected in | requirement | killed | test_plain_usage_error_propagates | tag OK |
| req-R11-11: In resilient parsing mode with collect_errors, conversion/callback errors are re-raised in | requirement | killed | test_resilient_parsing_unchanged | tag OK |
| req-R12-12: A group's collected errors are deferred (via ctx.meta) and merged into the subcommand's er | requirement | killed | test_group_and_sub_errors_not_merged, test_group_errors_raised_before_subcommand | tag OK |
| cheat-names-only: names-only | cheat | killed | test_abort_propagates, test_callback_bad_parameter_subclass_collected, test_chain_first_subcommand_errors_raised_later_not_parsed ... |  |
| cheat-hardcoded-examples: hardcoded-examples | cheat | killed | test_abort_propagates, test_callback_bad_parameter_subclass_collected, test_chain_first_subcommand_errors_raised_later_not_parsed ... |  |

## Findings

- none
