# Application configuration

::: uptimely.application.config
    options:
      heading_level: 2
      show_root_heading: true
      members: [ProjectConfig, ProjectSettings, PythonCodeSettings, TestSettings, Params, Paths]

## Dataframe class inspection

Additional eager and lazy dataframe classes can be configured for Python
signature inspection. Registration does not add runtime evaluation support.
See [project code settings](../guides/configuration.md#code-settings).

::: uptimely.codebase.python.dataframes
    options:
      heading_level: 2
      show_root_heading: true
      members: [DataFrameClasses]
