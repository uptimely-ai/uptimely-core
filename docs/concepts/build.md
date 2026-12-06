# Build

A build reads a Spec, validates it, inspects implementation bindings, and
compiles an execution plan. The resulting bundle contains files that Explorer,
the Engine, and external frameworks can consume.

## Build sequence

1. Load and structurally parse the Spec.
2. Run Spec semantic validation.
3. Inspect enabled function bindings and validate implementation signatures
   against their declarative function templates.
4. Compile the validated Spec and inspected metadata into an execution plan.
5. Package the implementation and publish the build artifacts.

## Build manifest

Basic build information such as artifact paths.

Example of produced build artifacts:

![Uptimely execution plan](https://uptimely-public.s3.pl-waw.scw.cloud/uptimely-demo/uptimely-core/uptimely-artifacts.png)

## Spec serialization

YAML Specs are translated into the JSON document model during loading. JSON
Specs are loaded directly. The build bundle stores the resulting JSON document.

## Operator compilation to invocations

The build invokes the compiler after Spec validation and binding inspection.
The compiler converts operator declarations into physical invocations and does
not perform implementation inspection.

## Explorer data

Explorer prepares views from the saved Spec, execution plan, and inspection
data. Function docstrings from the inspection are used to show code
documentation.
