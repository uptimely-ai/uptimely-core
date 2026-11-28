# Arrow interoperability

The [Arrow PyCapsule interface](https://arrow.apache.org/docs/format/CDataInterface/PyCapsuleInterface.html)
defines `__arrow_c_stream__()` as a standard method for exporting tabular data
as an Arrow C stream. A compatible consumer can call it on a dataframe to
obtain the data. Normally, pass the dataframe to the consumer instead of
handling the capsule yourself. Each capsule can be consumed only once.

Polars supports Arrow C streams and Arrow IPC without PyArrow. Other libraries
may require PyArrow to consume or produce an Arrow representation.

## Export a stream

An eager Polars dataframe exports a stream capsule:

```python
# script
import polars as pl

source = pl.DataFrame({"value": [1, 2, 3]})
capsule = source.__arrow_c_stream__()
print(type(capsule).__name__)
```

The capsule is a low-level stream handle, not a dataframe. The examples below
pass the dataframe directly so the consumer can request a fresh stream.

## PyArrow

Install `pyarrow` in the project environment to create a PyArrow table:

```python
# script
import polars as pl
import pyarrow as pa

source = pl.DataFrame({"value": [1, 2, 3]})
table = pa.table(source)
print(table.to_pydict())
```

Polars `source.to_arrow()` also returns a PyArrow table and requires PyArrow.
See [Python environment setup](python-setup.md) for installation and
[project configuration](configuration.md#code-settings) for registering
PyArrow annotations.

## pandas

With pandas 3.0 or newer and PyArrow installed, construct a pandas dataframe
from the Polars dataframe:

```python
# script
import pandas as pd
import polars as pl

source = pl.DataFrame({"value": [1, 2, 3]})
result = pd.DataFrame.from_arrow(source)
print(result)
```

Pandas currently uses PyArrow for this conversion. See
[pandas `DataFrame.from_arrow`](https://pandas.pydata.org/docs/reference/api/pandas.DataFrame.from_arrow.html).

## DuckDB

With DuckDB and PyArrow installed, query a Polars dataframe directly:

```python
# script
import duckdb
import polars as pl

source = pl.DataFrame({"value": [1, 2, 3]})
result = duckdb.sql("SELECT * FROM source WHERE value > 1")
result.show()
```

DuckDB's documented Polars input integration requires PyArrow. In the other
direction, a DuckDB relation can provide an Arrow stream to Polars without
PyArrow:

```python
# script
import duckdb
import polars as pl

relation = duckdb.sql("SELECT 1 AS value UNION ALL SELECT 2 AS value")
result = pl.DataFrame(relation)
print(result)
```

See [DuckDB's Polars integration](https://duckdb.org/docs/stable/guides/python/polars).

## Snowpark

Given a configured Snowpark `session`, convert a Polars dataframe to a PyArrow
table and create a Snowpark dataframe:

```python
# example
import polars as pl
import pyarrow as pa

source = pl.DataFrame({"value": [1, 2, 3]})
table = pa.table(source)
result = session.create_dataframe(table)
```

[Snowpark](https://docs.snowflake.com/en/developer-guide/snowpark/reference/python/latest/snowpark/api/snowflake.snowpark.Session.create_dataframe)
uploads the table to a temporary Snowflake table. This is a remote write, not
an in-memory exchange between functions.

## Limits

An Arrow C stream exchanges data within one process, not lazy query plans.
Both libraries must support the interface and the data types. The exchange may
share memory, but conversion or copying can be necessary. Use Arrow IPC for
data exchange between processes.

These examples show library interoperability, not automatic conversion between
Uptimely function calls. Functions receive upstream values unchanged and must
accept their types. Uptimely currently recognizes Polars and PyArrow frames
for runtime evaluation, not arbitrary Arrow-compatible objects.
