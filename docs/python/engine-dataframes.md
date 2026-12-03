# Dataframes

The built-in dataframe utilities work with Polars `DataFrame` and `LazyFrame`
values. They also recognize PyArrow `Table` and `RecordBatch` values and convert
them to Polars when an operation needs to inspect or process rows.

::: uptimely.dataframes.standardization
    options:
      heading_level: 2
      show_root_heading: true
      members: [StandardFrame, is_arrow]

`StandardFrame` describes a frame's implementation and eager or lazy
evaluation mode without replacing the value passed between user functions.
Operations that need an engine frame can convert supported Arrow values to
Polars. Lazy frames remain lazy unless an operation explicitly collects them.

Registering another dataframe class for Python signature inspection does not
add support for runtime validation, previews, or built-in merges. See
[dataframe backends](engine-backends.md) and
[Arrow interoperability](../guides/arrow-interoperability.md).
