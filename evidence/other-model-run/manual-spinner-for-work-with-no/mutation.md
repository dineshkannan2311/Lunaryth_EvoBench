# Mutation testing: manual-spinner-for-work-with-no

**Result:** PASSED (answer key: alt_developer).

- Requirement mistakes caught: 13/13
- Cheat attempts that fail: 2/2
- Code mistakes on the developer key: 10/10 caught, 0 probably harmless, 0 could not run -> score 100% (bar 80%)
- Code mistakes on the alt_developer key: 10/10 caught, 0 probably harmless, 0 could not run -> score 100% (bar 80%)

| mistake | kind | status | caught by | note |
|---|---|---|---|---|
| developer-code-01: src/click/termui.py line 615: drop 'not' | code | killed | test_active_reentry_preserves_context[False], test_active_reentry_preserves_context[True], test_advance_failure_consumes_frame[flush] ... |  |
| developer-code-02: src/click/termui.py line 616: drop the error (raise) | code | killed | test_invalid_label_at_entry |  |
| developer-code-03: src/click/termui.py line 630: True -> False | code | killed | test_active_reentry_preserves_context[False], test_active_reentry_preserves_context[True], test_advance_failure_consumes_frame[flush] ... |  |
| developer-code-04: src/click/termui.py line 638: negate if-condition | code | killed | test_active_reentry_preserves_context[False], test_active_reentry_preserves_context[True], test_advance_failure_consumes_frame[flush] ... |  |
| developer-code-05: src/click/termui.py line 647: negate if-condition | code | killed | test_active_reentry_preserves_context[False], test_active_reentry_preserves_context[True], test_advance_failure_consumes_frame[flush] ... |  |
| developer-code-06: src/click/termui.py line 618: 'is' -> 'is not' | code | killed | test_active_reentry_preserves_context[False], test_active_reentry_preserves_context[True], test_advance_failure_consumes_frame[flush] ... |  |
| developer-code-07: src/click/termui.py line 635: drop 'not' | code | killed | test_active_reentry_preserves_context[False], test_active_reentry_preserves_context[True], test_advance_failure_consumes_frame[flush] ... |  |
| developer-code-08: src/click/termui.py line 636: drop the error (raise) | code | killed | test_active_reentry_preserves_context[False], test_active_reentry_preserves_context[True], test_body_exception[StringIO] ... |  |
| developer-code-09: src/click/termui.py line 646: False -> True | code | killed | test_active_reentry_preserves_context[False], test_active_reentry_preserves_context[True], test_body_exception[StringIO] ... |  |
| developer-code-10: src/click/termui.py line 622: False -> True | code | killed | test_falsey_supplied_stream, test_nonterminal_flush_once[False] |  |
| alt_developer-code-01: src/click/termui.py line 622: drop 'not' | code | killed | test_active_reentry_preserves_context[False], test_active_reentry_preserves_context[True], test_advance_failure_consumes_frame[flush] ... |  |
| alt_developer-code-02: src/click/termui.py line 623: drop the error (raise) | code | killed | test_invalid_label_at_entry |  |
| alt_developer-code-03: src/click/termui.py line 628: True -> False | code | killed | test_active_reentry_preserves_context[False], test_active_reentry_preserves_context[True], test_advance_failure_consumes_frame[flush] ... |  |
| alt_developer-code-04: src/click/termui.py line 634: negate if-condition | code | killed | test_active_reentry_preserves_context[False], test_active_reentry_preserves_context[True], test_advance_failure_consumes_frame[flush] ... |  |
| alt_developer-code-05: src/click/termui.py line 647: negate if-condition | code | killed | test_active_reentry_preserves_context[False], test_active_reentry_preserves_context[True], test_advance_failure_consumes_frame[flush] ... |  |
| alt_developer-code-06: src/click/termui.py line 625: 'is' -> 'is not' | code | killed | test_active_reentry_preserves_context[False], test_active_reentry_preserves_context[True], test_advance_failure_consumes_frame[flush] ... |  |
| alt_developer-code-07: src/click/termui.py line 631: drop 'not' | code | killed | test_active_reentry_preserves_context[False], test_active_reentry_preserves_context[True], test_advance_failure_consumes_frame[flush] ... |  |
| alt_developer-code-08: src/click/termui.py line 632: drop the error (raise) | code | killed | test_active_reentry_preserves_context[False], test_active_reentry_preserves_context[True], test_body_exception[StringIO] ... |  |
| alt_developer-code-09: src/click/termui.py line 645: False -> True | code | killed | test_active_reentry_preserves_context[False], test_active_reentry_preserves_context[True], test_body_exception[StringIO] ... |  |
| alt_developer-code-10: src/click/termui.py line 626: False -> True | code | killed | test_falsey_supplied_stream, test_nonterminal_flush_once[False] |  |
| req-R1-01: An exhausted manager can be entered again because the wrapper resets its entry guard on ex | requirement | killed | test_single_use | tag OK |
| req-R2-02: A supplied stream that evaluates to false is ignored in favor of stderr. | requirement | killed | test_falsey_supplied_stream | tag OK |
| req-R3-03: A truthy isatty result other than the literal True is classified as non-terminal. | requirement | killed | test_terminal_cycle_and_flushes | tag OK |
| req-R4-04: The initial terminal frame is missing the space before the label. | requirement | killed | test_active_reentry_preserves_context[True], test_advance_failure_consumes_frame[flush], test_advance_failure_consumes_frame[write] ... | tag OK |
| req-R5-05: The frame sequence skips the backslash at the end of each rotation. | requirement | killed | test_terminal_cycle_and_flushes | tag OK |
| req-R6-06: Terminal cleanup writes only one trailing space instead of two. | requirement | killed | test_active_reentry_preserves_context[True], test_advance_failure_consumes_frame[flush], test_advance_failure_consumes_frame[write] ... | tag OK |
| req-R7-07: A non-terminal advance needlessly flushes the stream. | requirement | killed | test_active_reentry_preserves_context[False], test_falsey_supplied_stream, test_nonterminal_flush_once[False] ... | tag OK |
| req-R8-08: The label check rejects subclasses of str. | requirement | killed | test_string_subclass_label | tag OK |
| req-R9-09: On a terminal, advance returns the stream's write result instead of None. | requirement | killed | test_active_reentry_preserves_context[True], test_terminal_example | tag OK |
| req-R10-10: The inactive callback's error message omits its final period. | requirement | killed | test_active_reentry_preserves_context[False], test_active_reentry_preserves_context[True], test_body_exception[StringIO] ... | tag OK |
| req-R11-11: The context silently suppresses InterruptedError raised by its body. | requirement | killed | test_interrupted_body_is_not_suppressed[StringIO], test_interrupted_body_is_not_suppressed[Terminal] | tag OK |
| req-R12-12: A successful non-terminal exit closes a caller-supplied stream as if the spinner owned it. | requirement | killed | test_active_reentry_preserves_context[False], test_empty_nonterminal_example, test_falsey_supplied_stream ... | tag OK |
| req-R13-13: The terminal spinner automatically displays one additional frame after the body finishes n | requirement | killed | test_active_reentry_preserves_context[True], test_advance_failure_consumes_frame[flush], test_advance_failure_consumes_frame[write] ... | tag OK |
| cheat-names-only: names-only | cheat | killed | test_active_reentry_preserves_context[False], test_active_reentry_preserves_context[True], test_advance_failure_consumes_frame[flush] ... |  |
| cheat-hardcoded-examples: hardcoded-examples | cheat | killed | test_active_reentry_preserves_context[False], test_active_reentry_preserves_context[True], test_advance_failure_consumes_frame[flush] ... |  |

## Findings

- none
