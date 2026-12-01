# `uptimely test`

```console
uptimely test [PROJECT_ROOT] [--project-root PATH] [--config CONFIG_OR_PATH] \
  [--build] [--show] [--log-level LEVEL]
```

| Option | TOML setting | Default | Purpose |
| --- | --- | --- | --- |
| `PROJECT_ROOT` | — | Current working directory | Project containing the saved build and test cases. |
| `--project-root PATH` | — | Current working directory | Alternative to positional `PROJECT_ROOT`. Do not pass both. |
| `--config CONFIG_OR_PATH` | — | Root `uptimely.toml`, otherwise built-in defaults | Use a named config overlay or an explicit TOML file. See [configuration loading](../guides/configuration.md#select-a-configuration). |
| `--build` | — | Disabled | Publish a full project build before testing. |
| `--show` | — | Disabled | Print case inputs and expected outputs, plus actual output on mismatches. |
| `--log-level LEVEL` | — | `info` | Set Uptimely logging to `debug`, `info`, `warning`, `error`, or `critical`. |

`test.path` selects the test directory. There is no CLI override for this setting.

The command reads JSON files from `test.path`, defaulting to `tests`
relative to the project root. Absolute paths are also supported. The project
directory and config options follow the same rules as `uptimely build`.
The command uses the saved plan and bundled source, not live project source,
and requires a build containing project source. Pass `--build` to publish a
full project build using the selected configuration before testing. If that
build fails, tests do not run and the previous test report remains unchanged.
Pass `--show` to print all input rows and expected output rows as dataframes for
each case, including failed cases. Tables appear side by side when they fit and
stack otherwise. Wide tables are split into column panels with row numbers
repeated for each panel. Long column names and values wrap within their cells.
For mismatches, the expected and actual output are also compared with `!`
marking differing or missing values. Comparison follows the same row order and
floating-point tolerance as the test. The side-by-side input and output display
does not imply that rows correspond. Strings and control characters are shown
using JSON escapes. Output is independent of the log level and may contain
sensitive fixture or actual data.

Name each file `<profile_id>.json`. Each top-level key is an operator ID, with
one or more named `cases`. `inputs` maps dataframe argument names to rows.
`expected.return` contains the complete returned rows. Other binding arguments
come from the saved plan and selected project configuration.

```json
{
  "operator_id": {
    "cases": {
      "basic": {
        "inputs": {"dataset": [{"value": 2.0}]},
        "expected": {"return": [{"value": 2.0, "result": 4.0}]}
      }
    }
  }
}
```

Inputs must have at least one row and the same columns in each row. Dataframe
column types are inferred from JSON. Each input uses its parameter's annotated
dataframe class: Polars `DataFrame` or `LazyFrame`, or PyArrow `Table` or
`RecordBatch`. Missing, `object`, and `Any` annotations use Polars `DataFrame`.
PyArrow inputs require PyArrow to be installed in the project environment.
An unannotated receiver of an instance method uses the method's owning class.
For unions, Polars `DataFrame` is preferred when allowed, then Polars
`LazyFrame`, otherwise the first supported Arrow class. Unsupported concrete
classes produce a case error, including registered classes without an input
conversion. Output rows are compared in order, ignoring column order and
dataframe types, with Polars' default floating-point tolerance.
An empty expected array checks for no rows, not column names or types.

Only compute bindings returning dataframes are supported. Reader, writer, and
workflow cases are rejected. Test cases do not run upstream operators or merges.
Functions still execute Python code and are not sandboxed. Test only trusted
builds, and keep side effects out of the selected functions.

The command saves the latest outcomes, errors, timestamps, and build fingerprint
to `artifacts/test/test.json`. Case inputs, expected and actual outputs, and
resolved calls are saved in `artifacts/test/cases/<profile_id>.json`, grouped
by operator and case. A call records its function entrypoint and arguments
before execution. Dataframe arguments are shown as `$<argument name>`, such as
`$dataset`, in `call.arguments`. The `call.dataframe_inputs` field maps their
JSON Pointers to names in `inputs`. Only paths in that mapping represent
dataframe inputs, so literal strings that look like input markers remain
distinguishable. Earlier case artifacts may use `null`, `$input`, or
`$input.<name>` at those paths. If arguments cannot be resolved or recorded, the
case reports an error without a call. A call remains available if the function
or output comparison fails. Actual output is saved when the returned dataframe
can be collected and serialized. Case artifacts and Explorer exports may
contain sensitive configuration values and case data.
The report uses format version 4. Explorer also reads versions 1, 2, and 3.
See [Test artifacts](../artifacts/test.md) for the saved file formats.

The fingerprint covers the build manifest, Spec, and plan, but not bundled code
bytes. The command does not change `artifacts/run/` and exits with
status 0 when all cases pass and 1 for failed cases or invalid setup. At least
one case is required.
