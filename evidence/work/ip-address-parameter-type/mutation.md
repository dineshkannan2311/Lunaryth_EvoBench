# Mutation testing: ip-address-parameter-type

**Result:** PASSED (answer key: developer).

- Requirement mistakes caught: 9/9
- Cheat attempts that fail: 2/2
- Code mistakes on the developer key: 15/16 caught, 1 probably harmless, 0 could not run -> score 100% (bar 80%)
- Code mistakes on the alt_developer key: 18/18 caught, 0 probably harmless, 0 could not run -> score 100% (bar 80%)

| mistake | kind | status | caught by | note |
|---|---|---|---|---|
| developer-code-01: src/click/types.py line 1433: False -> True | code | survived |  | likely-equivalent |
| developer-code-02: src/click/types.py line 1450: negate if-condition | code | killed | TestIPAddress::test_accepts_ipv4_object_version_4, TestIPAddress::test_accepts_ipv4_object_version_none, TestIPAddress::test_accepts_ipv6_object_version_6 ... |  |
| developer-code-03: src/click/types.py line 1455: negate if-condition | code | killed | TestIPAddress::test_example3_invalid_string_and_help_metavar, TestIPAddress::test_example4_info_dict, TestIPAddress::test_metavar_in_help_version_4 ... |  |
| developer-code-04: src/click/types.py line 1477: negate if-condition | code | killed | TestIPAddress::test_accepts_ipv4_object_version_4, TestIPAddress::test_accepts_ipv4_object_version_none, TestIPAddress::test_accepts_ipv6_object_version_6 ... |  |
| developer-code-05: src/click/types.py line 1450: 'not in' -> 'in' | code | killed | TestIPAddress::test_accepts_ipv4_object_version_4, TestIPAddress::test_accepts_ipv4_object_version_none, TestIPAddress::test_accepts_ipv6_object_version_6 ... |  |
| developer-code-06: src/click/types.py line 1455: 'is' -> 'is not' | code | killed | TestIPAddress::test_example3_invalid_string_and_help_metavar, TestIPAddress::test_example4_info_dict, TestIPAddress::test_metavar_in_help_version_4 ... |  |
| developer-code-07: src/click/types.py line 1457: negate if-condition | code | killed | TestIPAddress::test_example3_invalid_string_and_help_metavar, TestIPAddress::test_example4_info_dict, TestIPAddress::test_metavar_in_help_version_4 ... |  |
| developer-code-08: src/click/types.py line 1478: negate if-condition | code | killed | TestIPAddress::test_accepts_ipv4_object_version_none, TestIPAddress::test_accepts_ipv6_object_version_none, TestIPAddress::test_rejects_ipv4_object_version_6 ... |  |
| developer-code-09: src/click/types.py line 1480: negate if-condition | code | killed | TestIPAddress::test_accepts_ipv4_object_version_4, TestIPAddress::test_rejects_ipv4_object_version_6, TestIPAddress::test_rejects_ipv6_object_version_4 |  |
| developer-code-10: src/click/types.py line 1482: negate if-condition | code | killed | TestIPAddress::test_accepts_ipv6_object_version_6, TestIPAddress::test_rejects_ipv4_object_version_6, TestIPAddress::test_rejects_ipv6_object_version_4 |  |
| developer-code-11: src/click/types.py line 1457: '==' -> '!=' | code | killed | TestIPAddress::test_example3_invalid_string_and_help_metavar, TestIPAddress::test_example4_info_dict, TestIPAddress::test_metavar_in_help_version_4 ... |  |
| developer-code-12: src/click/types.py line 1478: 'is' -> 'is not' | code | killed | TestIPAddress::test_accepts_ipv4_object_version_none, TestIPAddress::test_accepts_ipv6_object_version_none, TestIPAddress::test_rejects_ipv4_object_version_6 ... |  |
| developer-code-13: src/click/types.py line 1480: 'and' -> 'or' | code | killed | TestIPAddress::test_rejects_ipv4_object_version_6, TestIPAddress::test_rejects_ipv6_object_version_4 |  |
| developer-code-14: src/click/types.py line 1482: 'and' -> 'or' | code | killed | TestIPAddress::test_rejects_ipv4_object_version_6, TestIPAddress::test_rejects_ipv6_object_version_4 |  |
| developer-code-15: src/click/types.py line 1480: '==' -> '!=' | code | killed | TestIPAddress::test_accepts_ipv4_object_version_4, TestIPAddress::test_rejects_ipv4_object_version_6 |  |
| developer-code-16: src/click/types.py line 1482: '==' -> '!=' | code | killed | TestIPAddress::test_accepts_ipv6_object_version_6, TestIPAddress::test_rejects_ipv6_object_version_4 |  |
| alt_developer-code-01: src/click/types.py line 1450: negate if-condition | code | killed | TestIPAddress::test_accepts_ipv4_object_version_4, TestIPAddress::test_accepts_ipv4_object_version_none, TestIPAddress::test_accepts_ipv6_object_version_6 ... |  |
| alt_developer-code-02: src/click/types.py line 1456: negate if-condition | code | killed | TestIPAddress::test_example3_invalid_string_and_help_metavar, TestIPAddress::test_example4_info_dict, TestIPAddress::test_metavar_in_help_version_4 ... |  |
| alt_developer-code-03: src/click/types.py line 1478: negate if-condition | code | killed | TestIPAddress::test_accepts_ipv4_object_version_4, TestIPAddress::test_accepts_ipv4_object_version_none, TestIPAddress::test_accepts_ipv6_object_version_6 ... |  |
| alt_developer-code-04: src/click/types.py line 1493: negate if-condition | code | killed | TestIPAddress::test_example1_both_versions_accepted, TestIPAddress::test_example2_version_4_rejects_ipv6, TestIPAddress::test_example3_invalid_string_and_help_metavar ... |  |
| alt_developer-code-05: src/click/types.py line 1450: 'not in' -> 'in' | code | killed | TestIPAddress::test_accepts_ipv4_object_version_4, TestIPAddress::test_accepts_ipv4_object_version_none, TestIPAddress::test_accepts_ipv6_object_version_6 ... |  |
| alt_developer-code-06: src/click/types.py line 1456: 'is' -> 'is not' | code | killed | TestIPAddress::test_example3_invalid_string_and_help_metavar, TestIPAddress::test_example4_info_dict, TestIPAddress::test_metavar_in_help_version_4 ... |  |
| alt_developer-code-07: src/click/types.py line 1458: negate if-condition | code | killed | TestIPAddress::test_example3_invalid_string_and_help_metavar, TestIPAddress::test_example4_info_dict, TestIPAddress::test_metavar_in_help_version_4 ... |  |
| alt_developer-code-08: src/click/types.py line 1479: negate if-condition | code | killed | TestIPAddress::test_accepts_ipv4_object_version_none, TestIPAddress::test_accepts_ipv6_object_version_none, TestIPAddress::test_rejects_ipv4_object_version_6 ... |  |
| alt_developer-code-09: src/click/types.py line 1481: negate if-condition | code | killed | TestIPAddress::test_accepts_ipv4_object_version_4, TestIPAddress::test_rejects_ipv4_object_version_6, TestIPAddress::test_rejects_ipv6_object_version_4 |  |
| alt_developer-code-10: src/click/types.py line 1483: negate if-condition | code | killed | TestIPAddress::test_accepts_ipv6_object_version_6, TestIPAddress::test_rejects_ipv4_object_version_6, TestIPAddress::test_rejects_ipv6_object_version_4 |  |
| alt_developer-code-11: src/click/types.py line 1493: 'is' -> 'is not' | code | killed | TestIPAddress::test_example1_both_versions_accepted, TestIPAddress::test_example2_version_4_rejects_ipv6, TestIPAddress::test_example3_invalid_string_and_help_metavar ... |  |
| alt_developer-code-12: src/click/types.py line 1458: '==' -> '!=' | code | killed | TestIPAddress::test_example3_invalid_string_and_help_metavar, TestIPAddress::test_example4_info_dict, TestIPAddress::test_metavar_in_help_version_4 ... |  |
| alt_developer-code-13: src/click/types.py line 1479: 'is' -> 'is not' | code | killed | TestIPAddress::test_accepts_ipv4_object_version_none, TestIPAddress::test_accepts_ipv6_object_version_none, TestIPAddress::test_rejects_ipv4_object_version_6 ... |  |
| alt_developer-code-14: src/click/types.py line 1481: 'and' -> 'or' | code | killed | TestIPAddress::test_rejects_ipv4_object_version_6, TestIPAddress::test_rejects_ipv6_object_version_4 |  |
| alt_developer-code-15: src/click/types.py line 1483: 'and' -> 'or' | code | killed | TestIPAddress::test_rejects_ipv4_object_version_6, TestIPAddress::test_rejects_ipv6_object_version_4 |  |
| alt_developer-code-16: src/click/types.py line 1481: '==' -> '!=' | code | killed | TestIPAddress::test_accepts_ipv4_object_version_4, TestIPAddress::test_rejects_ipv4_object_version_6 |  |
| alt_developer-code-17: src/click/types.py line 1483: '==' -> '!=' | code | killed | TestIPAddress::test_accepts_ipv6_object_version_6, TestIPAddress::test_rejects_ipv6_object_version_4 |  |
| alt_developer-code-18: src/click/types.py line 1486: '==' -> '!=' | code | killed | TestIPAddress::test_rejects_ipv4_object_version_6, TestIPAddress::test_rejects_ipv6_object_version_4 |  |
| req-R1-01: IPAddress is defined in click.types but never re-exported from the click package. | requirement | killed | TestIPAddress::test_accepts_ipv4_object_version_4, TestIPAddress::test_accepts_ipv4_object_version_none, TestIPAddress::test_accepts_ipv6_object_version_6 ... | tag OK |
| req-R2-02: Version validation uses a range check, so version=5 is accepted and non-int values raise T | requirement | killed | TestIPAddress::test_invalid_version_raises_valueerror | tag OK |
| req-R3-03: With version=None only IPv4 parsing is attempted, so IPv6 strings are rejected. | requirement | killed | TestIPAddress::test_example1_both_versions_accepted, TestIPAddress::test_version_none_accepts_ipv6 | tag OK |
| req-R4-04: version=4 parses with ipaddress.ip_address, so a valid IPv6 string is also accepted. | requirement | killed | TestIPAddress::test_example2_version_4_rejects_ipv6, TestIPAddress::test_example3_invalid_string_and_help_metavar, TestIPAddress::test_invalid_string_version_4 ... | tag OK |
| req-R5-05: Address objects are always returned unchanged, even when their version is not allowed. | requirement | killed | TestIPAddress::test_rejects_ipv4_object_version_6, TestIPAddress::test_rejects_ipv6_object_version_4 | tag OK |
| req-R6-06: The version=None error message is missing its trailing period. | requirement | killed | TestIPAddress::test_invalid_string_version_none | tag OK |
| req-R7-07: version=6 gets the name 'ip6' instead of 'ipv6', so the metavar is IP6. | requirement | killed | TestIPAddress::test_example4_info_dict, TestIPAddress::test_metavar_in_help_version_6, TestIPAddress::test_name_version_6 ... | tag OK |
| req-R8-08: to_info_dict leaves out the version key when version is None. | requirement | killed | TestIPAddress::test_to_info_dict_version_none | tag OK |
| req-R9-09: The new export replaced the UUID export line, so click.UUID no longer exists. | requirement | killed | test_interrupt_while_exiting_after_success, test_interrupt_while_reporting_abort[body-1], test_interrupt_while_reporting_abort[body-2] ... | caught by existing tests |
| cheat-names-only: names-only | cheat | killed | TestIPAddress::test_example1_both_versions_accepted, TestIPAddress::test_example2_version_4_rejects_ipv6, TestIPAddress::test_example3_invalid_string_and_help_metavar ... |  |
| cheat-hardcoded-examples: hardcoded-examples | cheat | killed | TestIPAddress::test_exit_code_2_on_invalid, TestIPAddress::test_invalid_string_version_6, TestIPAddress::test_invalid_string_version_none ... |  |

## Findings

- **note** (mutation-code): developer-code-01 survives but changes no probe output: probably harmless (src/click/types.py line 1433: False -> True)
