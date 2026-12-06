# Test artifacts

[`uptimely test`](../cli/test.md) saves its latest report and case details
separately from [run artifacts](run.md). These are generated results, not the
test definitions read from `test.path`.

## Files

| Path | Contents |
| --- | --- |
| `artifacts/test/test.json` | Test status, timestamps, build identity, and case outcomes. |
| `artifacts/test/cases/<profile_id>.json` | Inputs, expected and actual outputs, and resolved calls, grouped by operator and case. |

Each test run replaces the report. When case details are saved, files for
profiles no longer in the suite are removed. A setup error can leave older case
files in place, so check the report before reading them. A failed
`uptimely test --build` leaves the previous report unchanged.

## Report

The current report uses format version `4`. Explorer also reads versions
`1`, `2`, and `3`.

| Field | Contents |
| --- | --- |
| `version` | Report format version. |
| `started_at`, `finished_at` | UTC timestamps. The finish time is `null` while testing is in progress. |
| `status` | `running`, `passed`, `failed`, or `error`. |
| `build` | Build identity, including its fingerprint and scope, when available. |
| `cases` | Profile, operator, case name, status, and optional message for each executed case. |
| `error` | Setup or test-run error, when present. |

Case statuses are `passed`, `failed`, or `error`. In version `4`, case inputs,
outputs, and calls are stored in the separate profile files, not the report.
The build fingerprint covers the build manifest except its timestamp, the Spec,
and plan, but not bundled code bytes.

## Case details

Each profile file contains operator IDs and their named cases:

```json
{
  "double": {
    "cases": {
      "basic": {
        "inputs": {"dataset": [{"value": 2.0}]},
        "expected": {"return": [{"value": 2.0, "doubled": 4.0}]},
        "actual": [{"value": 2.0, "doubled": 4.0}],
        "call": {
          "function": "calculations:double",
          "arguments": {"dataset": "$dataset"},
          "dataframe_inputs": {"/dataset": "dataset"}
        }
      }
    }
  }
}
```

`call` records the entrypoint and resolved arguments before execution.
`dataframe_inputs` maps JSON Pointers in those arguments to names in `inputs`.
Only mapped positions represent dataframes, so literal strings such as
`"$dataset"` remain distinguishable.

`call` is `null` if the arguments could not be resolved or recorded. `actual`
is `null` if no returned dataframe could be collected and serialized. A failed
comparison can still have both a recorded call and actual output.

!!! warning

    Case details can contain sensitive input data, outputs, and resolved
    configuration values. Treat saved artifacts and Explorer exports accordingly.
