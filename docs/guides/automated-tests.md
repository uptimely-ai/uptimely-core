# Automated tests

## Define cases

The test directory defaults to `tests` relative to the project root. Set
`test.path` to use another directory, including an absolute path.

Name each JSON file `<profile_id>.json`. Each top-level key is an operator ID
with one or more named cases. For example, a case for an operator that doubles
`value`:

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

`inputs` maps dataframe argument names to rows. `expected.return` contains the
complete expected result. Each input must have at least one row, with the same
columns in every row. At least one case is required.

## Run tests

```console
uptimely test [PROJECT_ROOT] [--project-root PATH] [--config CONFIG_OR_PATH] \
  [--build] [--show] [--log-level LEVEL]
```

Run the cases against a fresh build:

```sh
uptimely test --build
```

Omit `--build` to use the saved plan and bundled source, not live project
source. The build must contain project source. Other binding arguments come
from the saved plan and selected project configuration.

## Dataframe inputs

Only test trusted builds and keep side effects out of the selected functions.
See [automated testing](../concepts/testing.md) for execution and comparison
behavior.

Dataframe column types are inferred from JSON. Inputs use their parameters'
annotated dataframe classes: Polars `DataFrame` or `LazyFrame`, or PyArrow
`Table` or `RecordBatch`. PyArrow inputs require PyArrow in the project
environment. Missing, `object`, and `Any` annotations use Polars `DataFrame`.
An unannotated instance method receiver uses its owning class.

For unions, Polars `DataFrame` is preferred when allowed, then Polars
`LazyFrame`, otherwise the first supported Arrow class. Unsupported concrete
classes produce a case error, including registered classes without an input
conversion.

## Review results

Use `--show` to print the case data and compare mismatched outputs. Results are
saved under `artifacts/test/`, separately from run artifacts.

!!! warning

    Displayed data, case artifacts, and Explorer exports can contain sensitive
    inputs, outputs, and configuration values.

Earlier case artifacts may use `null`, `$input`, or `$input.<name>` for
dataframe argument positions.

See the [`uptimely test` reference](../cli/test.md) for options and
[test artifacts](../artifacts/test.md) for saved formats and compatibility.
