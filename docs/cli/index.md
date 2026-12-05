# Command-line reference

The `uptimely` command provides project utilities for downloading examples,
building project bundles, testing operators, inspecting feature dependencies,
running analytics workflows, and serving or exporting the Analytics Explorer.

Commands use one top-level command followed by its arguments. Project-specific
commands accept an optional project directory immediately after the command
name, such as `uptimely build example`. If omitted, the current working
directory is used. `--project-root PATH` is also supported as an explicit
alternative. Do not pass both forms.

Run `uptimely --help` or `uptimely <command> --help` to see the options
available in an installed version.

`--config` is available on `build`, `test`, `run`, and `explore`. For
`explore`, it applies only when `--build` is used. Log-level options are
available on `build`, `test`, `run`, and `feature-graph`.

Each command reference lists an option's default and matching `uptimely.toml`
setting, if one exists. A dash means there is no corresponding setting. If both
the TOML setting and Default cells are blank, the argument is required.

See [Inspect logs and diagnose failures](../guides/logging.md)
for console output and error details.

<div class="api-reference" markdown="1">

## Command map

| Command | Purpose |
| --- | --- |
| [`uptimely example`](examples.md) | Download runnable example projects. |
| [`uptimely build`](project.md) | Build and publish a complete active bundle. |
| [`uptimely test`](test.md) | Run project operator cases against the saved build. |
| [`uptimely run`](engine.md) | Run an analytics workflow. |
| [`uptimely explore`](explorer.md) | Preview the Analytics Explorer. |
| [`uptimely export`](export.md) | Export a static Explorer site. |
| [`uptimely feature-graph`](spec.md) | Inspect feature dependencies. |

</div>
