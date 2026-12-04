# Validate execution

During an end-to-end run, the Engine can validate data passed between
functions against the analytical contracts in the saved plan. These checks
help find missing columns, duplicate identifiers, unexpected types, and
calculations that change data they promised to preserve.

## Enable validation

Validation is disabled by default. Enable it for a run:

```sh
uptimely run --validate
```

In Python, use the project API to apply its configuration:

```python
# example

from uptimely import application

app = application.Uptimely()
result = app.run(validate=True)
if result.failures:
    raise RuntimeError(f"Execution failed: {result.failures}")
```

This runs the saved build. Rebuild after changing the Spec or function
contracts. Validation does not replace build-time declaration and signature
checks or the [Python runtime preflight](python-setup.md#python-runtime-preflight).

## What is checked

At each computation step, the Engine checks that functions receive the expected input data and columns, and return results with the expected columns. It also checks that
identifiers are valid and that operations preserve rows or existing data when
their contract promises to do so. Merge results are checked for the expected
combined columns.

| Area | Checks |
| --- | --- |
| Inputs | Supplied dataframe arguments have supported types. Declared input features are present across those frames. Target and foreign dataframe references match their declared scope. |
| Dataframe structure | Target inputs, merge inputs, and dataframe results contain their required identifiers, have unique identifier combinations, and match declared column types. A frame without identifiers has at most one row. |
| Outputs | Dataframe-producing calls return a supported frame containing every declared output column. Ordinary results may contain additional columns. A calculation using the target dataset cannot overwrite declared output columns already present in it. |
| Preservation | When declared, the result preserves the target's row count, identifier keys, row order, or existing columns and values. These checks require a target dataframe for comparison. Existing-data preservation applies to target results, not fragments. |
| Merges | The dataset and fragment are supplied, non-key fragment columns do not overlap the dataset, and the result contains exactly the union of the input columns. Merge checks do not compare the returned values with the inputs. |

Fragments at a subset of the target grain use the available declared keys
when the full target identifiers are absent. Only present columns with
declared types are type-checked. Output type declarations take precedence.
Calls declared to return no dataframe have no post-call result check.

Polars dataframes and lazy dataframes, PyArrow tables, and PyArrow record
batches are supported. Nullable dataframe arguments may be `None`. PyArrow
values are converted to Polars for validation only.

## Failures and limitations

On a validation failure, the Engine stops execution, marks later invocations
as skipped, and does not store the failing call's result. The CLI reports a
failed run. Python callers should inspect `result.failures`, as above. Logs
and run metadata are saved under `artifacts/run/`.

Validation does not modify the arguments passed to functions or replace their
returned values. It cannot undo in-place mutations or external side effects,
such as files already written.

Checks on lazy dataframes can execute upstream queries repeatedly. Use stable
inputs and allow for the additional execution cost.

See [Engine execution](../concepts/engine.md#plan-execution) for execution
order and [run artifacts](../artifacts/run.md) for saved diagnostics.
