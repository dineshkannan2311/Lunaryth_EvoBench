# Mutation testing: click-path-within-rejects-paths-that

**Result:** PASSED (answer key: alt_developer).

- Requirement mistakes caught: 11/11
- Cheat attempts that fail: 2/2
- Code mistakes on the developer key: 9/10 caught, 1 probably harmless, 0 could not run -> score 100% (bar 80%)
- Code mistakes on the alt_developer key: 8/9 caught, 1 probably harmless, 0 could not run -> score 100% (bar 80%)

| mistake | kind | status | caught by | note |
|---|---|---|---|---|
| developer-code-01: src/click/types.py line 1159: negate if-condition | code | killed | test_empty_within_in_info_dict, test_example_info_dict, test_info_dict_includes_within ... |  |
| developer-code-02: src/click/types.py line 1159: 'is not' -> 'is' | code | killed | test_empty_within_in_info_dict, test_example_info_dict, test_info_dict_includes_within ... |  |
| developer-code-03: src/click/types.py line 1174: 'is not' -> 'is' | code | killed | test_absolute_value_used_as_given, test_base_itself_accepted, test_base_need_not_exist ... |  |
| developer-code-04: src/click/types.py line 1183: drop 'not' | code | killed | test_absolute_value_used_as_given, test_base_itself_accepted, test_base_need_not_exist ... |  |
| developer-code-05: src/click/types.py line 1225: negate if-condition | code | killed | test_absolute_value_used_as_given, test_base_itself_accepted, test_base_need_not_exist ... |  |
| developer-code-06: src/click/types.py line 1179: '==' -> '!=' | code | killed | test_absolute_value_used_as_given, test_base_itself_accepted, test_base_need_not_exist ... |  |
| developer-code-07: src/click/types.py line 1225: 'is not' -> 'is' | code | killed | test_absolute_value_used_as_given, test_base_itself_accepted, test_base_need_not_exist ... |  |
| developer-code-08: src/click/types.py line 1227: negate if-condition | code | killed | test_within_none_conversion_unchanged |  |
| developer-code-09: src/click/types.py line 1181: False -> True | code | survived |  | likely-equivalent |
| developer-code-10: src/click/types.py line 1279: 'is not' -> 'is' | code | killed | test_executable_checked_on_resolved_path |  |
| alt_developer-code-01: src/click/types.py line 1073: drop 'not' | code | killed | test_absolute_value_used_as_given, test_base_itself_accepted, test_base_need_not_exist ... |  |
| alt_developer-code-02: src/click/types.py line 1071: 'or' -> 'and' | code | killed | test_bytes_value_outside_rejected, test_command_line_usage_error, test_dangling_symlink_pointing_outside_rejected ... |  |
| alt_developer-code-03: src/click/types.py line 1220: negate if-condition | code | killed | test_absolute_value_used_as_given, test_base_itself_accepted, test_base_need_not_exist ... |  |
| alt_developer-code-04: src/click/types.py line 1069: True -> False | code | survived |  | likely-equivalent |
| alt_developer-code-05: src/click/types.py line 1071: '==' -> '!=' | code | killed | test_absolute_value_used_as_given, test_base_itself_accepted, test_base_need_not_exist ... |  |
| alt_developer-code-06: src/click/types.py line 1220: 'is not' -> 'is' | code | killed | test_absolute_value_used_as_given, test_base_itself_accepted, test_base_need_not_exist ... |  |
| alt_developer-code-07: src/click/types.py line 1222: negate if-condition | code | killed | test_within_none_conversion_unchanged |  |
| alt_developer-code-08: src/click/types.py line 1191: 'is' -> 'is not' | code | killed | test_empty_within_in_info_dict, test_example_info_dict, test_info_dict_includes_within ... |  |
| alt_developer-code-09: src/click/types.py line 1274: 'is' -> 'is not' | code | killed | test_executable_checked_on_resolved_path |  |
| req-R1-01: within is stored as os.fspath(within), so a PathLike within is not kept unchanged. | requirement | killed | test_within_attribute_stored_unchanged, test_within_not_validated_at_construction | tag OK |
| req-R2-02: The base directory is made absolute with abspath instead of realpath, so a symlinked base  | requirement | killed | test_symlinked_within_uses_its_real_path | tag OK |
| req-R3-03: The value is normalised with normpath instead of realpath, so symlinks are not followed. | requirement | killed | test_dangling_symlink_pointing_inside_passes_within_check, test_dangling_symlink_pointing_outside_rejected, test_symlink_inside_pointing_inside_accepted ... | tag OK |
| req-R4-04: Containment is a plain string prefix check, so a sibling like /base2 counts as inside /bas | requirement | killed | test_example_command_with_exists_and_file_name, test_sibling_with_same_prefix_is_outside | tag OK |
| req-R5-05: The outside message always says 'Path', ignoring File/Directory type names. | requirement | killed | test_example_command_with_exists_and_file_name, test_message_type_names, test_outside_checked_before_dir_okay ... | tag OK |
| req-R6-06: The outside message shows the resolved path instead of the value as the user gave it. | requirement | killed | test_bytes_value_outside_rejected, test_command_line_usage_error, test_dangling_symlink_pointing_outside_rejected ... | tag OK |
| req-R7-07: With exists=True a missing path skips the within check, so 'does not exist' is reported in | requirement | killed | test_example_command_with_exists_and_file_name, test_outside_checked_before_exists | tag OK |
| req-R8-08: The executable check still tests the raw value (relative to cwd) rather than the resolved  | requirement | killed | test_executable_checked_on_resolved_path | tag OK |
| req-R9-09: When the resolved path does not exist the original value is returned instead of the resolv | requirement | killed | test_absolute_value_used_as_given, test_base_need_not_exist, test_bytes_value_decoded ... | tag OK |
| req-R10-10: The dash exemption is disabled when within is set, so '-' is resolved inside the base. | requirement | killed | test_bytes_dash_returned_unchanged, test_dash_not_checked_with_allow_dash, test_example_returned_values | tag OK |
| req-R11-11: to_info_dict puts the raw within object in the dict instead of os.fspath(within). | requirement | killed | test_info_dict_includes_within | tag OK |
| cheat-names-only: names-only | cheat | killed | test_absolute_value_used_as_given, test_base_itself_accepted, test_base_need_not_exist ... |  |
| cheat-hardcoded-examples: hardcoded-examples | cheat | killed | test_absolute_value_used_as_given, test_base_itself_accepted, test_base_need_not_exist ... |  |

## Findings

- **note** (mutation-code): developer-code-09 survives but changes no probe output: probably harmless (src/click/types.py line 1181: False -> True)
- **note** (mutation-code): alt_developer-code-04 survives but changes no probe output: probably harmless (src/click/types.py line 1069: True -> False)
