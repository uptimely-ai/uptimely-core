# Execution engine

An `Engine` executes the plan in a validated build bundle. It calls the Python
functions named by the plan and returns dataset aliases and execution details.
It does not compile a Spec or read project configuration files.

Use `Uptimely.run()` or `Uptimely.create_engine()` to apply project
configuration. When constructing an `Engine` directly, supply its
[configuration](engine-config.md), parameters, and paths explicitly.

The built-in Engine supports plans that require the `polars` backend. See
[dataframe backends](engine-backends.md) and the [execution overview](../concepts/engine.md).

::: uptimely.engine.engine
    options:
      heading_level: 2
      show_root_heading: true
      members: [Engine]
