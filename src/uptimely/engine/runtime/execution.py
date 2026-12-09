"""Resolve and execute explicit plan calls."""

import pathlib
from collections import abc

from uptimely import plan
from uptimely.codebase.python import entrypoint as entrypoint_module
from uptimely.spec.model import profile as profile_module

from . import bindings
from . import state as state_module

BUILTIN_MERGE_ENTRYPOINT = "uptimely.library.merge.polars:merge_by_grain"


class InvocationExecutor:
    """Resolve and execute one invocation without analytical dispatch."""

    def __init__(
        self,
        entrypoints: abc.Mapping[str, entrypoint_module.Entrypoint],
        parameters: abc.Mapping[str, object],
        state: state_module.RuntimeState,
        *,
        paths: abc.Mapping[str, str] | None = None,
        project_root: pathlib.Path | None = None,
        invocation_locations: abc.Mapping[str, str] | None = None,
    ) -> None:
        """Create an executor for one plan execution."""
        self.entrypoints = entrypoints
        self.bindings = bindings.RuntimeBindings(state, parameters, paths, project_root)
        self.invocation_locations = (
            {} if invocation_locations is None else dict(invocation_locations)
        )

    def resolve_arguments(self, invocation: plan.Invocation) -> dict[str, object]:
        """Resolve the arguments for one invocation."""
        return self.bindings.resolve_args(invocation)

    def execute(self, invocation: plan.Invocation, arguments: abc.Mapping[str, object]) -> object:
        """Call the entrypoint with the resolved arguments."""
        resolved_arguments = dict(arguments)
        location = self.invocation_locations.get(invocation.id)
        if location is None and invocation.entrypoint:
            location = invocation.entrypoint
        if location is None and len(self.entrypoints) == 1:
            location = next(iter(self.entrypoints))
        if location is None:
            raise ValueError(f"Logical invocation {invocation.id} is missing an entrypoint")
        if (
            location == BUILTIN_MERGE_ENTRYPOINT
            and invocation.semantics is not None
            and invocation.semantics.role == profile_module.OperatorBindingRole.MERGE
        ):
            resolved_arguments.setdefault(
                "key_columns",
                [
                    key
                    for key in invocation.semantics.fragment_keys
                    if key not in invocation.semantics.target_identifiers
                ],
            )
        return self.entrypoints[location].load()(**resolved_arguments)
