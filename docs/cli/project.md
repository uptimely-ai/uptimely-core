# `uptimely build`

Build the generated resources for an analytics project.

```console
uptimely build [PROJECT_ROOT] \
  [--project-root PATH] [--src-path PATH] [--config CONFIG_OR_PATH] \
  [--json-spec PATH | --yaml-spec PATH] \
  [--log-level LEVEL]
```

The project directory may be given positionally or with `--project-root`, but
not both. If omitted, the current working directory is used. Every build
compiles the complete execution plan.

The command validates the complete source specification, compiles one execution
plan, and records function inspection. The active build manifest tracks these
artifacts and the bundled code.

### Options

| Option | TOML setting | Default | Purpose |
| --- | --- | --- | --- |
| `PROJECT_ROOT` | — | Current working directory | Project directory for source discovery and generated output paths. The project root and source directory are importable during the build. May be passed as `--project-root PATH` instead. |
| `--project-root PATH` | — | Current working directory | Explicit form of the project directory argument. Cannot be combined with positional `PROJECT_ROOT`. |
| `--config CONFIG_OR_PATH` | — | Root `uptimely.toml`<br>Otherwise built-in defaults | Pass a config name such as `prod` to load `config/prod.toml`, recursively overriding root `uptimely.toml`. Pass a TOML path to load that file alone without merging root settings. Relative paths resolve from the current working directory. |
| `--src-path PATH` | `code.src` | TOML setting if set<br>Otherwise the literal directory name `src` | Python source directory, relative to the project root or given as an absolute path. Overrides the configured value for this command. |
| `--json-spec PATH` | `application.json_spec` | TOML setting if set<br>Otherwise discover standard sources | Select source spec JSON. Relative paths resolve from the project root. Mutually exclusive with other source options. |
| `--yaml-spec PATH` | `application.yaml_spec` | TOML setting if set<br>Otherwise discover standard sources | Select a YAML file or directory. Relative paths resolve from the project root. Mutually exclusive with other source options. |
| `--log-level LEVEL` | — | `info` | Set Uptimely logging to `debug`, `info`, `warning`, `error`, or `critical`. Debug includes build duration, output folder, spec source, resource counts, and plan size. |

### Build logging

At the default `info` level, the build reports its major steps, including
function inspection, plan compilation, code packaging, bundle validation, and
publication. Use `--log-level debug` for detailed diagnostics and build
summary counts.

See [CLI log levels](../guides/logging.md#cli-log-levels)
for controlling diagnostic output.

### Build behavior

Building validates the Spec, imports Python function entrypoints for signature
inspection, and compiles the execution plan. It does not execute workflow
functions or sinks. Python module-level code still runs when a function module
is imported. Build only trusted project sources. A successful build replaces the
previous active bundle. Source edits do not change an existing build. Rebuild
explicitly to publish updated artifacts. If building fails, the last successful
bundle remains active.
Rebuilding after changing callable contracts, operator bindings, or descriptive
function categories regenerates the plan and inspection. It does not
execute analytical functions or sinks.
