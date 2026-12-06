# Add a percentage parameter type

Command-line tools often take percentages, for example `--threshold 45%`.
Add a ready-made parameter type for this to the library.

## What to build

Add a new built-in parameter type available as `click.PERCENT`.

- It accepts a number with or without a trailing `%` sign, for example `45%`, `45`,
  `12.5%` or `100`. Spaces around the value, and between the number and the `%`
  sign, are allowed.
- It converts the value to a fraction between `0.0` and `1.0`: `45%` becomes `0.45`.
- Both ends are allowed: `0%` gives `0.0` and `100%` gives `1.0`.
- A value that is not a number (for example `abc` or `%`) is rejected with a usage
  error whose message contains `is not a valid percentage.`
- A number below 0 or above 100 is rejected with a usage error whose message
  contains `is not between 0% and 100%.`
- The type's `name` is `"percent"`, and `repr(click.PERCENT)` is `"PERCENT"`.
- It works like the other built-in types: as `type=click.PERCENT` on options and
  arguments, including default values, multiple values and environment variables.

Do not change the behaviour of any existing type.
