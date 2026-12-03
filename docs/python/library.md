# Library merge functions

`merge_by_grain` is the built-in Polars merge function. Compiled calls provide
declared relation keys in `key_columns`, allowing lower-grain fragments to
join on shared keys instead of becoming Cartesian products.

Fragments at the target grain use a full join, subset-grain fragments
broadcast with a left join, and fragments without keys use a cross join.
When no dataset exists yet, the first fragment must carry the target's full
identifier set. Arrow inputs are converted to Polars, and the merge returns a
Polars frame.

Use a custom merge function when the built-in behavior does not fit. See
[Dataframes](engine-dataframes.md) for supported frame values.

::: uptimely.library.merge.polars
    options:
      heading_level: 2
      show_root_heading: true
      members: [merge_by_grain]
