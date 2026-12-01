
# Advanced CLI management

Preferably you never need the following information when working with Uptimely Core.

Anyway, here is how the CLI installation works in detail.

## uv and installation locations

[uv](https://docs.astral.sh/uv/) manages Python tools and their environments.
The installer searches for `uv` on `PATH`, then checks `~/.local/bin/uv`. If
neither is available, it installs uv in `~/.local/bin/`.

By default, the environment is in `~/.local/share/uv/tools/uptimely-core/`
and the `uptimely` executable is in `~/.local/bin/`. uv supplies Python 3.13
if needed and installs Uptimely in its own isolated environment.

The tool environment is separate from project environments. Uptimely does not
yet automatically provision a separate runtime for project code dependencies.
For a project-specific Python environment, see
[Python environment setup](python-setup.md).

uv configuration and environment variables can change these locations. Check
the configured directories with:

```sh
command -v uv
uv tool dir
uv tool dir --bin
```

## PATH

`PATH` is the list of directories the shell searches for commands. The
installer asks uv to add the tool executable directory to your shell
configuration.

Restart your terminal after installation. If `uptimely` is not found, run
`uv tool dir --bin` and add the reported directory to `PATH`.

If `uv` is not found either, check `~/.local/bin/uv`. If it exists there, add
`~/.local/bin` to `PATH`.
