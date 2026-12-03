---
hide:
  - toc
---

# Python API reference

Find Python interfaces for loading, building, and running analytics. The
reference pages show the public classes and functions, grouped by package.

| Need | Reference |
| --- | --- |
| Load, validate, and write a Spec | [Spec](spec.md) |
| Add reusable metadata to Python functions | [Python entrypoints](entrypoint.md) |
| Resolve project paths, sources, and Python imports | [Project paths and Spec sources](project.md) |
| Work with a configured project | [Application object](application.md) |
| Build or load a project bundle | [Builds and bundles](build.md) |
| Inspect Spec bindings against implementations | [Binding inspector](inspector.md) |
| Compile a Spec | [Compiler](compiler.md) |
| Inspect and serialize execution plans | [Models](plans-models.md) and [serialization](plans-serialization.md) |
| Run analytics and read results | [Execution engine](engine.md) |
| Run operator tests and read saved reports | [Operator tests](testing.md) |
| Read saved run metadata and previews | [Saved runs](engine-runs.md) |
| Inspect feature dependencies | [Feature graphs](feature-graph.md) |
| Prepare Explorer data | [Explorer](explorer.md) |
| Load Python functions | [Python entrypoints](entrypoint.md) |
| Read local or S3 files | [Storage](storage.md) |
| Use row windows in calculations | [Row-context utilities](row-context.md) |
| Review shared argument and operator types | [Operator bindings](operator-bindings.md), [argument types](argument-types.md), and [selectors](reference-selectors.md) |

Common classes are available from `uptimely`, including `Uptimely`, `Compiler`,
and `Engine`. Spec document models are in `uptimely.spec.model`. CLI commands
and MCP tools have separate references.

For a complete example, see the
[repository examples](https://github.com/uptimely-ai/uptimely-core/tree/main/example).
The [application](../concepts/application.md) and
[project](../concepts/project.md) overviews explain how the packages work
together.
