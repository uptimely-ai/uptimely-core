# Python environment setup

As an alternative to installing the CLI as a tool, create a Python environment
in a new project directory.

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

Run the CLI with `uv run uptimely <command>`. Install any project code
dependencies needed by the workflow into this environment.

If project functions use PyArrow dataframes, install PyArrow as a project
dependency:

```sh
uv add pyarrow
```

Register the PyArrow classes in
[project configuration](configuration.md#code-settings) before building.

## Runtime requirements

The Engine runs in the Python environment used to start Uptimely. Make sure it
has a supported Python version, Uptimely Core, the dependencies used by project
functions, and access to configured input and output locations.

The build records the Python version constraint and declared project
dependencies but does not install them. Before running the build in another
environment, install its declared dependencies there. See
[Python runtime preflight](runtime-validation.md#python-runtime-preflight) and
[build bundle runtime requirements](../artifacts/build.md#runtime-requirements)
for details.
