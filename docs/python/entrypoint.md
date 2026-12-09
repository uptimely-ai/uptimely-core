# Python entrypoints

An entrypoint identifies a function with `"module.path:function_name"`.
The function can come from bundled project source or an installed package.
Its dependencies must be available in both the build and runtime environments.
During project builds, the [Binding inspector](inspector.md) checks function
signatures and the engine loads the function when it runs. The compiler does
not inspect implementations or use their signatures to derive invocation
semantics.

Define reusable return, argument, and category metadata in the Spec's
`functions` section. Specs that reference these functions are authored in YAML
or JSON.

```python
# example
from uptimely.codebase.python import entrypoint


def calculate() -> None: ...


implementation = entrypoint.Entrypoint("my_package.calculations:calculate").load()
```

```yaml
# example
functions:
  calculate:
    category: calculate
    returns: none
    entrypoint: my_package.calculations:calculate
    args: {}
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
