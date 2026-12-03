---
hide:
  - toc
---

# Spec documents {#spec}

`uptimely.spec` loads, validates, and writes Spec documents. The
compiler turns a Spec into an execution plan.

The [spec format reference](../artifacts/spec-index.md) describes the
contract. Declare Specs in [YAML](../guides/yaml-authoring.md) or JSON. See
[feature graphs](feature-graph.md) for feature dependency analysis.

<div class="api-reference" markdown="1">

## Modules

| Module or subpackage | Purpose |
| --- | --- |
| [api](spec-api.md) | Load a Spec document. |
| [model](spec-model.md) | Work with Spec document types. |
| [serialization](spec-serialization.md) | Write a Spec as JSON. |
| [validation](spec-validation.md) | Check a Spec and read validation errors. |
| [YAML authoring](../guides/yaml-authoring.md) | Declare a Spec in YAML files. |
| [Feature graphs](feature-graph.md) | Inspect feature dependencies. |

## Working with spec

See [Python API examples](../guides/python-api-examples.md) for loading,
compilation, and validation examples.

</div>
