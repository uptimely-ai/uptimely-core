# Compiler

`Compiler` expands a validated Spec into invocation nodes, derives their
execution semantics, and orders them by dependency. A feature selection can
limit the resulting graph to the requested outputs and their prerequisites.

::: uptimely.compiler.compiler
    options:
      heading_level: 2
      show_root_heading: true
      members: [Compiler]

::: uptimely.compiler.graph
    options:
      heading_level: 2
      show_root_heading: true
      members: [InvocationGraph, InvocationNode]

::: uptimely.compiler.semantics
    options:
      heading_level: 2
      show_root_heading: true
      members: [InvocationSemanticsBuilder]
