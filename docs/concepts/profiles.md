# Profile

A profile defines an analytical view of observations at a particular grain and scope. The profile's logical presentation can be compiled to physical execution plan and eventually materialized as a dataset.

A profile can be identified by these attributes:

- Grain: Dimension and resolution
- Scope: What subset to include

The profile has specified set of **features**, data are atomic pieces information describing profile's analytical nature.

Logical features are modeled as computational operators. In build process, operators are compiled to function invocations that physically materialize the results.

## Profile grain

Each profile has specified grain. For example **machine telemetry** profile has machine and timestamp resolution from machine and time dimensions.

## Profile scope

Additionally, profile has **scope**. It enables including only subset of observations from the chose grain. Two profiles might have same grain, but different scope.

For example, you might have **machine telemetry for red machines** and **machine telemetry for blue machines**. This enables calculating their individual set of features.

## Features

Features are computed (often numerical) attributes describing profile's analytical output. In physical execution they are analogical to columns in a dataset.

In Uptimely framework features are globally unique across the profiles. In that sense, profile can be identified by its feature signature, but the real identity for profile comes from its grain and scope.

## Operators

A profile has operators that run functions as part of its workflow. In YAML,
`assembly` contains reads, calculations, and transformations, while `publish`
contains operators that write or export results. Both sections become operators
in Spec JSON, with a `role` indicating which section each operator came from.

Operators bind to execution functions together with argument values. A project
might have only a handful of reusable functions, but typically has more
operators that bind to them.

When the operator is computing data from another profile, an additional merge operation is required to consolidate it with the target profile.
