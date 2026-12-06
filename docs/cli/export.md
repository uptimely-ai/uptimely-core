# `uptimely export`

Export the packaged HTML, CSS, JavaScript, current build views, and latest
run and test results for ordinary static HTTP hosting. The output can be a
directory or a ZIP file. A `.zip` suffix selects archive output. The generated `config.js` uses a
relative URLs for the `data/build.json`, `spec.json`, `plan.json`, `code.json`,
and `runtime.json` sections, so the export can live beneath a
documentation site's path prefix. Run information, logs, and profile previews
are saved in `data/run.json` and loaded through a relative URL, without live API
endpoints. Exports made before the first run show an explicit "No saved run"
state. The latest test report is saved in `data/test.json` and case details are
saved in per-profile files under `data/test/cases/`. Review these artifacts for
sensitive data before publishing. When exporting to an existing directory,
stale JSON files in `data/test/cases/` are removed. Other unmatched files,
including an older `data/explorer.json`, remain and should be reviewed before
publishing.

## Usage

```console
uptimely export [PROJECT_ROOT] [--project-root PATH] --output PATH
```

Give the project directory positionally or with `--project-root`, not both.
If omitted, the current working directory is used.

The command reads the saved build sections under one build lock. It does not start
FastAPI, compile the project, or render pages. Build the project first with
[`uptimely build`](project.md). The same ZIP is available from the local server
at `GET /api/explorer/export`.

| Option | TOML setting | Default | Purpose |
| --- | --- | --- | --- |
| `PROJECT_ROOT` | — | Current working directory | Project root containing the build. |
| `--project-root PATH` | — | Current working directory | Alternative to positional `PROJECT_ROOT`. Do not pass both. |
| `--output PATH` |  |  | Output directory or `.zip` archive, relative to the current working directory unless absolute. Matching files in an existing output directory or an existing ZIP are replaced. |
