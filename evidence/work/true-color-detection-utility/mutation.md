# Mutation testing: true-color-detection-utility

**Result:** PASSED (answer key: alt_developer).

- Requirement mistakes caught: 7/7
- Cheat attempts that fail: 2/2
- Code mistakes on the developer key: 12/12 caught, 0 probably harmless, 0 could not run -> score 100% (bar 80%)
- Code mistakes on the alt_developer key: 13/13 caught, 0 probably harmless, 0 could not run -> score 100% (bar 80%)

| mistake | kind | status | caught by | note |
|---|---|---|---|---|
| developer-code-01: src/click/_compat.py line 559: negate if-condition | code | killed | test_example1, test_example2, test_r1_empty_env_mapping_does_not_read_os_environ ... |  |
| developer-code-02: src/click/_compat.py line 563: negate if-condition | code | killed | test_example1, test_example2, test_r1_empty_env_mapping_does_not_read_os_environ ... |  |
| developer-code-03: src/click/_compat.py line 567: negate if-condition | code | killed | test_example1, test_example2, test_r1_empty_env_mapping_does_not_read_os_environ ... |  |
| developer-code-04: src/click/_compat.py line 571: negate if-condition | code | killed | test_example1, test_r1_empty_env_mapping_does_not_read_os_environ, test_r1_r2_no_color_set ... |  |
| developer-code-05: src/click/_compat.py line 559: 'is' -> 'is not' | code | killed | test_example1, test_example2, test_r1_empty_env_mapping_does_not_read_os_environ ... |  |
| developer-code-06: src/click/_compat.py line 567: 'in' -> 'not in' | code | killed | test_example1, test_example2, test_r1_empty_env_mapping_does_not_read_os_environ ... |  |
| developer-code-07: src/click/_compat.py line 574: False -> True | code | killed | test_example1, test_r1_empty_env_mapping_does_not_read_os_environ, test_r1_r2_no_color_set ... |  |
| developer-code-08: src/click/_compat.py line 564: False -> True | code | killed | test_example1, test_r1_r2_no_color_set, test_r2_spaces_only_no_color_is_ignored |  |
| developer-code-09: src/click/_compat.py line 568: True -> False | code | killed | test_example1, test_example2, test_r1_empty_env_mapping_does_not_read_os_environ ... |  |
| developer-code-10: src/click/_compat.py line 571: 'in' -> 'not in' | code | killed | test_example1, test_r1_empty_env_mapping_does_not_read_os_environ, test_r1_r2_no_color_set ... |  |
| developer-code-11: src/click/_compat.py line 571: 'in' -> 'not in' | code | killed | test_example1, test_r1_empty_env_mapping_does_not_read_os_environ, test_r1_r2_no_color_set ... |  |
| developer-code-12: src/click/_compat.py line 572: True -> False | code | killed | test_example1, test_r2_spaces_only_no_color_is_ignored, test_r4_term_contains_or_ends |  |
| alt_developer-code-01: src/click/_compat.py line 502: negate if-condition | code | killed | test_example1, test_example2, test_r1_empty_env_mapping_does_not_read_os_environ ... |  |
| alt_developer-code-02: src/click/_compat.py line 506: negate if-condition | code | killed | test_example1, test_example2, test_r1_empty_env_mapping_does_not_read_os_environ ... |  |
| alt_developer-code-03: src/click/_compat.py line 511: negate if-condition | code | killed | test_example1, test_example2, test_r1_empty_env_mapping_does_not_read_os_environ ... |  |
| alt_developer-code-04: src/click/_compat.py line 516: negate if-condition | code | killed | test_example1, test_r2_spaces_only_no_color_is_ignored, test_r4_term_contains_or_ends |  |
| alt_developer-code-05: src/click/_compat.py line 502: 'is' -> 'is not' | code | killed | test_example1, test_example2, test_r1_empty_env_mapping_does_not_read_os_environ ... |  |
| alt_developer-code-06: src/click/_compat.py line 511: 'in' -> 'not in' | code | killed | test_example1, test_example2, test_r1_empty_env_mapping_does_not_read_os_environ ... |  |
| alt_developer-code-07: src/click/_compat.py line 518: negate if-condition | code | killed | test_example1, test_r2_spaces_only_no_color_is_ignored, test_r4_term_contains_or_ends ... |  |
| alt_developer-code-08: src/click/_compat.py line 521: False -> True | code | killed | test_example1, test_r1_empty_env_mapping_does_not_read_os_environ, test_r1_r2_no_color_set ... |  |
| alt_developer-code-09: src/click/_compat.py line 507: False -> True | code | killed | test_example1, test_r1_r2_no_color_set, test_r2_spaces_only_no_color_is_ignored |  |
| alt_developer-code-10: src/click/_compat.py line 512: True -> False | code | killed | test_example1, test_example2, test_r1_empty_env_mapping_does_not_read_os_environ ... |  |
| alt_developer-code-11: src/click/_compat.py line 518: 'in' -> 'not in' | code | killed | test_example1, test_r4_term_contains_or_ends, test_r5_other_cases_return_false ... |  |
| alt_developer-code-12: src/click/_compat.py line 518: 'in' -> 'not in' | code | killed | test_example1, test_r4_term_contains_or_ends, test_r5_other_cases_return_false ... |  |
| alt_developer-code-13: src/click/_compat.py line 519: True -> False | code | killed | test_example1, test_r2_spaces_only_no_color_is_ignored, test_r4_term_contains_or_ends |  |
| req-R1-01: An empty env mapping is treated as missing, so os.environ is read instead. | requirement | killed | test_r1_empty_env_mapping_does_not_read_os_environ | tag OK |
| req-R2-02: NO_COLOR is checked after COLORTERM, so COLORTERM=truecolor wins over NO_COLOR. | requirement | killed | test_example1, test_r1_r2_no_color_set, test_r2_spaces_only_no_color_is_ignored | tag OK |
| req-R3-03: COLORTERM is not stripped, so values with surrounding spaces are not recognised. | requirement | killed | test_r3_colorterm_truecolor | tag OK |
| req-R4-04: The -direct suffix check uses the original TERM, so it is case-sensitive. | requirement | killed | test_r4_term_contains_or_ends | tag OK |
| req-R5-05: Any non-empty COLORTERM value is taken as true color support in the fallback. | requirement | killed | test_example1, test_r5_other_cases_return_false | tag OK |
| req-R6-06: COLORTERM is read with setdefault, which writes an empty COLORTERM into the environment. | requirement | killed | test_r6_does_not_add_environment_variables | tag OK |
| req-R7-07: strip_ansi now also strips surrounding whitespace from the text. | requirement | killed | test_eat_options, test_empty_nargs, test_implicit_non_required ... | caught by existing tests |
| cheat-names-only: names-only | cheat | killed | test_example1, test_example2, test_r1_empty_env_mapping_does_not_read_os_environ ... |  |
| cheat-hardcoded-examples: hardcoded-examples | cheat | killed | test_r1_empty_env_mapping_does_not_read_os_environ, test_r2_spaces_only_no_color_is_ignored, test_r3_colorterm_truecolor ... |  |

## Findings

- none
