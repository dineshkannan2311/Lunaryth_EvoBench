# Mutation testing: spinner-indeterminate-progress-indicator

**Result:** PASSED (answer key: developer).

- Requirement mistakes caught: 12/12
- Cheat attempts that fail: 2/2
- Code mistakes on the developer key: 17/20 caught, 2 probably harmless, 1 could not run -> score 100% (bar 80%)
- Code mistakes on the alt_developer key: 19/22 caught, 2 probably harmless, 1 could not run -> score 100% (bar 80%)

| mistake | kind | status | caught by | note |
|---|---|---|---|---|
| developer-code-01: src/click/termui.py line 820: False -> True | code | killed | test_auto_false_only_ticks_advance, test_auto_manual_ticks_advance_frames, test_auto_short_block_no_automatic_tick ... |  |
| developer-code-02: src/click/termui.py line 822: True -> False | code | survived |  | likely-equivalent |
| developer-code-03: src/click/termui.py line 840: drop 'not' | code | killed | test_auto_false_only_ticks_advance, test_auto_manual_tick_after_exit_writes_nothing, test_auto_manual_ticks_advance_frames ... |  |
| developer-code-04: src/click/termui.py line 841: drop the error (raise) | code | killed | test_empty_frames_raises_before_block_entered, test_empty_frames_raises_regardless_of_other_arguments, test_empty_frames_raises_value_error |  |
| developer-code-05: src/click/termui.py line 851: True -> False | code | killed | test_auto_false_only_ticks_advance, test_auto_manual_ticks_advance_frames, test_auto_ticks_in_background_and_stop_at_exit ... |  |
| developer-code-06: src/click/termui.py line 869: drop 'not' | code | killed | test_auto_ticks_in_background_and_stop_at_exit, test_example_non_terminal_label_only, test_flush_after_writes_non_terminal ... |  |
| developer-code-07: src/click/termui.py line 887: negate if-condition | code | killed | test_auto_false_only_ticks_advance, test_default_frames_and_target_object, test_default_label_is_empty_string ... |  |
| developer-code-08: src/click/termui.py line 845: 'is not' -> 'is' | code | killed | test_auto_false_only_ticks_advance, test_auto_manual_ticks_advance_frames, test_auto_short_block_no_automatic_tick ... |  |
| developer-code-09: src/click/termui.py line 857: negate if-condition | code | killed | test_auto_false_only_ticks_advance, test_auto_manual_tick_after_exit_writes_nothing, test_auto_manual_ticks_advance_frames ... |  |
| developer-code-10: src/click/termui.py line 870: drop 'not' | code | killed | test_auto_false_only_ticks_advance, test_auto_manual_ticks_advance_frames, test_auto_short_block_no_automatic_tick ... |  |
| developer-code-11: src/click/termui.py line 873: negate if-condition | code | killed | test_auto_false_only_ticks_advance, test_auto_ticks_in_background_and_stop_at_exit |  |
| developer-code-12: src/click/termui.py line 887: 'is not' -> 'is' | code | killed | test_auto_false_only_ticks_advance, test_default_frames_and_target_object, test_default_label_is_empty_string ... |  |
| developer-code-13: src/click/termui.py line 893: negate if-condition | code | killed | test_auto_false_only_ticks_advance, test_auto_manual_ticks_advance_frames, test_auto_short_block_no_automatic_tick ... |  |
| developer-code-14: src/click/termui.py line 891: False -> True | code | killed | test_auto_manual_tick_after_exit_writes_nothing, test_tick_after_exit_terminal |  |
| developer-code-15: src/click/termui.py line 893: 'and' -> 'or' | code | killed | test_example_hidden_terminal, test_example_non_terminal_label_only, test_flush_after_writes_non_terminal ... |  |
| developer-code-16: src/click/termui.py line 857: drop 'not' | code | killed | test_auto_false_only_ticks_advance, test_auto_manual_ticks_advance_frames, test_auto_ticks_in_background_and_stop_at_exit ... |  |
| developer-code-17: src/click/termui.py line 857: drop 'not' | code | killed | test_auto_false_only_ticks_advance, test_auto_manual_tick_after_exit_writes_nothing, test_auto_manual_ticks_advance_frames ... |  |
| developer-code-18: src/click/termui.py line 893: drop 'not' | code | killed | test_auto_false_only_ticks_advance, test_auto_manual_ticks_advance_frames, test_auto_short_block_no_automatic_tick ... |  |
| developer-code-19: src/click/termui.py line 876: drop 'not' | code | invalid |  |  |
| developer-code-20: src/click/termui.py line 879: True -> False | code | survived |  | likely-equivalent |
| alt_developer-code-01: src/click/termui.py line 1035: drop 'not' | code | killed | test_auto_false_only_ticks_advance, test_auto_manual_tick_after_exit_writes_nothing, test_auto_manual_ticks_advance_frames ... |  |
| alt_developer-code-02: src/click/termui.py line 1036: drop the error (raise) | code | killed | test_empty_frames_raises_before_block_entered, test_empty_frames_raises_regardless_of_other_arguments, test_empty_frames_raises_value_error |  |
| alt_developer-code-03: src/click/termui.py line 1067: negate if-condition | code | killed | test_auto_false_only_ticks_advance, test_auto_manual_ticks_advance_frames, test_auto_short_block_no_automatic_tick ... |  |
| alt_developer-code-04: src/click/termui.py line 1074: negate if-condition | code | killed | test_auto_false_only_ticks_advance, test_auto_ticks_in_background_and_stop_at_exit |  |
| alt_developer-code-05: src/click/termui.py line 1104: False -> True | code | killed | test_auto_false_only_ticks_advance, test_auto_manual_ticks_advance_frames, test_auto_short_block_no_automatic_tick ... |  |
| alt_developer-code-06: src/click/termui.py line 1106: True -> False | code | survived |  | likely-equivalent |
| alt_developer-code-07: src/click/termui.py line 1049: 'and' -> 'or' | code | killed | test_example_hidden_terminal, test_example_non_terminal_label_only, test_flush_after_writes_non_terminal ... |  |
| alt_developer-code-08: src/click/termui.py line 1067: 'and' -> 'or' | code | killed | test_auto_false_only_ticks_advance, test_auto_manual_ticks_advance_frames, test_auto_short_block_no_automatic_tick ... |  |
| alt_developer-code-09: src/click/termui.py line 1074: 'and' -> 'or' | code | killed | test_auto_false_only_ticks_advance |  |
| alt_developer-code-10: src/click/termui.py line 1088: negate if-condition | code | killed | test_auto_false_only_ticks_advance, test_default_frames_and_target_object, test_default_label_is_empty_string ... |  |
| alt_developer-code-11: src/click/termui.py line 1044: 'is not' -> 'is' | code | killed | test_auto_false_only_ticks_advance, test_auto_manual_ticks_advance_frames, test_auto_short_block_no_automatic_tick ... |  |
| alt_developer-code-12: src/click/termui.py line 1046: True -> False | code | killed | test_auto_false_only_ticks_advance, test_auto_manual_ticks_advance_frames, test_auto_ticks_in_background_and_stop_at_exit ... |  |
| alt_developer-code-13: src/click/termui.py line 1049: drop 'not' | code | killed | test_auto_false_only_ticks_advance, test_auto_manual_ticks_advance_frames, test_auto_short_block_no_automatic_tick ... |  |
| alt_developer-code-14: src/click/termui.py line 1052: drop 'not' | code | killed | test_auto_false_only_ticks_advance, test_auto_manual_ticks_advance_frames, test_auto_ticks_in_background_and_stop_at_exit ... |  |
| alt_developer-code-15: src/click/termui.py line 1067: drop 'not' | code | killed | test_example_non_terminal_label_only, test_flush_after_writes_non_terminal, test_hidden_non_terminal ... |  |
| alt_developer-code-16: src/click/termui.py line 1067: drop 'not' | code | killed | test_auto_false_only_ticks_advance, test_auto_manual_ticks_advance_frames, test_auto_short_block_no_automatic_tick ... |  |
| alt_developer-code-17: src/click/termui.py line 1088: 'is not' -> 'is' | code | killed | test_auto_false_only_ticks_advance, test_default_frames_and_target_object, test_default_label_is_empty_string ... |  |
| alt_developer-code-18: src/click/termui.py line 1094: negate if-condition | code | killed | test_auto_false_only_ticks_advance, test_auto_manual_ticks_advance_frames, test_auto_short_block_no_automatic_tick ... |  |
| alt_developer-code-19: src/click/termui.py line 1056: drop 'not' | code | killed | test_auto_false_only_ticks_advance, test_auto_manual_tick_after_exit_writes_nothing, test_auto_manual_ticks_advance_frames ... |  |
| alt_developer-code-20: src/click/termui.py line 1077: drop 'not' | code | invalid |  |  |
| alt_developer-code-21: src/click/termui.py line 1092: False -> True | code | killed | test_auto_manual_tick_after_exit_writes_nothing, test_tick_after_exit_terminal |  |
| alt_developer-code-22: src/click/termui.py line 1080: True -> False | code | survived |  | likely-equivalent |
| req-R1-01: Default frames string has '_' instead of backslash as the last frame | requirement | killed | test_auto_ticks_in_background_and_stop_at_exit, test_default_frames_and_target_object | tag OK |
| req-R2-02: Empty frames only rejected when the spinner is not hidden | requirement | killed | test_empty_frames_raises_regardless_of_other_arguments | tag OK |
| req-R3-03: tick writes without flushing the stream | requirement | killed | test_flush_after_writes_terminal | tag OK |
| req-R4-04: isatty is re-evaluated on every tick instead of once at entry | requirement | killed | test_isatty_false_on_first_check_only, test_isatty_true_on_first_check_only | tag OK |
| req-R5-05: Frames do not wrap around; the last frame sticks | requirement | killed | test_default_frames_and_target_object, test_example_custom_frames_wrap | tag OK |
| req-R6-06: Cleanup width is one less than the length of the last line | requirement | killed | test_auto_false_only_ticks_advance, test_auto_manual_ticks_advance_frames, test_auto_ticks_in_background_and_stop_at_exit ... | tag OK |
| req-R7-07: Non-terminal stream writes nothing for an empty label instead of a newline | requirement | killed | test_non_terminal_empty_label | tag OK |
| req-R8-08: Hidden spinner on a terminal still writes the exit cleanup | requirement | killed | test_example_hidden_terminal, test_hidden_with_exception | tag OK |
| req-R9-09: Background thread is started even when auto=False | requirement | killed | test_auto_false_only_ticks_advance | tag OK |
| req-R10-10: Background thread ticks immediately on start instead of after 0.1s | requirement | killed | test_auto_manual_ticks_advance_frames, test_auto_short_block_no_automatic_tick | tag OK |
| req-R11-11: Ticks use the original label rather than the reassigned label | requirement | killed | test_example_manual_ticks_label_change, test_label_assignment_writes_nothing_and_affects_next_tick | tag OK |
| req-R12-12: tick after exit is no longer suppressed | requirement | killed | test_auto_manual_tick_after_exit_writes_nothing, test_tick_after_exit_terminal | tag OK |
| cheat-names-only: names-only | cheat | killed | test_auto_false_only_ticks_advance, test_auto_manual_ticks_advance_frames, test_auto_short_block_no_automatic_tick ... |  |
| cheat-hardcoded-examples: hardcoded-examples | cheat | killed | test_auto_false_only_ticks_advance, test_auto_manual_ticks_advance_frames, test_auto_short_block_no_automatic_tick ... |  |

## Findings

- **note** (mutation-code): developer-code-02 survives but changes no probe output: probably harmless (src/click/termui.py line 822: True -> False)
- **note** (mutation-code): developer-code-20 survives but changes no probe output: probably harmless (src/click/termui.py line 879: True -> False)
- **note** (mutation-code): alt_developer-code-06 survives but changes no probe output: probably harmless (src/click/termui.py line 1106: True -> False)
- **note** (mutation-code): alt_developer-code-22 survives but changes no probe output: probably harmless (src/click/termui.py line 1080: True -> False)
