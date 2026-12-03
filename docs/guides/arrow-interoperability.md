# Arrow interoperability

When `uptimely run` CLI command is called, the engine does not care what Python objects flow between functions. You can register any Python class as a recognized dataframe in `uptimely.toml` to pass function signature inspection.

For automated unit tests and validation Uptimely Core Engine uses Polars dataframes. To make other dataframe packages such as DuckDB and Pandas work in tests and validation, Arrow standard needs to be followed.

Using arrow as interchange format avoids heavy dataframe adapter maintenance.

## What is Arrow

Arrow is a standard for in-memory data exchange and representation. Most of the popular dataframe packages implement it.

Arrow is an interface and data format, not a requirement to install PyArrow.

## Arrow Capsule

Arrow Capsule is the most convenient approach for Arrow interoperability between dataframes. It does not require separate conversion or Arrow to be installed.

[Arrow PyCapsule interface](https://arrow.apache.org/docs/format/CDataInterface/PyCapsuleInterface.html)
defines a standard method for exporting tabular data
as an Arrow C stream through `__arrow_c_stream__()`

A compatible consumer can call it on a dataframe to
obtain the data. Normally, pass the dataframe to the consumer instead of
handling the capsule yourself. Each capsule can be consumed only once.

For example, Polars reads a DuckDB relation through its Arrow C stream without
PyArrow:

```python
# script
import duckdb
import polars as pl

# Define a DuckDB query as a relation that exposes __arrow_c_stream__().
relation = duckdb.sql("SELECT 1 AS value")
# Polars calls that interface and consumes the query result as an Arrow C stream.
# No PyArrow table or manual capsule handling is needed.
dataset = pl.DataFrame(relation)
print(dataset)
```

An Arrow C stream exchanges data within one process.
Both libraries must support the interface and the data types. The exchange may
share memory, but conversion or copying can be necessary.

## Arrow conversion

When Capsule is not supported, function can pass data in as Arrow tables or batch records.

Inside the function, any framework can be used.

## Arrow and lazy plans

Many dataframe packages use lazy plan accumulation to optimize execution.

Converting to Arrow forces the lazy plan to materialize.

For tests and validation this is not really a limitations, because those operations require materialization by nature.

For real production run materialization might be a limitation. Uptimely Core team has plans to address this limitation.

## Arrow infographic

![Dataframe lineage through Arrow arguments and return values](../assets/img/arrow-dataframe-lineage.svg)

The Polars function accepts and returns Polars dataframes directly. The DuckDB
function returns a Polars dataframe through the Arrow PyCapsule interface,
without creating a PyArrow table. The pandas function uses PyArrow for its
interchange. Functions handle conversions explicitly, while Uptimely passes
each returned value to the next function unchanged.


## Libraries supporting the interface

Keep operator inputs and results as Polars or PyArrow frames when you need
Uptimely validation, tests, merges, and previews. Inside a function, use the
library best suited to the calculation and return a supported frame.

The table shows possible paths, not automatic conversions performed by the
Engine. PyArrow requirements apply to the paths shown.

| Library | Bring data into the function's processing library | Process inside the function | Return to the flow | Exchange and dependencies |
| --- | --- | --- | --- | --- |
| [Polars](https://docs.pola.rs/api/python/stable/reference/dataframe/api/polars.DataFrame.__arrow_c_stream__.html) | Accept a Polars `DataFrame` or `LazyFrame` directly. | Calculate, filter, aggregate, or join. | Return the Polars frame directly. | Native support, no Arrow conversion or PyArrow required. Eager frames can also exchange Arrow C streams. |
| [DuckDB](https://duckdb.org/docs/stable/guides/python/export_arrow.html#export-through-the-arrow-pycapsule-interface) | Create a relation from a compatible frame with `duckdb.from_arrow`. | Run SQL or relational operations. | Consume the result relation with `pl.DataFrame(relation)`. | Arrow PyCapsule exchange does not require PyArrow. Returning a PyArrow table is an alternative. |
| [pandas](https://pandas.pydata.org/docs/reference/api/pandas.DataFrame.from_arrow.html) | Use `pd.DataFrame.from_arrow` on a compatible upstream frame. | Use pandas calculations and its ecosystem. | Convert the result with `pa.Table.from_pandas(..., preserve_index=False)`. | Capsule import requires pandas 3.0+ and PyArrow. Preserve observation identifiers as columns. |
| [PyArrow](https://arrow.apache.org/docs/python/extending_types.html#controlling-conversion-to-py-arrow-with-the-pycapsule-interface) | Accept a PyArrow table or batch, or construct one from a capsule-compatible object. | Use Arrow compute functions. | Return a `pa.Table` or `pa.RecordBatch`. | Requires PyArrow. These returned types are supported by the built-in backend. |
| [arro3](https://kylebarron.dev/arro3/latest/) | Import a compatible upstream frame through its Arrow capsule interface. | Use arro3 compute or I/O operations. | Convert the result to Polars through its Arrow capsule interface. | No PyArrow required for capsule exchange. Return a supported frame rather than an arro3 object. |
| [cuDF](https://docs.nvidia.com/cudf/latest/cudf/api_docs/api/cudf.DataFrame.from_arrow/) | Load a CPU PyArrow table with `cudf.DataFrame.from_arrow`. | Calculate on the GPU. | Use [`to_arrow`](https://docs.nvidia.com/cudf/latest/cudf/api_docs/api/cudf.DataFrame.to_arrow/) to return a CPU PyArrow table. | Requires PyArrow, cuDF, and a compatible GPU environment. This path transfers data between CPU and GPU memory. |
| [BigFrames](https://dataframes.bigquery.dev/reference/api/bigframes.pandas.read_arrow.html) | Load a local PyArrow table with `bigframes.pandas.read_arrow`, or read existing BigQuery data. | Execute transformations remotely in BigQuery. | Download the result with [`to_arrow`](https://dataframes.bigquery.dev/reference/api/bigframes.pandas.DataFrame.to_arrow.html). | Requires PyArrow and BigQuery access. Uploads and downloads are remote transfers, not capsule exchange. |
| [Snowpark](https://docs.snowflake.com/en/developer-guide/snowpark/reference/python/latest/snowpark/api/snowflake.snowpark.Session.create_dataframe) | Upload a PyArrow table with `session.create_dataframe`, or read existing Snowflake data. | Execute transformations remotely in Snowflake. | Download with `to_pandas`, then convert to a PyArrow table. | Requires a configured session, pandas, and PyArrow for this path. Account for remote transfer and execution costs. |
| [PyTorch tensors](https://docs.pytorch.org/docs/stable/dlpack.html) | Select ordered numeric features and create a tensor, optionally through a compatible DLPack producer. | Train a model or run inference. | Convert outputs to columns in a Polars or PyArrow frame, mapped to observation identifiers. | DLPack does not require PyArrow. Keep row, feature, and tensor-axis mappings explicit. |
| [TensorFlow tensors](https://www.tensorflow.org/api_docs/python/tf/experimental/dlpack) | Select ordered numeric features and create a tensor, or import a compatible DLPack capsule. | Train a model or run inference. | Convert outputs to columns in a Polars or PyArrow frame, mapped to observation identifiers. | DLPack does not require PyArrow. TensorFlow's DLPack API exchanges eager tensors. |

[DLPack](https://arrow.apache.org/docs/python/dlpack.html) is a separate tensor
exchange protocol. Although it also uses Python capsules, a DLPack capsule
is not an Arrow C-stream capsule. Use compatible numeric arrays or tensors
when bridging these frameworks, not an entire Arrow table.

Capsule support alone does not add Uptimely runtime evaluation support.
The built-in backend evaluates Polars and PyArrow frames, not arbitrary
capsule-compatible objects. See [Dataframe](../concepts/dataframe.md).

## PyArrow

Use Arrow compute functions directly on a table:

```python
# script
import pyarrow as pa
import pyarrow.compute as pc


def double_arrow(dataset: pa.Table) -> pa.Table:
    """Add doubled values."""
    return dataset.append_column("doubled", pc.multiply(dataset["value"], 2))


print(double_arrow(pa.table({"value": [1, 2, 3]})).to_pydict())
```

## Polars

Polars functions can accept and return Polars dataframes directly without
Arrow. When integrating with Arrow-based functions, they can optionally
convert Arrow to Polars and return an Arrow table:

```python
# script
import polars as pl
import pyarrow as pa


def double_polars(dataset: pa.Table) -> pa.Table:
    """Add doubled values using Polars."""
    return pl.from_arrow(dataset).with_columns((pl.col("value") * 2).alias("doubled")).to_arrow()


print(double_polars(pa.table({"value": [1, 2, 3]})).to_pydict())
```

Polars `DataFrame` and `LazyFrame` annotations are recognized by default.
An eager Polars dataframe can also export an Arrow stream directly through
`__arrow_c_stream__()`. Pass the dataframe to a compatible consumer rather
than handling the single-use capsule yourself.

## pandas

Use pandas to smooth one pump's readings in their existing order:

```python
# script
import pandas as pd
import pyarrow as pa


def smooth(df: pd.DataFrame) -> pd.DataFrame:
    """Add an exponentially smoothed temperature."""
    return df.assign(smoothed=df["temperature"].ewm(alpha=0.5, adjust=False).mean())


def smooth_arrow(dataset: pa.Table) -> pa.Table:
    """Smooth an Arrow table using pandas."""
    return pa.Table.from_pandas(smooth(pd.DataFrame.from_arrow(dataset)), preserve_index=False)


print(smooth_arrow(pa.table({"temperature": [68.0, 70.0, 72.0]})).to_pydict())
```

`DataFrame.from_arrow` requires pandas 3.0 or newer and PyArrow.
Even though pandas dataframes can export Arrow streams, Uptimely's built-in
runtime does not evaluate them directly. Keep operator inputs and outputs
Arrow-typed as above. See
[pandas `DataFrame.from_arrow`](https://pandas.pydata.org/docs/reference/api/pandas.DataFrame.from_arrow.html).

## DuckDB

DuckDB functions can accept and return relations directly:

```python
# script
import duckdb


def double_relation(dataset: duckdb.DuckDBPyRelation) -> duckdb.DuckDBPyRelation:
    """Add doubled values to a DuckDB relation."""
    return dataset.project("value, value * 2 AS doubled")


relation = duckdb.sql("SELECT 1 AS value")
print(double_relation(relation))
```

Uptimely's built-in runtime does not evaluate relations
directly. To use one inside an operator, convert its input and output to
supported Arrow or Polars values. DuckDB relations export Arrow streams
directly through `__arrow_c_stream__()`. A compatible Polars consumer can read
a relation with `pl.DataFrame(relation)` without PyArrow. This still uses the
Arrow interface, but does not create an intermediate PyArrow table. See
[DuckDB's Arrow export](https://duckdb.org/docs/stable/guides/python/export_arrow.html#export-through-the-arrow-pycapsule-interface).

## PyTorch

With PyTorch and PyArrow installed, use DLPack to read a non-null numeric Arrow
column as a CPU tensor. Return an Arrow table so the result remains compatible
with Uptimely's dataframe checks and previews:

```python
# script
import pyarrow as pa
import torch


def double_tensor(dataset: pa.Table, value: str, output: str) -> pa.Table:
    """Add doubled values using a PyTorch tensor."""
    # DLPack consumes a contiguous array, not a table or chunked column.
    values = dataset[value].combine_chunks()
    tensor = torch.from_dlpack(values)
    # Use an out-of-place operation because the tensor may share input memory.
    doubled = tensor * 2
    # Append in the same row order, preserving observation IDs and input columns.
    return dataset.append_column(output, pa.array(doubled.tolist()))


dataset = pa.table({"id": [1, 2, 3], "value": [1.0, 2.0, 3.0]})
print(double_tensor(dataset, "value", "doubled").to_pydict())
```

The `doubled` column contains `[2.0, 4.0, 6.0]`.

DLPack can share the Arrow array's memory, but combining chunks and converting
the result back through a Python list can allocate or copy data. For model
inputs with multiple features or time windows, keep feature order and the
mapping from tensor outputs to observation identifiers explicit.

## CUDA with cuDF

With an NVIDIA GPU and cuDF installed, convert a CPU Arrow table to cuDF,
calculate on the GPU, and return a CPU Arrow table:

```python
# script
import cudf
import pyarrow as pa


def double_gpu(dataset: pa.Table) -> pa.Table:
    """Add doubled values using cuDF."""
    df = cudf.DataFrame.from_arrow(dataset)
    df["doubled"] = df["value"] * 2
    return df.to_arrow(preserve_index=False)


print(double_gpu(pa.table({"value": [1, 2, 3]})).to_pydict())
```

These conversions transfer data between CPU and GPU memory. Arrow also defines
[device-aware interfaces](https://arrow.apache.org/docs/format/CDataInterface/PyCapsuleInterface.html#device-support)
for GPU data, but Uptimely's built-in runtime does not evaluate GPU dataframes
or device streams directly.

## Snowpark

Given a configured Snowpark `session`, process an Arrow table remotely and
return the result as Arrow:

```python
# example
import pyarrow as pa


def round_trip_snowpark(dataset: pa.Table) -> pa.Table:
    """Send an Arrow table to Snowpark and return the result."""
    result = session.create_dataframe(dataset).to_pandas()
    return pa.Table.from_pandas(result, preserve_index=False)
```

[Snowpark](https://docs.snowflake.com/en/developer-guide/snowpark/reference/python/latest/snowpark/api/snowflake.snowpark.Session.create_dataframe)
uploads the table to a temporary Snowflake table, and `to_pandas()` downloads
the result. This requires a configured session and permissions and is not an
in-memory exchange.
