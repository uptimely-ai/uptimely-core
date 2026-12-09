# Binding inspector

The binding inspector compares a validated Spec with Python implementation
signatures. It is separate from plan compilation.

It checks that implementations accept declared arguments as keywords, that
required parameters are declared, and that available argument and return
annotations agree with the function contract.

The build package uses this inspector to validate implementations and stores
the resulting metadata separately from the execution plan. Inspection does not
provide inputs to plan compilation.

`BindingsInspection.inspect` inspects the functions used by a Spec.
`BindingInspection` checks an individual function contract against its signature.

::: uptimely.inspector.bindings
    options:
      heading_level: 2
      show_root_heading: true
      members: [BindingsInspection, BindingInspection]
