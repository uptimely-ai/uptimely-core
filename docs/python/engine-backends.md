# Dataframe backends

`DataFrameBackend` describes the dataframe operations used by runtime
validation and operator tests. `PolarsBackend` is the built-in implementation.
It accepts Polars eager and lazy frames and PyArrow tables and record batches,
converting supported Arrow values to Polars for these operations.

The built-in Engine constructs `PolarsBackend` directly and checks that a saved
plan requires the `polars` backend. The Engine API does not currently accept a
custom backend. For frame conversion and the supported value types, see
[Dataframes](engine-dataframes.md).

::: uptimely.dataframes.backend
    options:
      heading_level: 2
      show_root_heading: true
      members: [DataFrameBackend, PolarsBackend]
