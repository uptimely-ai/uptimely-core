# Dataframe

A dataframe is an in-memory table of rows and named columns. Uptimely functions
exchange dataframes as inputs and outputs. The Spec describes logical features
and their relationships, while the Engine passes concrete dataframe values
between function calls.

Polars `DataFrame` and `LazyFrame` values are supported by the built-in
dataframe operations. PyArrow `Table` and `RecordBatch` values are also
supported for validation, previews, operator tests, and built-in merges. These
operations convert Arrow values to Polars when needed. Ordinary function calls
receive returned values unchanged.

Registering another dataframe class allows the Inspector to recognize its
annotations, but does not add support for runtime validation, previews, or
built-in merges.

See the [Python dataframe reference](../python/engine-dataframes.md),
[backend reference](../python/engine-backends.md),
[project configuration](../guides/configuration.md#code-settings), and
[Arrow interoperability](../guides/arrow-interoperability.md).
