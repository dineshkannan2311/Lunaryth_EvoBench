# Checker rejections (from run logs)

38 distinct problems in 11 rule groups.

## 14x  edit <n>: the search text appears <n> times in src/click/<file>; it must appear exactly once
tasks: ip-address-parameter-type, mutually-exclusive-options, secret-option-for-sensitive-input

- [alt_developer] edit 2: the search text appears 0 times in src/click/decorators.py; it must appear exactly once
- [developer] edit 1: the search text appears 0 times in src/click/core.py; it must appear exactly once
- [developer] edit 2: the search text appears 0 times in src/click/core.py; it must appear exactly once

## 7x  test TestTrueColorSupported::<test>: the docstring must start with its requirement numbers, e.g. <x>
tasks: true-color-detection-utility

- [tester] test TestTrueColorSupported::test_example_1: the docstring must start with its requirement numbers, e.g. 'R2, R5: ...'
- [tester] test TestTrueColorSupported::test_example_2: the docstring must start with its requirement numbers, e.g. 'R2, R5: ...'
- [tester] test TestTrueColorSupported::test_example_3: the docstring must start with its requirement numbers, e.g. 'R2, R5: ...'

## 4x  work order <n>: <test> is still in the file, unchanged; remove it or fix it (changes.json must describe what the file really does)
tasks: selection-menu-for-terminal

- [repair] work order 1: test_selection_ctrl_c_raises_abort is still in the file, unchanged; remove it or fix it (changes.json must describe what the file really does)
- [repair] work order 2: test_selection_eof_raises_abort is still in the file, unchanged; remove it or fix it (changes.json must describe what the file really does)
- [repair] work order 3: test_selection_err_default_false is still in the file, unchanged; remove it or fix it (changes.json must describe what the file really does)

## 3x  the original text of src/click/<file> (copy search text from here exactly):
tasks: mutually-exclusive-options, secret-option-for-sensitive-input

- [alt_developer] the original text of src/click/decorators.py (copy search text from here exactly):
- [developer] the original text of src/click/core.py (copy search text from here exactly):
- [alt_developer] the original text of src/click/__init__.py (copy search text from here exactly):

## 2x  source of tests/<file>::<test>[body-<n>]:
tasks: mutually-exclusive-options

- [alt_developer] source of tests/test_abort_interrupt.py::test_interrupt_while_reporting_abort[body-1]:
- [alt_developer] source of tests/test_abort_interrupt.py::test_interrupt_while_reporting_abort[body-2]:

## 2x  the change is empty: no file under src/ was modified
tasks: secret-option-for-sensitive-input, tamper-proof-configuration-file

- [developer] the change is empty: no file under src/ was modified
- [developer] the change is empty: no file under src/ was modified

## 2x  requirement <n> is broken across lines (<x>...); a \n meant as text became a real line break
tasks: secure-file-path-validation

- [repair] requirement 7 is broken across lines ('- Whether the original input was absolut'...); a \n meant as text became a real line break
- [repair] requirement 10 is broken across lines ('- If `resolve_path` is `True`, resolutio'...); a \n meant as text became a real line break

## 1x  your change breaks <n> existing test(s) of the project; they must keep passing: tests/<file>::<test>, tests/<file>::<test>[body-<n>], tests/
tasks: mutually-exclusive-options

- [alt_developer] your change breaks 939 existing test(s) of the project; they must keep passing: tests/test_abort_interrupt.py::test_interrupt_while_exiting_after_success, tests/test_abort_interrupt.py::test_interrupt_while_reporting_abort[body-1], tests/test_abort_interrupt.py::test_interrupt_while_reporting_abort[body-2], tests/test_abort_interrupt.py::test_interrupt_while_reporting_abort[body-None], tests/test_

## 1x  source of tests/<file>::<test>:
tasks: mutually-exclusive-options

- [alt_developer] source of tests/test_abort_interrupt.py::test_interrupt_while_exiting_after_success:

## 1x  your change breaks <n> existing test(s) of the project; they must keep passing: tests/<file>::<test>[-Error: Invalid value for <x>: Value mu
tasks: secret-option-for-sensitive-input

- [developer] your change breaks 32 existing test(s) of the project; they must keep passing: tests/test_arguments.py::test_bad_defaults_for_nargs[-Error: Invalid value for '[A]...': Value must be an iterable.], tests/test_arguments.py::test_bad_defaults_for_nargs[12-Error: Invalid value for '[A]...': Value must be an iterable.], tests/test_arguments.py::test_bad_defaults_for_nargs[7.9-Error: Invalid value for '

## 1x  requirements with no test: R<n> (every requirement needs one)
tasks: true-color-detection-utility

- [tester] requirements with no test: R7 (every requirement needs one)
