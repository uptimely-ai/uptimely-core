# Row-context utilities

`RowContext` describes which nearby rows a calculation needs. Use it when a
function depends on earlier, later, or all rows in a profile. Declare its
requirements in the operator's YAML `row_context`.

<div class="api-reference" markdown="1">

## row_context

Import `RowContext`, `ContextExtent`, and `UNBOUNDED` from
`uptimely.spec.row_context`. These names are also re-exported by
`uptimely.row_context` for compatibility.

YAML bindings can reference the requested extent with
`$operators.@.row_context.before` and `$operators.@.row_context.after`, and
the dimension ID with `$operators.@.row_context.dimension`.

::: uptimely.spec.row_context
    options:
      heading_level: 3
      show_root_heading: true
      members: [ContextExtent, RowContext, duration_nanoseconds, UNBOUNDED, CountExtent, TimeExtent]

</div>
