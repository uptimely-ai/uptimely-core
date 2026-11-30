# Explorer

The Explorer is a web application for browsing a project's build and execution
artifacts.

Below is a screenshot from a feature lineage:

![Uptimely Core feature lineage](https://uptimely-public.s3.pl-waw.scw.cloud/uptimely-demo/uptimely-core/uptimely-lineage.png)

## Data sources

A successful build creates `artifacts/build/explorer.json`, which provides the
project structure and compiled plan. When available, the Explorer also reads
the latest run artifacts from `artifacts/run/` and latest test report and case
details from `artifacts/test/`. The Explorer presents these saved artifacts.
The build snapshot is required. Run and test information appears when the
corresponding artifacts exist.

## What it shows

Resource | Description
--- | ---
Logical layer | Profiles organized by category, features, dimensions, operators
Physical layer | Datasets and functions
Lineage | Feature-level lineage and invocation dependencies
Execution plan | Invocation graph and dependency order
Data previews | Saved profile previews from the latest Engine run
Run logs | Logs from the latest Engine run
Operator tests | Latest test report and case details

See [Inspect results in Explorer](../guides/explorer.md) for usage and static
exports.
