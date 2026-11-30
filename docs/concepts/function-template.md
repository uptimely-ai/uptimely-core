# Function templates

Spec contains function templates that are sometimes called also as "signatures".

The function templates are like a catalog of logical functions that are required for the operators in the project. Function templates are an abstraction layer that makes it possible change programming language and implementation without changing the specification.

## Function template example

Function template definition consists of the function entrypoin, return type and argument types.

The catalog maps each template ID to its Python entrypoint and contract:

```json
{
  "optimizer": {
    "entrypoint": "analytics_module:python_optimizer",
    "returns": "dataframe",
    "args": {
      "dataset": {"type": "dataframe"},
      "objective": {"type": "string"},
      "max_iterations": {"type": "integer"}
    }
  }
}
```

## Function implementation

Each function template eventually needs to have corresponding function implementation in the codebase. Currently Uptimely Core only supports Python functions.
