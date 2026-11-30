# Automated testing

Automated operator tests check that supported compute functions produce
expected results for defined input cases. The `uptimely test` command runs
these cases against the saved build and records a test report.

Each case tests an operator independently. It does not execute upstream
operators or merges. This differs from build-time validation, which checks the
Spec and its function bindings. Use `uptimely test --build` to rebuild before
testing.

See the [`uptimely test` command reference](../cli/project.md#uptimely-test)
for case format and execution details.


![Uptimely execution plan](https://uptimely-public.s3.pl-waw.scw.cloud/uptimely-demo/uptimely-core/uptimely-automated-unit-test.png)
