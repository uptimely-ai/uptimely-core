# Operator bindings and function returns

These modules provide shared types used when describing and checking a Spec.

## Function returns

`ReturnRole` describes function return contracts. `RETURN_DATAFRAME`,
`RETURN_NONE`, and `RETURN_ANY` provide their corresponding values.

## Operator bindings

`OPERATOR_BINDINGS` describes the required `compute` binding and the optional
`merge` binding. Dataframe counts are independent of logical feature dependencies.

::: uptimely.spec.operator_bindings
    options:
      heading_level: 2
      show_root_heading: false
      members:
        - BindingContract
        - BindingKind
        - PrimaryBindingKind
        - OPERATOR_BINDINGS
