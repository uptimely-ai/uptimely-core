# Spec reuse

Consider having foundational calculations that repeat in almost every data science project. For example: Whatever you calculate, you always need to first derive information about maintenance periods.

This needs to be done from data center pump measurements, because maintenance data is not integrated or is unreliable. The calculation logic varies by pump category, so you don't want to do this again in every project.

## Pattern 1: Persist in between

The "trivial" approach is to create a standalone project for maintenance detection only. The results are materialized to storage that other projects can read the results from.

In most cases this is by far the easiest solution to implement - but maybe not to maintain.

Even if this sounds simple, Uptimely profiles might be helpful abstraction to get calculations right. Also, the Uptimely Explorer gives everyone up-to-date view on the calculation logic and documentation out of the box. Pretty much all analytical use cases in the whole organization become dependent on these results, so the interface must be seamless.

One possible downside is time penalty from extra write and read to database compared to calculating in-memory. Depending on the setup, two separate processing pipelines might have delays in between.

<div class="project-flow project-flow-data" role="img" aria-label="Multiple projects consume maintenance results from a database">
  <section class="project-box"><h4>Maintenance project</h4><div class="calculation-box">Maintenance detection</div></section>
  <b aria-hidden="true">&#8594;</b>
  <div class="project-box">Database</div>
  <b aria-hidden="true">&#8594;</b>
  <div class="project-boxes">
    <section class="project-box"><h4>Data science project 1</h4><div class="calculation-box">Neural network</div></section>
    <section class="project-box"><h4>Data science project 2</h4><div class="calculation-box">Clustering algorithm</div></section>
  </div>
</div>

## Pattern 2: Reuse the build

What if a data scientist needs a variation of the maintenance detection to get their neural networks right?

Or what if they notice that something smells wrong in the maintenance detection and need to verify without being dependent on other project or team?

In this case it is not enough to have just the maintenance detection results, but reusable calculations are needed. Both the functions, but also their argument bindings. You don't want to spend a week writing hundreds of lines of Python or SQL just to filter maintenance events from the data.

If the maintenance detection was created by Uptimely, it could publish its build artifacts to shared file storage.

Any other person or team can access the full chain of analytical operators and run it as they wish.

<div class="project-flow project-flow-data" role="img" aria-label="Multiple projects reuse maintenance detection from a published build">
  <section class="project-box"><h4>Maintenance project</h4><div class="calculation-box">Maintenance detection</div></section>
  <b aria-hidden="true">&#8594;</b>
  <div class="project-box">Published build</div>
  <b aria-hidden="true">&#8594;</b>
  <div class="project-boxes">
    <section class="project-box"><h4>Data science project 1</h4><div class="calculation-box">Modified maintenance detection</div><div class="calculation-box">Neural network</div></section>
    <section class="project-box"><h4>Data science project 2</h4><div class="calculation-box">Maintenance detection</div><div class="calculation-box">Clustering algorithm</div></section>
  </div>
</div>

Keep the calculations in an importable Python module such as
`code/functions.py`:

```python
import polars as pl


def read_values() -> pl.DataFrame:
    return pl.DataFrame(
        {
            "id": [1, 2],
            "value": [10, 20],
        }
    )


def intermediate_step(
    dataset: pl.LazyFrame,
    value: str,
    output: str,
) -> pl.LazyFrame:
    return dataset.with_columns((pl.col(value) / 20).alias(output))


def derive_maintenance(
    dataset: pl.LazyFrame,
    intermediate: str,
    output: str,
) -> pl.LazyFrame:
    return dataset.with_columns((pl.col(intermediate) > 0.5).alias(output))
```

Save the maintenance detection specification as `spec/index.yaml` in the shared
project.

```yaml
name: Analytics Specification
dimensions:
  measurement_id:
    resolutions:
      measurement_id:
        key: id
        type: integer
profiles:
  telemetry:
    grain: [measurement_id.measurement_id]
    seed: read_values
    assembly:
      read_values:
        function: functions:read_values
        outputs: [value]
      intermediate_step:
        function: functions:intermediate_step
        args:
          dataset: "$profiles.@.dataset"
          value: "$input.value"
          output: "$output.intermediate_result"
      is_maintenance:
        function: functions:derive_maintenance
        args:
          dataset: "$profiles.@.dataset"
          intermediate: "$input.intermediate_result"
          output: "$output.is_maintenance"
```

The build artifacts are created from command line:

```sh
uptimely build
```

Then the files need to be published to accessible storage location.

The Python modules referenced by its spec must also be importable, for example through an
installed package containing the shared implementation code.

When the functions are stored in the project's `code/` directory, add this to
`uptimely.toml` so the build can import them:

```toml
[code]
src = "code"
```

From the consuming project's root, load the spec and remove both the
`is_maintenance` operator and its feature
declaration. Save the edited spec temporarily to `spec.json`,
build it, and run its engine:

```python
# example

import uptimely as up


spec_definition = up.load_spec("shared-build/spec.json")
telemetry = spec_definition.profiles["telemetry"]
del telemetry.operators["is_maintenance"]
del telemetry.features["is_maintenance"]

updated_doc = "spec.json"
up.write_document(spec_definition, updated_doc)

app = up.Uptimely()
build = app.build(json_spec=updated_doc)
result = app.create_engine(build).run()

print(result.datasets["telemetry"])
```

The result contains `id`, `value`, and `intermediate_result`, without calculating
`is_maintenance`. The shared spec stays unchanged.

Now the data scientist can use the intermediate results for their work.
