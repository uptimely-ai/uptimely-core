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
| Select features for a project build | [Builds and bundles](build.md#feature-selection) |
| Inspect Spec bindings against implementations | [Binding inspector](inspector.md) |
| Compile a Spec | [Compiler](compiler.md) |
| Inspect and serialize execution plans | [Models](plans-models.md) and [serialization](plans-serialization.md) |
| Run analytics | [Execution engine](engine.md) |
| Configure run previews | [Engine configuration](engine-config.md) |
| Use supported dataframe values | [Dataframes](engine-dataframes.md) |
| Review dataframe operations | [Backends](engine-backends.md) |
| Combine profile fragments | [Library merge functions](library.md) |
| Serve project tools over MCP | [MCP server](mcp.md) |
| Run operator tests and read saved reports | [Operator tests](testing.md) |
| Read saved run metadata and previews | [Saved runs](engine-runs.md) |
| Inspect feature dependencies | [Feature graphs](feature-graph.md) |
| Prepare, serve, or export Explorer data | [Explorer](explorer.md) |
| Read local or S3 files | [Storage](storage.md) |
| Use row windows in calculations | [Row-context utilities](row-context.md) |
| Review shared argument and operator types | [Operator bindings](operator-bindings.md), [argument types](argument-types.md), and [selectors](reference-selectors.md) |

The package root also exports common entrypoints such as `Uptimely`, `Compiler`,
`Engine`, `ExecutionPlan`, `FeatureGraph`, and `function`. CLI commands and MCP
tool arguments have separate references.

For a complete example, see the
[repository examples](https://github.com/uptimely-ai/uptimely-core/tree/main/example).
The [application](../concepts/application.md) and
[project](../concepts/project.md) overviews explain how the packages work
together.
