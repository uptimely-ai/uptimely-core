# CLI setup

The Uptimely CLI installer supports Linux, macOS, and WSL. It installs the
package version matching the latest stable GitHub release for the current user:

```sh
curl -LsSf https://uptimely.ai/core/install.sh | sh
```

Python does not need to be installed beforehand. Restart your terminal, then
check the command:

```sh
uptimely --help
```

## Update and uninstall

To update Uptimely to the latest stable release, run the installer again:

```sh
curl -LsSf https://uptimely.ai/core/install.sh | sh
```

Remove Uptimely and its tool environment:

```sh
uv tool uninstall uptimely-core
```

Uninstalling Uptimely leaves uv and your project files in place. These commands
apply to the CLI installed as a uv tool, not to an Uptimely package installed
in a project environment.

## About CLI

The CLI installer installs the Uptimely Core Python package with uv. The
Python package provides the CLI commands in an isolated tool environment.

The CLI environment should remain separate from the project's Python
environment. See [Advanced CLI management](cli-advanced.md) for installation
locations and PATH details.
