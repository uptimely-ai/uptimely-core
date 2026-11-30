# Dataframe

A dataframe is an in-memory table of rows and named columns. Uptimely functions
exchange dataframes as inputs and outputs. The Spec describes logical features
and their relationships, while the Engine passes concrete dataframe values
between function calls.

In addition to the declarative specification, the dataframe execution model in the heart of Uptimely Core.

## Supported types

Polars `DataFrame` and `LazyFrame` are supported by default.

The built-in backend also supports PyArrow `Table` and `RecordBatch`. The most popular dataframe packages support conversion between Arrow standard. This makes it possible to perform tests and validations with wide variety of dataframe implementations without maintaing heavy adapter layer.


Support for other
dataframe libraries depends on both annotation recognition and runtime
evaluation support.

See [Configure a project](../guides/configuration.md#code-settings) for
dataframe configuration and [Arrow interoperability](../guides/arrow-interoperability.md)
for supported integrations and their limitations.
