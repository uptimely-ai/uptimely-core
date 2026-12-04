# `uptimely test`

Runs isolated operator test cases against the saved build.

## Options

| Option | TOML setting | Default | Purpose |
| --- | --- | --- | --- |
| `PROJECT_ROOT` | — | Current working directory | Project containing the saved build and test cases. |
| `--project-root PATH` | — | Current working directory | Alternative to positional `PROJECT_ROOT`. Do not pass both. |
| `--config CONFIG_OR_PATH` | — | Root `uptimely.toml`, otherwise built-in defaults | Use a named config overlay or an explicit TOML file. See [configuration loading](../guides/configuration.md#select-a-configuration). |
| `--build` | — | Disabled | Publish a full project build before testing. |
| `--show` | — | Disabled | Print case inputs and expected outputs, plus actual output on mismatches. |
| `--log-level LEVEL` | — | `info` | Set Uptimely logging to `debug`, `info`, `warning`, `error`, or `critical`. |

`test.path` selects the test directory and has no CLI override.

## Display

With `--show`, input and expected dataframes are printed for every case.
Actual output is shown for mismatches, with `!` marking differing or missing
values. Tables appear side by side when they fit and stack otherwise. Wide
tables split into column panels with row numbers repeated.

Long names and values wrap, and strings and control characters use JSON
escapes. The display is independent of log level and does not imply that input
and output rows correspond. It can contain sensitive data.

## Results

The command exits with status 0 when all cases pass and 1 for failed cases or
invalid setup. It does not change run artifacts.

See the [automated tests guide](../guides/automated-tests.md) for usage and case
requirements, and [test artifacts](../artifacts/test.md) for saved results.
