# Project {#project}

The **project layer** defines an analytics project's workspace conventions:
filesystem structure, standard paths, defaults, and preparation of
project-local Python source.

The **application layer** operates on that project. It loads configuration,
composes build and execution components, and coordinates requested operations.
CLI commands delegate to it. Python callers can use it as the high-level API.

In short, Project defines the workspace. Application uses its conventions to
do work. Build, execution, and Explorer components can depend on the project
layer without depending on the [application layer](application.md).
