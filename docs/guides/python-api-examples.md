# Python API examples

Load or convert a Spec with the [API](../python/spec-api.md). The module-level
helpers are also available as `uptimely.spec.load_spec` and
`uptimely.spec.from_python`.

## Loading and conversion

Loading and conversion validate the Spec by default. Compile it when you need
an execution plan.

Pass `validate=False` to `load_spec()` or `from_python()` to defer declaration
checks. Document structure and Python declaration checks still run. Do this
only when you will validate or compile the Spec before using it.

```python
# example

from uptimely import spec

document = spec.load_spec("spec.json")
```

## Validate a document

To run validation directly, defer validation while loading, then call
`validate_spec(document)`.

```python
# example

from uptimely import spec
from uptimely.spec.validation import validate_spec

document = spec.load_spec("spec.json", validate=False)
validate_spec(document)
```

## Compile and serialize a plan {#compiler-and-plans}

The compiler turns a loaded Spec into an execution plan. The engine runs that
plan. Use [`Uptimely`](../python/application.md) to build the complete project bundle.

```python
# example

from uptimely import compiler, plan, spec

document = spec.load_spec("spec.json")
execution_plan = compiler.Compiler().compile(
    document,
    features=["health_signal_normalized"],
)
plan.export_json(execution_plan, "execution_plan.json")
```

See [Spec validation](../python/spec-validation.md#spec-validation)
for declaration checks, [Binding inspector](../python/inspector.md)
for implementation checks, and
[Execution plan versioning](../artifacts/execution-plan.md#versioning)
for compatibility and rebuild requirements.

## Execute analytics in Python {#execution-engine}

`Engine` runs a project's saved build bundle. It returns the resulting dataframes
and records a preview, logs, and run metadata under `artifacts/run/`.

```python
# example

from uptimely import application

app = application.Uptimely()
result = app.run()
```

Pass `validate=True` to check analytical contracts during execution. See
[runtime validation](runtime-validation.md) and
[run artifacts](../artifacts/run.md) for details.

## Read a saved run

Use `RunStore` to read the latest run without running the project. This example
reads the `pump` profile from the example project's saved run:

```python
# example

import pathlib

from uptimely import run

store = run.RunStore(pathlib.Path("example"))
manifest = store.read_manifest()
sample = store.read_preview("pump", run_id=manifest.run_id)
```

See the [Saved runs reference](../python/engine-runs.md)
for run consistency checks and storage interfaces.
