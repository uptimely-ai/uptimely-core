"""Resolve and execute explicit plan calls."""

from collections import abc

from uptimely import plan, spec
from uptimely.codebase.python import entrypoint as entrypoint_module
from uptimely.spec.model import profile as profile_module

BUILTIN_MERGE_ENTRYPOINT = "uptimely.library.merge.polars:merge_by_grain"


class InvocationExecutor:
    """Resolve Spec implementations and execute logical invocations."""

    def __init__(self, spec_definition: spec.Spec) -> None:
        """Create an executor for implementations in the Spec."""
        self.spec_definition = spec_definition
        self._entrypoints: dict[str, entrypoint_module.Entrypoint] = {}

    def location(self, invocation: plan.Invocation) -> str:
        """Resolve the invocation's implementation address from the Spec.

        Raises:
            ValueError: The invocation or its function has no implementation.
        """
        semantics = invocation.semantics
        if semantics is None:
            raise ValueError(f"Logical invocation {invocation.id} is missing analytical semantics")
        function = self.spec_definition.functions.get(semantics.function_id)
        if function is None or not function.entrypoint:
            raise ValueError(
                f"Missing entrypoint for function {semantics.function_id} "
                f"used by operator {semantics.operator_id}"
            )
        return function.entrypoint

    def entrypoint(self, invocation: plan.Invocation) -> entrypoint_module.Entrypoint:
        """Return the parsed entrypoint for an invocation."""
        location = self.location(invocation)
        if location not in self._entrypoints:
            self._entrypoints[location] = entrypoint_module.Entrypoint(location)
        return self._entrypoints[location]

    def execute(self, invocation: plan.Invocation, arguments: abc.Mapping[str, object]) -> object:
        """Call the entrypoint with the resolved arguments."""
        resolved_arguments = dict(arguments)
        location = self.location(invocation)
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
        return self.entrypoint(invocation).load()(**resolved_arguments)
