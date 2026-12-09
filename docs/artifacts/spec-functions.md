# Spec functions and arguments

## Functions

Each function declaration names an implementation, its return contract, and
the arguments it accepts. Operators reuse these declarations with different
bindings, feature dependencies, and target profiles. A descriptive category
groups functions but does not determine execution.

Functions are expressed as objects keyed by globally unique function
identifiers.

| Field | JSON type | Required | Default | Meaning |
| --- | --- | --- | --- | --- |
| `name` | string or null | No | Generated from the function identifier | Human-readable display name. |
| `category` | string or null | No | `null` | Optional descriptive grouping. It does not change how the function is called or what it returns. |
| `returns` | string | Yes | N/A | Result type: `dataframe`, `none`, or `any` when the result is ignored. |
| `entrypoint` | string | Yes | N/A | Reference used to locate the function implementation. |
| `validate_signature` | boolean | No | `true` | Whether build-time inspector checks the implementation signature. |
| `args` | object | No | `{}` | Argument definitions keyed by argument name. |
| `description` | string or null | No | `null` | Explanation of the function. |

Selectors not accepted as values.

When enabled, binding inspection checks that the implementation accepts the
declared arguments as keywords, has no undeclared required parameters, and that
any available parameter and return annotations are compatible. The build saves
implementation details in `inspection.json` separately from the execution plan.
Compilation derives invocation semantics from Spec declarations and does not
use inspected signatures. Explorer displays signature details saved during the
build. Inspection does not verify calculated results. Dataframe input and
output counts are derived from function declarations for Explorer presentation
and are not stored in the Spec. See
[Function contracts](../concepts/functions.md#functions-and-contracts) for the signature mapping,
and the [Compiler](../concepts/compiler.md) page for validation details.

YAML function declarations provide the entrypoint, return contract, and
argument definitions directly. YAML loading does not import entrypoints to
infer this metadata. Project builds inspect the entrypoints separately.

### Arguments

The `args` object lists the types of values a function accepts. A dataframe
argument passes a dataframe value. Other arguments may pass identifiers,
feature names, or resource settings. Each dataframe argument must be connected
to a dataset in the operator declaration.

| Field | JSON type | Required | Default | Meaning |
| --- | --- | --- | --- | --- |
| `type` | string | Yes | N/A | Argument type expression. |
| `required` | boolean | No | `true` | Whether every binding must supply the argument. |
| `description` | string or null | No | `null` | Explanation of the argument. |

Selectors not accepted as values.

Argument definitions are keyed by argument name in the function's `args`
object. An optional argument is omitted from the function call when it is not
bound, allowing the implementation to use its default. When signature inspection
is enabled, an optional argument must not be a required Python parameter.

### Argument Types

Common argument type expressions are:

| Type | Meaning |
| --- | --- |
| `string` | String value. |
| `column_name` | String naming a dataframe column. Implementations still receive a string. |
| `integer` | Integer value. |
| `float` | Floating-point value. |
| `boolean` | Boolean value. |
| `dataframe` | Dataframe input. |
| `dataframe | null` | Nullable dataframe input, used for a merge's initial dataset. |
| `array` | Collection value. |
| `object` | Dictionary value. |

Homogeneous collections use recursive type expressions:

```json
{
  "args": {
    "dataset": {"type": "dataframe"},
    "column": {"type": "column_name"},
    "window": {"type": "string"},
    "output": {"type": "string"},
    "partition_by": {"type": "array[column_name]"},
    "limits": {"type": "object{str: float}"}
  }
}
```

Use plain `array` or `object` for heterogeneous or unspecified contents.
Argument types describe values passed to a function, not which features it
uses.
Nested expressions such as `object{str: array[string]}` are supported.
`column_name` can also be used inside homogeneous arrays and object values.
It describes the argument's meaning and does not check whether that column is
present in a dataframe.
