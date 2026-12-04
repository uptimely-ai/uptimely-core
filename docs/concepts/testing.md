# Automated testing

Automated operator tests compare a compute function's result with expected
data for defined input cases. Each case runs independently against a saved
build, without executing upstream operators or merges.

Only dataframe-producing compute bindings are supported. Reader, writer, and
workflow cases are not supported. Tests execute Python code without sandboxing.

Output rows are compared in order, ignoring column order and dataframe types,
with Polars' default floating-point tolerance. An empty expected result checks
for no rows, not column names or types.

Unlike automated tests, build-time validation checks the Spec and its function
bindings.

See the [automated tests guide](../guides/automated-tests.md) for case format
and usage.

![Uptimely execution plan](https://uptimely-public.s3.pl-waw.scw.cloud/uptimely-demo/uptimely-core/uptimely-automated-unit-test.png)
