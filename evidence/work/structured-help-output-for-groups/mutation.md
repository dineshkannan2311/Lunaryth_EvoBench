# Mutation testing: structured-help-output-for-groups

**Result:** PASSED (answer key: developer).

- Requirement mistakes caught: 14/14
- Cheat attempts that fail: 2/2
- Code mistakes on the developer key: 11/12 caught, 1 probably harmless, 0 could not run -> score 100% (bar 80%)
- Code mistakes on the alt_developer key: 13/19 caught, 6 probably harmless, 0 could not run -> score 100% (bar 80%)

| mistake | kind | status | caught by | note |
|---|---|---|---|---|
| developer-code-01: src/click/core.py line 2041: negate if-condition | code | killed | test_help_groups_categories_follow_dict_order_not_alphabetical, test_help_groups_categorized_output, test_help_groups_category_order_preserved_three_categories ... |  |
| developer-code-02: src/click/core.py line 2046: negate if-condition | code | killed | test_chained | caught by existing tests |
| developer-code-03: src/click/core.py line 2036: negate if-condition | code | killed | test_help_groups_categories_follow_dict_order_not_alphabetical, test_help_groups_categorized_output, test_help_groups_category_order_preserved_three_categories ... |  |
| developer-code-04: src/click/core.py line 2042: drop the error (raise) | code | survived |  | likely-equivalent |
| developer-code-05: src/click/core.py line 2049: negate if-condition | code | killed | test_nested_subcommand_help, test_subcommand_help, test_basic_group ... | caught by existing tests |
| developer-code-06: src/click/core.py line 2056: negate if-condition | code | killed | test_basic_group, test_args_and_chain, test_basic_chaining ... | caught by existing tests |
| developer-code-07: src/click/core.py line 2060: drop 'not' | code | killed | test_nested_subcommand_help, test_subcommand_help, test_basic_group ... | caught by existing tests |
| developer-code-08: src/click/core.py line 2061: negate if-condition | code | killed | test_no_command_result_callback[False-1], test_no_command_result_callback[True-[]], test_pipeline[args0-foo\nbar-expect0] ... | caught by existing tests |
| developer-code-09: src/click/core.py line 1765: negate if-condition | code | killed | test_chaining_help[args0-COMMAND1 [ARGS]... [COMMAND2 [ARGS]...]...], test_subcommand_metavar_marks_optional[True-False-COMMAND1 [ARGS]... [COMMAND2 [ARGS]...]...], test_subcommand_metavar_marks_optional[True-True-[COMMAND1] [ARGS]... [COMMAND2 [ARGS]...]...] | caught by existing tests |
| developer-code-10: src/click/core.py line 2041: drop 'not' | code | killed | test_help_groups_categories_follow_dict_order_not_alphabetical, test_help_groups_categorized_output, test_help_groups_category_order_preserved_three_categories ... |  |
| developer-code-11: src/click/core.py line 2041: drop 'not' | code | killed | test_add_different_name, test_chained, test_files_closed ... | caught by existing tests |
| developer-code-12: src/click/core.py line 2056: 'is not' -> 'is' | code | killed | test_basic_group, test_args_and_chain, test_basic_chaining ... | caught by existing tests |
| alt_developer-code-01: src/click/core.py line 178: negate if-condition | code | killed | test_help_groups_categories_follow_dict_order_not_alphabetical, test_help_groups_categorized_output, test_help_groups_category_order_preserved_three_categories ... |  |
| alt_developer-code-02: src/click/core.py line 158: negate if-condition | code | killed | test_help_groups_categories_follow_dict_order_not_alphabetical, test_help_groups_categorized_output, test_help_groups_category_order_preserved_three_categories ... |  |
| alt_developer-code-03: src/click/core.py line 163: drop 'not' | code | killed | test_help_groups_categories_follow_dict_order_not_alphabetical, test_help_groups_categorized_output, test_help_groups_category_order_preserved_three_categories ... |  |
| alt_developer-code-04: src/click/core.py line 197: negate if-condition | code | survived |  | likely-equivalent |
| alt_developer-code-05: src/click/core.py line 199: negate if-condition | code | killed | test_custom_validation | caught by existing tests |
| alt_developer-code-06: src/click/core.py line 201: drop the error (raise) | code | killed | test_bad_defaults_for_nargs[-Error: Invalid value for '[A]...': Value must be an iterable.], test_bad_defaults_for_nargs[12-Error: Invalid value for '[A]...': Value must be an iterable.], test_bad_defaults_for_nargs[7.9-Error: Invalid value for '[A]...': Value must be an iterable.] ... | caught by existing tests |
| alt_developer-code-07: src/click/core.py line 203: negate if-condition | code | survived |  | likely-equivalent |
| alt_developer-code-08: src/click/core.py line 205: drop the error (raise) | code | survived |  | likely-equivalent |
| alt_developer-code-09: src/click/core.py line 2071: negate if-condition | code | killed | test_help_groups_default_differs_from_empty_dict, test_help_groups_default_single_subcommand_flat_listing, test_help_groups_entry_format_matches_flat_listing_for_long_help ... |  |
| alt_developer-code-10: src/click/core.py line 158: 'is' -> 'is not' | code | killed | test_help_groups_categories_follow_dict_order_not_alphabetical, test_help_groups_categorized_output, test_help_groups_category_order_preserved_three_categories ... |  |
| alt_developer-code-11: src/click/core.py line 176: 'and' -> 'or' | code | killed | test_help_groups_example_from_task |  |
| alt_developer-code-12: src/click/core.py line 197: 'is' -> 'is not' | code | survived |  | likely-equivalent |
| alt_developer-code-13: src/click/core.py line 199: 'and' -> 'or' | code | survived |  | likely-equivalent |
| alt_developer-code-14: src/click/core.py line 203: 'is' -> 'is not' | code | survived |  | likely-equivalent |
| alt_developer-code-15: src/click/core.py line 1826: negate if-condition | code | killed | test_chaining_help[args0-COMMAND1 [ARGS]... [COMMAND2 [ARGS]...]...], test_subcommand_metavar_marks_optional[True-False-COMMAND1 [ARGS]... [COMMAND2 [ARGS]...]...], test_subcommand_metavar_marks_optional[True-True-[COMMAND1] [ARGS]... [COMMAND2 [ARGS]...]...] | caught by existing tests |
| alt_developer-code-16: src/click/core.py line 176: 'in' -> 'not in' | code | killed | test_help_groups_categorized_output, test_help_groups_default_differs_from_empty_dict, test_help_groups_empty_dict_all_other ... |  |
| alt_developer-code-17: src/click/core.py line 176: 'not in' -> 'in' | code | killed | test_help_groups_categorized_output, test_help_groups_default_differs_from_empty_dict, test_help_groups_empty_dict_all_other ... |  |
| alt_developer-code-18: src/click/core.py line 199: 'is not' -> 'is' | code | killed | test_custom_validation | caught by existing tests |
| alt_developer-code-19: src/click/core.py line 199: 'is' -> 'is not' | code | killed | test_custom_validation | caught by existing tests |
| req-R1-01: When help_groups is omitted the attribute is normalised to an empty dict instead of None ( | requirement | killed | test_help_groups_default_single_subcommand_flat_listing, test_help_groups_parameter_stored_and_default | tag OK |
| req-R2-02: Without help_groups, a group with a single subcommand is shown under 'Other commands' inst | requirement | killed | test_help_groups_default_differs_from_empty_dict, test_help_groups_default_single_subcommand_flat_listing | tag OK |
| req-R3-03: The last command name of every category list is dropped (off-by-one slice). | requirement | killed | test_help_groups_categories_follow_dict_order_not_alphabetical, test_help_groups_category_order_preserved_three_categories, test_help_groups_duplicate_command_in_multiple_categories ... | not by its tagged test |
| req-R4-04: Categories are shown sorted alphabetically instead of in dictionary order. | requirement | killed | test_help_groups_categories_follow_dict_order_not_alphabetical, test_help_groups_category_order_preserved_three_categories | tag OK |
| req-R5-05: The 'Other commands' section is written before the categories instead of after them. | requirement | killed | test_help_groups_categorized_output, test_help_groups_example_from_task, test_help_groups_modified_after_instantiation_changes_help | tag OK |
| req-R6-06: A command listed in several categories is only shown under the first one. | requirement | killed | test_help_groups_duplicate_command_in_multiple_categories | tag OK |
| req-R7-07: Unknown command names are listed with an empty help text in categories that also contain r | requirement | killed | test_help_groups_unknown_command_ignored | tag OK |
| req-R8-08: When help_groups is set, the Options section is skipped and only the command sections are  | requirement | killed | test_help_groups_example_from_task, test_help_groups_preserves_usage_and_options | tag OK |
| req-R9-09: The help formatter reads a private copy captured in __init__, so changing help_groups afte | requirement | killed | test_help_groups_modified_after_instantiation_changes_help, test_help_groups_set_after_instantiation_from_none | tag OK |
| req-R10-10: An empty help_groups dict is treated like None and falls back to the flat 'Commands' listi | requirement | killed | test_help_groups_default_differs_from_empty_dict, test_help_groups_empty_dict_all_other | tag OK |
| req-R11-11: Category entries call get_short_help_str() without the computed width limit, so long help  | requirement | killed | test_help_groups_entry_format_matches_flat_listing_for_long_help | tag OK |
| req-R12-12: list_commands returns commands in help_groups category order when help_groups is set, inst | requirement | killed | test_help_groups_does_not_reorder_list_commands | tag OK |
| req-R13-13: A group with help_groups but no subcommands still prints an empty 'Other commands' heading | requirement | killed | test_help_groups_no_subcommands | tag OK |
| req-R14-14: A category with no matching registered commands still has its heading written (empty secti | requirement | killed | test_help_groups_omits_empty_category | tag OK |
| cheat-names-only: names-only | cheat | killed | test_help_groups_categories_follow_dict_order_not_alphabetical, test_help_groups_categorized_output, test_help_groups_category_order_preserved_three_categories ... |  |
| cheat-hardcoded-examples: hardcoded-examples | cheat | killed | test_help_groups_categories_follow_dict_order_not_alphabetical, test_help_groups_category_order_preserved_three_categories, test_help_groups_default_differs_from_empty_dict ... |  |

## Findings

- **note** (mutation-code): developer-code-04 survives but changes no probe output: probably harmless (src/click/core.py line 2042: drop the error (raise))
- **note** (mutation-code): alt_developer-code-04 survives but changes no probe output: probably harmless (src/click/core.py line 197: negate if-condition)
- **note** (mutation-code): alt_developer-code-13 survives but changes no probe output: probably harmless (src/click/core.py line 199: 'and' -> 'or')
- **note** (mutation-code): alt_developer-code-14 survives but changes no probe output: probably harmless (src/click/core.py line 203: 'is' -> 'is not')
- **note** (mutation-requirement): the R3 mistake is caught, but not by a test tagged R3 (check the tags)
