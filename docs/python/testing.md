# Operator tests

`TestRunner` runs isolated operator cases against a configured project's saved
build. `TestStore` reads the latest report and per-profile case details.
See [`uptimely test`](../cli/test.md) for writing cases and
[Test artifacts](../artifacts/test.md) for the saved formats.

::: uptimely.test.runner
    options:
      heading_level: 2
      show_root_heading: true
      members: [TestRunner]

::: uptimely.test.store
    options:
      heading_level: 2
      show_root_heading: true
      members: [TestStore]

::: uptimely.test.models
    options:
      heading_level: 2
      show_root_heading: true
      members: [TestReport, CaseResult]
