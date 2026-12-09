# YAML specification authoring

YAML lets you declare profiles and their data workflows without writing the
full [Spec JSON format](../artifacts/spec-index.md). Uptimely translates the
YAML into that format during a build. Python functions implement calculations
and other operations. The example project's `spec/` directory contains a
complete specification.

Select a YAML file or directory with `uptimely build --yaml-spec PATH`, or set
`application.yaml_spec` in `uptimely.toml`. Paths are relative to the project
root unless absolute. By default, source discovery also finds YAML files under
`spec/`. JSON sources remain available.

## Organize YAML files

A single YAML file can contain the entire Spec. To split it into fragments,
use a directory where each directory name and file stem becomes a Spec object
key. An `index.yaml` or `index.yml` contributes its mapping to the containing
directory without adding an `index` key.

```text
spec/
├── index.yaml
├── dimensions.yaml
├── functions.yaml  # function contracts used by compact operators
└── profiles/
    ├── pump.yaml
    └── pump/
        └── features.yaml
```

In this layout, `index.yaml` can hold root fields such as `name`.
`dimensions.yaml` contributes the `dimensions` mapping.
`profiles/pump.yaml` contributes `profiles.pump`, and
`profiles/pump/features.yaml` contributes `profiles.pump.features`.

Fragments merge recursively. Repeated identical values are allowed, while
conflicting values report their Spec path and source files. Arrays are treated
as whole values and are not concatenated. Validation runs on the combined
document, so each fragment does not need to be a valid Spec by itself. Index
files are processed first, followed by other files in path order. Both `.yaml`
and `.yml` extensions are supported. Since `index` identifies directory-level
fields, put a resource named `index` inside a surrounding mapping instead of
naming its file `index.yaml`.

## Declare profile work

Each profile can define `assembly` and `publish` mappings. Put reads,
calculations, and transformations that prepare profile data in `assembly`.
Use `publish` for calls that write or export results. Both sections contain
operator declarations with the same syntax and are included in the profile's
execution plan. They become entries in the profile's `operators` map in Spec
JSON with a `role` matching the YAML section. Assembly operators produce
profile features, and publish operators can refer to those features.

For example, this profile aggregates telemetry and writes the result:

```yaml
name: Telemetry by Hour
seed: aggregate_telemetry
grain: [machine_dimension.machine, machine_timestamp.hour]
assembly:
  aggregate_telemetry:
    function: pump_analytics:aggregate
    args:
      aggregations:
        "$input.bearing_temperature": max
      dimensions: [pump_id, hour]
      rename:
        bearing_temperature: "$output.bearing_temperature_hour_max"
publish:
  write_hourly_summary:
    function: pump_io:write_file
    args:
      features: ["$input.bearing_temperature_hour_max"]
      output: "$paths.hourly_summary_output"
```

Profiles can declare `grain`, `relations`, and `order` using
`dimension.resolution` strings. An order string means ascending order. Use the
full object form to declare descending order.

## Bind operators and functions

The `function` value names a function ID declared under the top-level
`functions` mapping. Each function declaration provides its Python entrypoint,
return contract, and complete argument contract. Use an empty `args: {}` for a
function with no arguments. YAML loading uses these declarations without
importing the entrypoint. Project builds perform signature inspection as a
separate validation stage.
Declare an optional argument with `required: false`; an omitted argument is not
passed to the callable, allowing the implementation to use its default.
Function and argument descriptions are declarative metadata and do not depend
on Python docstrings. Explorer prefers declared descriptions and uses
docstring parameter descriptions only when an argument has no declaration.

Use `$input.<feature>` to refer to an input feature in an argument value or
mapping key. A mapping key passes the feature ID to the function, as in the
`aggregations` example. Use `$output.<feature>` in an argument value to declare
an output feature. Uptimely derives the operator's feature interface from
these references and creates output feature declarations when needed. Add
feature metadata under `features` to provide descriptions, types, or units.

Use `inputs` or `outputs` to provide complete explicit feature lists when they
cannot be inferred from argument references. For example, a function that
reads data internally can declare its feature dependencies with `inputs`. An
explicit list replaces inference for that side of the interface.

Uptimely infers the dataframe argument from the input features' owning
profile. Every non-key input feature must belong uniquely to the same profile.
Inference considers features from both sections and does not depend on
declaration order. The function contract must declare one dataframe argument.

Bind the dataframe explicitly in `args` if there are no non-key input features,
their owners are missing or ambiguous, or the dataframe argument cannot be
identified:

```yaml
args:
  dataset: "$profiles.pump_telemetry.dataset"
```

Use `"$profiles.@.dataset"` to refer to the current profile. Explicit `input`
bindings are also supported, with `input: '@'` selecting the current profile.
Set `merge: default` to merge a fragment by grain. For a custom merge, provide
its `function` and `args` under `merge`. `row_context` uses the same fields as
the Spec JSON operator. Set `is_workflow: true` for an opaque workflow without
dataframe inputs, a dataframe result, or a merge. Function categories are
descriptive and do not select workflow behavior. Full JSON-shaped operator
declarations are supported alongside the concise YAML form.

## Values and references

The loader uses YAML 1.2 safe parsing. It rejects duplicate mapping keys,
non-string keys, non-finite numbers, recursive aliases, and values outside the
JSON data model. Quote dates that should be strings. YAML anchors and aliases
work within one file, not across files.

Use the existing [Spec selectors](../artifacts/spec-selectors.md) for
references to datasets, parameters, and paths. Uptimely interprets selectors,
not YAML. Keep runtime configuration in `uptimely.toml`.

Python code can load YAML with `uptimely.spec.yaml.load_spec(path)`. The
returned document uses the same models and semantic validation as a JSON Spec.
Concise operator declarations import their function entrypoints while loading,
so only load trusted project code.
