# Engine configuration

`EngineConfig` controls runtime engine settings. Its `preview_rows` value sets
the default maximum number of rows saved in each profile preview. The default
is `5`, and the value must be a positive integer.

Project-level settings are applied when using `Uptimely.run()` or
`Uptimely.create_engine()`. Constructing `Engine` directly does not load
`uptimely.toml`, so pass an `EngineConfig` explicitly when needed. A call to
`Engine.run(preview_rows=...)` can override the configured preview limit.
See [project engine settings](../guides/configuration.md#engine-settings) for
the TOML option.

::: uptimely.engine.config
    options:
      heading_level: 2
      show_root_heading: true
      members: [EngineConfig]
