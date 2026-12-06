# Spec validation

Spec validation checks that declarations are structurally valid and
consistent before they are compiled into an execution plan.

In Python, loading a Spec validates it by default:

```python
# example

from uptimely import spec

document = spec.load_spec("spec.json")
```

The CLI validates the source Spec during `uptimely build`. The `run`, `test`,
and `explore` commands validate the saved build's Spec, or the source Spec
when used with `--build`. `feature-graph` validates its supplied or saved Spec.

## Dimensions, profiles, and features

| Area | Checks |
| --- | --- |
| Dimension resolutions | Parents exist in the same dimension and their ancestry has no cycles. |
| Profile IDs | IDs are unique and match their declaration keys. |
| Grain | Dimensions and resolutions exist. Each dimension appears at most once and dataframe keys are distinct. |
| Relations | Dimensions and resolutions exist. Relation columns are distinct from each other, grain keys, and features. |
| Order | Resolutions are unique and selected by the profile grain. |
| Feature ownership | Each non-dimension feature has a unique owner. |
| Seed | The seed references an operator in the profile that initializes it with a dataframe. It cannot merge, consume its own target dataframe, or use a nullable dataframe input. Other source operators must merge rather than replace the seed. |

## Functions and bindings

| Area | Checks |
| --- | --- |
| Functions | IDs are nonempty, return contracts are supported, and compute and merge function references resolve. |
| Arguments and selectors | Bindings supply required arguments and only declared argument names. Selector values have compatible declared argument types and metadata selectors resolve to declared resources and attributes. |
| Dataframe arguments | Compute bindings have zero or one dataframe argument and merge bindings have two. Dataframe references are top-level arguments. |
| Merges | The dataset references the current profile and is nullable. The fragment references the operator's computed fragment and is non-nullable. Merge functions and compute functions used with a merge return dataframes. Merge bindings cannot reference features. |
| Workflows | Workflow bindings cannot bind dataframe inputs, declare a dataframe result, or use a merge. |
| Default merge | Declarations cannot conflict with the builtin default merge function when it is used. |

## Operator inputs and outputs

| Area | Checks |
| --- | --- |
| References and interfaces | Referenced profiles, dimensions, and features exist. Feature interfaces contain features rather than identifier or relation columns. |
| Dataframe and feature inputs | Dataframe arguments select declared profile data. Feature inputs belong to the appropriate source profile and match the bound dataframe. A dataframe-producing operator cannot declare feature inputs without a dataframe source. |
| Grain relationships | Matching keys occur in the grain of each participating profile. Source and target grains have a supported inferred relationship. When the target grain is finer, the operator uses a feature from the lower-dimensional source. When it is coarser, features belong to one foreign source profile, target grouping keys and dimensions exist in that source, referenced source features and dimensions belong to it, and the operator produces a non-dimension feature. |
| Outputs | Output names are nonempty and outputs belong to the target profile. Dataframe-producing operators declare outputs where required, while nonproducing operators cannot declare feature outputs. Calculated outputs cannot collide with grain keys. |
| Producers and selectors | A non-dimension feature cannot have multiple producers. A current-feature selector cannot be ambiguous for a multi-output calculation. |
| Row context | The context dimension belongs to the input profile and has a type appropriate to the requested measure. Directional context requires profile order and places its context dimension in that order. |
| Dependencies | Dependencies between feature-producing operators contain no cycles. |

## Failures and warnings

Validation stops on the first error. Semantic errors are reported as
`ValueError`, sometimes as a `SpecError` with a rule code and declaration path.
A declared profile feature without a producer emits a warning rather than
failing validation.

Spec validation does not inspect Python implementation signatures or check
actual dataframe contents. [Implementation inspection](inspection.md) checks
enabled function bindings. [Runtime validation](runtime-validation.md) checks
dataframes and results during execution.
