# Configuration file format

Uptimely project configuration files use TOML. The
[example project's `uptimely.toml`](https://github.com/uptimely-ai/uptimely-core/blob/main/example/uptimely.toml)
shows a complete configuration.

All tables and settings are optional. Omitted settings use their defaults.
Unknown tables and settings are rejected, except for user-defined entries in
`[paths]` and `[params]`.

## Top level settings

The file supports these top-level tables:

| Table | Contents |
| --- | --- |
| `[application]` | Optional specification source settings. |
| `[code]` | Project code language, source directory, and requirements definition location. |
| `[engine]` | Engine preview settings. |
| `[test]` | Project test folder. |
| `[paths]` | A flat table of path strings. |
| `[params]` | A flat table of scalar values. |

## All settings

Below is the full configuration file reference.

| Setting | TOML value | Default or constraint |
| --- | --- | --- |
| `application.python_spec` | String | Nonempty `MODULE:ATTRIBUTE` entrypoint. Mutually exclusive with other source settings. |
| `application.json_spec` | String | Nonempty project-root-relative or absolute JSON file path, or directory containing `spec.json`. Mutually exclusive with other source settings. |
| `application.yaml_spec` | String | Nonempty project-root-relative or absolute YAML file or directory. Mutually exclusive with other source settings. |
| `code.language` | String | Code language. Only `"python"` is supported and it is the default. |
| `code.requirements` | String | Nonempty project-root-relative or absolute requirements definition file. If omitted, discover `requirements/pyproject.toml`, otherwise extract static Python requirements from the root `pyproject.toml` when available. Overridden by the `requirements_file` argument to `Uptimely.build()`. |
| `code.src` | String | Nonempty project-root-relative or absolute source directory used when building. Falls back to `"src"` when omitted. If the directory exists, its contents are copied into the active build. |
| `code.dataframes.eager` | Array of strings | Additional eager dataframe classes as dotted Python import paths. Default: `[]`. `polars.DataFrame` is always recognized. |
| `code.dataframes.lazy` | Array of strings | Additional lazy dataframe classes as dotted Python import paths. Default: `[]`. `polars.LazyFrame` is always recognized. |
| `test.path` | String | Nonempty project-root-relative or absolute test directory. Default: `"tests"`. |
| `engine.preview_rows` | Integer | Positive integer. Default: `5`. |
| `[paths]` entries | String | Flat table. Keys must match `[A-Za-z_]\w*`. Relative values resolve against the project root. Default: empty table. |
| `[params]` entries | String, integer, float, or boolean | Flat table with keys matching `[A-Za-z_]\w*`. Floats must be finite. Default: empty table. |

TOML dates, arrays, and nested tables are not accepted as parameter values.
TOML has no `null` value. Omit an optional setting to use its default.

Dataframe classes must be importable during a build and cannot be registered
as both eager and lazy. Registration enables annotation recognition, not
runtime evaluation of an arbitrary dataframe class.

For loading, precedence, and runtime behavior, see
[Configure a project](../guides/configuration.md).

Standalone build APIs accept a `uptimely.project.config.CodeSettings` object
through their `code` argument. Set the code language, definition path, and source
path on that object.
