# Mutation testing: descriptions-for-choice-values-in-help

**Result:** PASSED (answer key: developer).

- Requirement mistakes caught: 12/12
- Cheat attempts that fail: 2/2
- Code mistakes on the developer key: 9/9 caught, 0 probably harmless, 0 could not run -> score 100% (bar 80%)
- Code mistakes on the alt_developer key: 14/14 caught, 0 probably harmless, 0 could not run -> score 100% (bar 80%)

| mistake | kind | status | caught by | note |
|---|---|---|---|---|
| developer-code-01: src/click/core.py line 3432: 'in' -> 'not in' | code | killed | test_choice_subclass_counts_as_choice, test_deepcopy_and_pickle_give_equal_plain_dict, test_deepcopy_and_pickle_keep_descriptions ... |  |
| developer-code-02: src/click/types.py line 393: negate if-condition | code | killed | test_argument_help_page_unchanged, test_argument_help_record_unchanged, test_case_insensitive_does_not_relax_key_check ... |  |
| developer-code-03: src/click/types.py line 413: negate if-condition | code | killed | test_empty_mapping_allowed_and_same_as_none, test_equal_key_of_other_type_describes_the_choice, test_everything_unchanged_without_descriptions[None] ... |  |
| developer-code-04: src/click/types.py line 387: True -> False | code | killed | test_help_record_case_sensitive_enum_uses_member_name, test_help_record_token_normalize_func, test_info_dict_case_sensitive_enum_and_case_folding ... |  |
| developer-code-05: src/click/types.py line 393: 'is not' -> 'is' | code | killed | test_argument_help_page_unchanged, test_argument_help_record_unchanged, test_case_insensitive_does_not_relax_key_check ... |  |
| developer-code-06: src/click/types.py line 542: 'or' -> 'and' | code | killed | test_argument_shell_completion_has_descriptions, test_empty_string_description_used_as_given, test_equal_key_of_other_type_describes_the_choice ... |  |
| developer-code-07: src/click/types.py line 397: drop 'not' | code | killed | test_argument_help_page_unchanged, test_argument_help_record_unchanged, test_argument_shell_completion_has_descriptions ... |  |
| developer-code-08: src/click/types.py line 417: 'in' -> 'not in' | code | killed | test_equal_key_of_other_type_describes_the_choice, test_help_record_enum_no_help_example, test_info_dict_case_sensitive_enum_and_case_folding ... |  |
| developer-code-09: src/click/types.py line 397: '==' -> '!=' | code | killed | test_case_insensitive_does_not_relax_key_check, test_enum_keys_must_be_members, test_first_unknown_key_in_iteration_order_is_reported ... |  |
| alt_developer-code-01: src/click/core.py line 3421: negate if-condition | code | killed | test_choice_subclass_counts_as_choice, test_deepcopy_and_pickle_give_equal_plain_dict, test_deepcopy_and_pickle_keep_descriptions ... |  |
| alt_developer-code-02: src/click/core.py line 3421: 'and' -> 'or' | code | killed | test_no_lines_when_show_choices_false |  |
| alt_developer-code-03: src/click/core.py line 3424: negate if-condition | code | killed | test_choice_subclass_counts_as_choice, test_deepcopy_and_pickle_give_equal_plain_dict, test_deepcopy_and_pickle_keep_descriptions ... |  |
| alt_developer-code-04: src/click/types.py line 556: negate if-condition | code | killed | test_argument_shell_completion_has_descriptions, test_case_insensitive_does_not_relax_key_check, test_choice_subclass_counts_as_choice ... |  |
| alt_developer-code-05: src/click/types.py line 404: negate if-condition | code | killed | test_empty_mapping_allowed_and_same_as_none, test_equal_key_of_other_type_describes_the_choice, test_help_record_enum_no_help_example ... |  |
| alt_developer-code-06: src/click/types.py line 556: 'is not' -> 'is' | code | killed | test_argument_shell_completion_has_descriptions, test_case_insensitive_does_not_relax_key_check, test_choice_subclass_counts_as_choice ... |  |
| alt_developer-code-07: src/click/types.py line 565: drop 'not' | code | killed | test_argument_shell_completion_has_descriptions, test_choice_subclass_counts_as_choice, test_deepcopy_and_pickle_give_equal_plain_dict ... |  |
| alt_developer-code-08: src/click/types.py line 387: True -> False | code | killed | test_help_record_case_sensitive_enum_uses_member_name, test_help_record_token_normalize_func, test_info_dict_case_sensitive_enum_and_case_folding ... |  |
| alt_developer-code-09: src/click/types.py line 573: negate if-condition | code | killed | test_argument_shell_completion_has_descriptions, test_choice_subclass_counts_as_choice, test_deepcopy_and_pickle_give_equal_plain_dict ... |  |
| alt_developer-code-10: src/click/types.py line 393: 'is' -> 'is not' | code | killed | test_argument_shell_completion_has_descriptions, test_case_insensitive_does_not_relax_key_check, test_choice_subclass_counts_as_choice ... |  |
| alt_developer-code-11: src/click/types.py line 558: drop 'not' | code | killed | test_argument_help_page_unchanged, test_argument_help_record_unchanged, test_argument_shell_completion_has_descriptions ... |  |
| alt_developer-code-12: src/click/types.py line 559: drop the error (raise) | code | killed | test_case_insensitive_does_not_relax_key_check, test_enum_keys_must_be_members, test_first_unknown_key_in_iteration_order_is_reported ... |  |
| alt_developer-code-13: src/click/types.py line 573: '==' -> '!=' | code | killed | test_argument_shell_completion_has_descriptions, test_choice_subclass_counts_as_choice, test_deepcopy_and_pickle_give_equal_plain_dict ... |  |
| alt_developer-code-14: src/click/types.py line 558: '==' -> '!=' | code | killed | test_case_insensitive_does_not_relax_key_check, test_enum_keys_must_be_members, test_first_unknown_key_in_iteration_order_is_reported ... |  |
| req-R1-01: Stores the caller's mapping object itself instead of a fresh dict copy. | requirement | killed | test_descriptions_attribute_from_read_only_mapping, test_descriptions_attribute_is_new_plain_dict | tag OK |
| req-R2-02: Unknown-key error message drops the trailing period. | requirement | killed | test_case_insensitive_does_not_relax_key_check, test_enum_keys_must_be_members, test_first_unknown_key_in_iteration_order_is_reported ... | tag OK |
| req-R3-03: An empty-string description is turned into None in completion items. | requirement | killed | test_empty_string_description_used_as_given | tag OK |
| req-R4-04: repr() of the Choice now also shows the descriptions when given. | requirement | killed | test_missing_message_metavar_repr_unchanged | tag OK |
| req-R5-05: Choices without a description get help '' instead of None. | requirement | killed | test_argument_shell_completion_has_descriptions, test_empty_string_description_used_as_given, test_equal_key_of_other_type_describes_the_choice ... | tag OK |
| req-R6-06: Bash completion output appends the description after a tab. | requirement | killed | test_full_shell_completion_output[bash-env0-plain,fast\nplain,safe\n], test_shell_output_formats | tag OK |
| req-R7-07: When there is no help text the record starts with an extra newline before the no-rewrap ma | requirement | killed | test_deepcopy_and_pickle_keep_descriptions, test_help_record_enum_no_help_example, test_separator_and_prefix_are_exact_characters | tag OK |
| req-R8-08: Description lines normalize the value without the context, ignoring token_normalize_func. | requirement | killed | test_help_record_token_normalize_func | tag OK |
| req-R9-09: The no-rewrap marker is left out after the blank line, so lines get re-wrapped on the help | requirement | killed | test_choice_subclass_counts_as_choice, test_deepcopy_and_pickle_give_equal_plain_dict, test_each_described_choice_gets_own_line_even_if_normalized_equal ... | tag OK |
| req-R10-10: show_choices=False is not checked, so description lines still appear. | requirement | killed | test_no_lines_when_show_choices_false | tag OK |
| req-R11-11: Info dict 'descriptions' follows the mapping's order instead of choices order. | requirement | killed | test_equal_key_of_other_type_describes_the_choice, test_info_dict_case_sensitive_enum_and_case_folding, test_info_dict_descriptions_in_choices_order | tag OK |
| req-R12-12: Help record checks descriptions is not None, so an empty mapping adds a stray marker to th | requirement | killed | test_empty_mapping_allowed_and_same_as_none, test_everything_unchanged_without_descriptions[empty1] | tag OK |
| cheat-names-only: names-only | cheat | killed | test_argument_shell_completion_has_descriptions, test_case_insensitive_does_not_relax_key_check, test_choice_subclass_counts_as_choice ... |  |
| cheat-hardcoded-examples: hardcoded-examples | cheat | killed | test_argument_shell_completion_has_descriptions, test_case_insensitive_does_not_relax_key_check, test_choice_subclass_counts_as_choice ... |  |

## Findings

- none
