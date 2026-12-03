# Python entrypoints

An entrypoint identifies a function with `"module.path:function_name"`.
The function can come from bundled project source or an installed package.
Its dependencies must be available in both the build and runtime environments.
Uptimely inspects function signatures before compilation and loads the function
when the engine runs. Signature inspection is performed by the independent
[Binding inspector](inspector.md), not by the compiler.

Python calculation functions can use `uptimely.function` to attach reusable
return, argument, and category metadata. Specs that reference these functions
are authored in YAML or JSON.

```python
# example
from uptimely import function
from uptimely.codebase.python import entrypoint


@function(category="calculate")
def calculate() -> None: ...


implementation = entrypoint.Entrypoint("my_package.calculations:calculate").load()
```

Loading an entrypoint imports and runs the referenced module. Only load code
you trust. Use `PackageOrigin` to inspect installed package information
without importing the function module.

The `uptimely.codebase.python.entrypoint` module re-exports the entrypoint,
signature, and provenance types documented together below.

::: uptimely.codebase.python.entrypoint
    options:
      heading_level: 2
      show_root_heading: true
      members:
        - DisplaySignature
        - Entrypoint
        - Function
        - Module
        - PackageOrigin
        - Signature
        - SourceOrigin
        - TypeAnnotation

::: uptimely.codebase.python.functions
    options:
      heading_level: 2
      show_root_heading: true
      members:
        - function
