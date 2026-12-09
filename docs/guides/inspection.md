# Implementation inspection

During `uptimely build`, the Inspector compares each enabled Python function
used by the Spec with its declared function template. This happens after Spec
validation. Inspection metadata is stored separately and does not affect the
invocation semantics derived during plan compilation.

It checks that:

- The implementation accepts every declared argument as a keyword.
- Required implementation parameters are declared in the Spec.
- Available parameter and return annotations agree with the declared types and
  dataframe return contract.

Inspection does not execute functions or check actual dataframe contents.
Disable signature inspection per function with `validate_signature: false`
when the implementation cannot be inspected. See [Spec validation](spec-validation.md)
for declaration checks and [runtime validation](runtime-validation.md) for
checks performed during execution.
