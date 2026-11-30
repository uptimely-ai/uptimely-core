# Containers

Containers can package a Python environment and its operating-system
dependencies for consistent execution. They are optional. Uptimely does not
create or manage containers.

The Engine runs in the Python process started inside the container. It uses
that process's environment and executes the complete saved build in one
process. Uptimely does not launch a separate container or runtime for each
operator.

## Prepare the container environment

Install a supported Python version, Uptimely Core, and the dependencies used by
the project's functions. The build records its Python version constraint and
declared dependencies but does not install them. Make the saved build, runtime
configuration, and configured input and output locations available to the
container.

For local Python environment setup, see
[Python environment setup](python-setup.md). For production job setup, see
[Orchestrate production runs](orchestration.md). The
[project template](project-template.md) includes an optional development
container configuration.
