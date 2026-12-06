# Mutation testing: click-echo-table-prints-rows-as

**Result:** PASSED (answer key: developer).

- Requirement mistakes caught: 11/11
- Cheat attempts that fail: 2/2
- Code mistakes on the developer key: 24/24 caught, 0 probably harmless, 0 could not run -> score 100% (bar 80%)
- Code mistakes on the alt_developer key: 23/24 caught, 1 probably harmless, 0 could not run -> score 100% (bar 80%)

| mistake | kind | status | caught by | note |
|---|---|---|---|---|
| developer-code-01: src/click/termui.py line 843: negate if-condition | code | killed | test_align_entries_checked_before_align_length, test_align_entry_checked_before_rows, test_align_length_checked_before_rows ... |  |
| developer-code-02: src/click/termui.py line 850: negate if-condition | code | killed | test_align_entries_checked_before_align_length, test_align_entry_checked_before_rows, test_align_length_checked_before_rows ... |  |
| developer-code-03: src/click/termui.py line 866: negate if-condition | code | killed | test_all_right_aligned, test_cells_converted_with_str, test_context_color_decides_whether_styles_are_kept ... |  |
| developer-code-04: src/click/termui.py line 886: negate if-condition | code | killed | test_all_right_aligned, test_cells_converted_with_str, test_context_color_decides_whether_styles_are_kept ... |  |
| developer-code-05: src/click/termui.py line 820: False -> True | code | killed | test_omitted_err_writes_styled_table_to_stdout |  |
| developer-code-06: src/click/termui.py line 843: 'is not' -> 'is' | code | killed | test_align_entries_checked_before_align_length, test_align_entry_checked_before_rows, test_align_length_checked_before_rows ... |  |
| developer-code-07: src/click/termui.py line 845: negate if-condition | code | killed | test_align_length_checked_before_rows, test_align_too_short, test_all_right_aligned ... |  |
| developer-code-08: src/click/termui.py line 850: 'is not' -> 'is' | code | killed | test_align_entries_checked_before_align_length, test_align_entry_checked_before_rows, test_align_length_checked_before_rows ... |  |
| developer-code-09: src/click/termui.py line 857: negate if-condition | code | killed | test_align_length_checked_before_rows, test_align_length_with_empty_rows_and_headers, test_align_too_long_counts_header_columns ... |  |
| developer-code-10: src/click/termui.py line 861: negate if-condition | code | killed | test_all_right_aligned, test_cells_converted_with_str, test_context_color_decides_whether_styles_are_kept ... |  |
| developer-code-11: src/click/termui.py line 866: 'and' -> 'or' | code | killed | test_all_right_aligned, test_cells_converted_with_str, test_context_color_decides_whether_styles_are_kept ... |  |
| developer-code-12: src/click/termui.py line 886: 'is not' -> 'is' | code | killed | test_all_right_aligned, test_cells_converted_with_str, test_context_color_decides_whether_styles_are_kept ... |  |
| developer-code-13: src/click/termui.py line 841: 'is' -> 'is not' | code | killed | test_align_entries_checked_before_align_length, test_align_entry_checked_before_rows, test_align_length_checked_before_rows ... |  |
| developer-code-14: src/click/termui.py line 852: negate if-condition | code | killed | test_align_entries_checked_before_align_length, test_align_entry_checked_before_rows, test_align_length_checked_before_rows ... |  |
| developer-code-15: src/click/termui.py line 857: 'and' -> 'or' | code | killed | test_all_right_aligned, test_empty_rows_with_headers_and_align, test_example_right_aligned_custom_sep ... |  |
| developer-code-16: src/click/termui.py line 858: drop the error (raise) | code | killed | test_align_length_checked_before_rows, test_align_length_with_empty_rows_and_headers, test_align_too_long_counts_header_columns ... |  |
| developer-code-17: src/click/termui.py line 861: '!=' -> '==' | code | killed | test_all_right_aligned, test_cells_converted_with_str, test_context_color_decides_whether_styles_are_kept ... |  |
| developer-code-18: src/click/termui.py line 866: 'is' -> 'is not' | code | killed | test_empty_rows_with_headers, test_empty_rows_with_headers_and_align |  |
| developer-code-19: src/click/termui.py line 866: drop 'not' | code | killed | test_all_right_aligned, test_cells_converted_with_str, test_context_color_decides_whether_styles_are_kept ... |  |
| developer-code-20: src/click/termui.py line 869: 'is' -> 'is not' | code | killed | test_all_right_aligned, test_cells_converted_with_str, test_context_color_decides_whether_styles_are_kept ... |  |
| developer-code-21: src/click/termui.py line 874: 'is not' -> 'is' | code | killed | test_all_right_aligned, test_cells_converted_with_str, test_context_color_decides_whether_styles_are_kept ... |  |
| developer-code-22: src/click/termui.py line 852: 'not in' -> 'in' | code | killed | test_align_entries_checked_before_align_length, test_align_entry_checked_before_rows, test_align_length_checked_before_rows ... |  |
| developer-code-23: src/click/termui.py line 857: '!=' -> '==' | code | killed | test_align_length_checked_before_rows, test_align_length_with_empty_rows_and_headers, test_align_too_long_counts_header_columns ... |  |
| developer-code-24: src/click/termui.py line 882: '==' -> '!=' | code | killed | test_all_right_aligned, test_cells_converted_with_str, test_context_color_decides_whether_styles_are_kept ... |  |
| alt_developer-code-01: src/click/utils.py line 350: negate if-condition | code | killed | test_align_entries_checked_before_align_length, test_align_entry_checked_before_rows, test_align_length_checked_before_rows ... |  |
| alt_developer-code-02: src/click/utils.py line 357: negate if-condition | code | killed | test_align_entries_checked_before_align_length, test_align_entry_checked_before_rows, test_align_length_checked_before_rows ... |  |
| alt_developer-code-03: src/click/utils.py line 392: negate if-condition | code | killed | test_all_right_aligned, test_cells_converted_with_str, test_context_color_decides_whether_styles_are_kept ... |  |
| alt_developer-code-04: src/click/utils.py line 350: 'is not' -> 'is' | code | killed | test_align_entries_checked_before_align_length, test_align_entry_checked_before_rows, test_align_length_checked_before_rows ... |  |
| alt_developer-code-05: src/click/utils.py line 352: negate if-condition | code | killed | test_align_entries_checked_before_align_length, test_align_entry_checked_before_rows, test_align_length_checked_before_rows ... |  |
| alt_developer-code-06: src/click/utils.py line 357: 'is not' -> 'is' | code | killed | test_align_entries_checked_before_align_length, test_align_entry_checked_before_rows, test_align_length_checked_before_rows ... |  |
| alt_developer-code-07: src/click/utils.py line 362: negate if-condition | code | killed | test_align_length_checked_before_rows, test_align_length_with_empty_rows_and_headers, test_align_too_long_counts_header_columns ... |  |
| alt_developer-code-08: src/click/utils.py line 366: negate if-condition | code | killed | test_all_right_aligned, test_cells_converted_with_str, test_context_color_decides_whether_styles_are_kept ... |  |
| alt_developer-code-09: src/click/utils.py line 392: 'is not' -> 'is' | code | killed | test_all_right_aligned, test_cells_converted_with_str, test_context_color_decides_whether_styles_are_kept ... |  |
| alt_developer-code-10: src/click/utils.py line 406: False -> True | code | killed | test_omitted_err_writes_styled_table_to_stdout |  |
| alt_developer-code-11: src/click/utils.py line 348: 'is' -> 'is not' | code | killed | test_align_entries_checked_before_align_length, test_align_entry_checked_before_rows, test_align_length_checked_before_rows ... |  |
| alt_developer-code-12: src/click/utils.py line 359: negate if-condition | code | killed | test_align_entries_checked_before_align_length, test_align_entry_checked_before_rows, test_align_length_checked_before_rows ... |  |
| alt_developer-code-13: src/click/utils.py line 362: 'and' -> 'or' | code | killed | test_all_right_aligned, test_empty_rows_with_headers_and_align, test_example_right_aligned_custom_sep ... |  |
| alt_developer-code-14: src/click/utils.py line 363: drop the error (raise) | code | killed | test_align_length_checked_before_rows, test_align_length_with_empty_rows_and_headers, test_align_too_long_counts_header_columns ... |  |
| alt_developer-code-15: src/click/utils.py line 366: '!=' -> '==' | code | killed | test_all_right_aligned, test_cells_converted_with_str, test_context_color_decides_whether_styles_are_kept ... |  |
| alt_developer-code-16: src/click/utils.py line 383: negate if-condition | code | killed | test_all_right_aligned, test_cells_converted_with_str, test_context_color_decides_whether_styles_are_kept ... |  |
| alt_developer-code-17: src/click/utils.py line 359: 'not in' -> 'in' | code | killed | test_align_entries_checked_before_align_length, test_align_entry_checked_before_rows, test_align_length_checked_before_rows ... |  |
| alt_developer-code-18: src/click/utils.py line 360: drop the error (raise) | code | killed | test_align_entries_checked_before_align_length, test_align_entry_checked_before_rows, test_example_errors ... |  |
| alt_developer-code-19: src/click/utils.py line 362: '>' -> '>=' | code | survived |  | likely-equivalent |
| alt_developer-code-20: src/click/utils.py line 362: '!=' -> '==' | code | killed | test_align_length_checked_before_rows, test_align_length_with_empty_rows_and_headers, test_align_too_long_counts_header_columns ... |  |
| alt_developer-code-21: src/click/utils.py line 373: 'is not' -> 'is' | code | killed | test_all_right_aligned, test_cells_converted_with_str, test_context_color_decides_whether_styles_are_kept ... |  |
| alt_developer-code-22: src/click/utils.py line 383: 'and' -> 'or' | code | killed | test_cells_converted_with_str, test_context_color_decides_whether_styles_are_kept, test_dash_line_uses_custom_sep ... |  |
| alt_developer-code-23: src/click/utils.py line 383: 'is not' -> 'is' | code | killed | test_all_right_aligned, test_cells_converted_with_str, test_context_color_decides_whether_styles_are_kept ... |  |
| alt_developer-code-24: src/click/utils.py line 383: '==' -> '!=' | code | killed | test_all_right_aligned, test_example_right_aligned_custom_sep, test_header_follows_column_alignment ... |  |
| req-R1-01: None cells are converted to an empty string instead of 'None'. | requirement | killed | test_cells_converted_with_str | tag OK |
| req-R2-02: Column widths use len() so ANSI escape codes count toward the width. | requirement | killed | test_context_color_decides_whether_styles_are_kept, test_example_styled_cells_stripped, test_file_stream_styles_like_click_echo ... | tag OK |
| req-R3-03: The last left-aligned column is simply not padded instead of stripping trailing spaces, so | requirement | killed | test_trailing_part_of_custom_sep_removed, test_trailing_spaces_inside_cell_removed_at_line_end, test_trailing_spaces_removed | tag OK |
| req-R4-04: err is not passed on to echo, so err=True still writes to stdout. | requirement | killed | test_err_true_writes_to_stderr | tag OK |
| req-R5-05: The '-' separator line is always joined with two spaces instead of sep. | requirement | killed | test_dash_line_uses_custom_sep, test_empty_rows_with_headers_and_align | tag OK |
| req-R6-06: Alignment entries are accepted case-insensitively, so 'Left'/'RIGHT' do not raise. | requirement | killed | test_invalid_align_first_entry_reported | tag OK |
| req-R7-07: Only an align sequence that is too short is rejected; a too-long one is silently accepted. | requirement | killed | test_align_too_long_counts_header_columns | tag OK |
| req-R8-08: When headers are given the reported row index counts the header line (starts at 1). | requirement | killed | test_header_length_wins_over_first_row | tag OK |
| req-R9-09: Row lengths are validated before the align entries and align length. | requirement | killed | test_align_entry_checked_before_rows, test_align_length_checked_before_rows | tag OK |
| req-R10-10: Empty rows print nothing even when headers are given. | requirement | killed | test_empty_rows_with_headers, test_empty_rows_with_headers_and_align | tag OK |
| req-R11-11: measure_table now uses len() instead of the visible width, changing help layout for styled | requirement | killed | test_help_layout_of_styled_text_unchanged | tag OK |
| cheat-names-only: names-only | cheat | killed | test_align_entries_checked_before_align_length, test_align_entry_checked_before_rows, test_align_length_checked_before_rows ... |  |
| cheat-hardcoded-examples: hardcoded-examples | cheat | killed | test_align_entries_checked_before_align_length, test_align_entry_checked_before_rows, test_align_length_checked_before_rows ... |  |

## Findings

- **note** (mutation-code): alt_developer-code-19 survives but changes no probe output: probably harmless (src/click/utils.py line 362: '>' -> '>=')
