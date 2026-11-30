# Runtime

A runtime is the Python environment and host resources used to execute an
analytics project. It provides the interpreter, dependencies, and access to
configured inputs and outputs.

The Spec describes what to calculate. The runtime supplies the environment in
which the [Engine](engine.md) runs those calculations. The Engine runs in the
Python process that starts it and does not create a separate runtime for each
operator.

For setup guidance, see [Python environment setup](../guides/python-setup.md)
and [Containers](../guides/containers.md).
