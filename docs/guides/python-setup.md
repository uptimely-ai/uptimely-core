# Python environment setup

As an alternative to installing the CLI as a tool, install Uptimely Core as a
package into a project Python environment.

This enables manipulating the objects in Python instead of static YAML configuration.

## New Python project

If uv is not installed, [install it](https://docs.astral.sh/uv/getting-started/installation/)
on macOS, Linux, or WSL:

```sh
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Restart your shell if `uv` is not found. In your project directory, run:

```sh
uv init --bare --python 3.13
uv add uptimely-core
```

Run the CLI with `uv run uptimely <command>`.

## Existing Python project

Python 3.13 or newer is required. Install Uptimely Core with the command that
matches your tooling:

```sh
pip install uptimely-core
```

```sh
poetry add uptimely-core
```

```sh
uv add uptimely-core
```

Run the CLI in the project environment, for example `uptimely <command>` with
the environment active.

## Project dependencies

Install any project code dependencies needed by the workflow into the project
environment.

## Runtime requirements

The Engine runs in the Python environment used to start Uptimely. Make sure it
has a supported Python version, Uptimely Core, the dependencies used by project
functions, and access to configured input and output locations.

The build records the Python version constraint and declared project
dependencies but does not install them. Before running the build in another
environment, install its declared dependencies there. See
[Python runtime preflight](#python-runtime-preflight) and
[build bundle runtime requirements](../artifacts/build.md#runtime-requirements)
for details.

### Python runtime preflight

Before running any operator, the Engine checks the bundle's Python version
constraint and verifies that dependencies whose environment markers match are
installed at compatible versions. This check reports missing or incompatible
dependencies together with any Python version mismatch.

The Engine does not install dependencies or verify transitive dependencies,
extras, or direct URL provenance. Bundles without a runtime definition skip
this check. See [Build bundle runtime requirements](../artifacts/build.md#runtime-requirements)
for how the metadata is generated.
