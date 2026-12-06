"""Inspect callable implementations bound to a Spec."""

from __future__ import annotations

import collections.abc
import graphlib
import inspect
import logging
import types
import typing

from uptimely.codebase.python import codebase, dataframes, entrypoint, inspection
from uptimely.spec import arg_types, function_contracts, operator_bindings
from uptimely.spec import model as spec_model
from uptimely.spec.validation import errors

logger = logging.getLogger(__name__)

_ATOMIC_ANNOTATION_TYPES: typing.Final[dict[str, type[object]]] = {
    arg_types.STRING: str,
    arg_types.COLUMN_NAME: str,
    arg_types.INTEGER: int,
    arg_types.FLOAT: float,
    arg_types.BOOLEAN: bool,
}
_ARRAY_ANNOTATION_TYPES: typing.Final = frozenset({list, tuple, collections.abc.Sequence})
_MAPPING_ANNOTATION_TYPES: typing.Final = frozenset({dict, collections.abc.Mapping})


class BindingInspection:
    """Compare one Spec binding with its inspected Python implementation."""

    INSPECTION_DEPENDENCIES: dict[str, tuple[str, ...]] = {
        "inspect_declared_arguments": (),
        "inspect_keyword_arguments": ("inspect_declared_arguments",),
        "inspect_argument_annotations": ("inspect_keyword_arguments",),
        "inspect_required_parameters": ("inspect_argument_annotations",),
        "inspect_dataframe_contract": ("inspect_required_parameters",),
        "inspect_return_annotation": ("inspect_dataframe_contract",),
    }

    def __init__(
        self,
        function: spec_model.FunctionTemplate,
        signature: entrypoint.Signature,
        dataframe_classes: tuple[type[object], ...] | None = None,
    ) -> None:
        """Initialize binding inspection with its complete semantic inputs.

        Args:
            function: The declared function contract.
            signature: The inspected implementation signature.
            dataframe_classes: Resolved classes accepted as dataframe annotations.
        """
        self.function = function
        self.signature = signature
        self.dataframe_classes = (
            dataframes.DataFrameClasses().resolve()
            if dataframe_classes is None
            else dataframe_classes
        )
        self.dataframe_inspection = inspection.DataFrameInspection(
            signature, self.dataframe_classes
        )

    @classmethod
    def inspect_spec(
        cls,
        spec_definition: spec_model.Spec
        | collections.abc.Mapping[str, spec_model.FunctionTemplate],
        entrypoints: collections.abc.Mapping[str, entrypoint.Entrypoint] | None = None,
        *,
        dataframe_classes: dataframes.DataFrameClasses | None = None,
    ) -> dict[str, entrypoint.Signature]:
        """Inspect every enabled function bound by the Spec."""
        if isinstance(spec_definition, collections.abc.Mapping):
            selected_functions = dict(spec_definition)
        else:
            selected_functions = {}
            for operator in spec_definition.operators:
                for binding in operator.bindings.values():
                    function = spec_definition.functions.get(binding.function)
                    if function is not None:
                        selected_functions.setdefault(function.id, function)

        if entrypoints is None:
            locations = dict.fromkeys(
                function.entrypoint
                for function in selected_functions.values()
                if function.entrypoint
            )
            logger.debug("Parse %d unique entrypoints", len(locations))
            python_codebase = codebase.Codebase.from_locations(
                locations, entrypoint_type=entrypoint.Entrypoint
            )
            entrypoints = python_codebase.entrypoints_index

        enabled_count = sum(function.validate_signature for function in selected_functions.values())
        disabled_count = sum(
            not function.validate_signature for function in selected_functions.values()
        )
        logger.debug(
            "Inspect callable signatures for %d functions; skip %d disabled functions",
            enabled_count,
            disabled_count,
        )

        classes = (dataframe_classes or dataframes.DataFrameClasses()).resolve()
        signatures: dict[str, entrypoint.Signature] = {}
        inspected: dict[str, entrypoint.Signature] = {}
        for function_id, function in selected_functions.items():
            if not function.validate_signature or not function.entrypoint:
                continue
            signature = inspected.get(function.entrypoint)
            if signature is None:
                signature = entrypoints[function.entrypoint].read_signature()
                inspected[function.entrypoint] = signature
            cls(function, signature, classes).inspect()
            signatures[function_id] = signature
        return signatures

    def inspect(self) -> None:
        """Run all binding inspections in prerequisite order.

        Raises:
            ValueError: The implementation violates the binding contract.
            graphlib.CycleError: Inspection dependencies contain a cycle.
        """
        ordered = tuple(graphlib.TopologicalSorter(self.INSPECTION_DEPENDENCIES).static_order())
        for inspection_name in ordered:
            getattr(self, inspection_name)()

    def inspect_declared_arguments(self) -> None:
        """Require each declared argument to be accepted by the implementation."""
        for argument_name in self.function.args:
            if not argument_name or not argument_name.isidentifier():
                raise errors.SpecError(
                    f"Invalid argument name: {argument_name!r}",
                    code="invalid_implementation_signature",
                    path=("functions", self.function.id, "args"),
                )
            if argument_name not in self.signature.parameters and not self.signature.accepts_kwargs:
                raise errors.SpecError(
                    f"Implementation for function {self.function.id} does not accept declared "
                    f"argument {argument_name!r} as a keyword",
                    code="invalid_implementation_signature",
                    path=("functions", self.function.id, "args", argument_name),
                )

    def inspect_keyword_arguments(self) -> None:
        """Require declared arguments to be passable as keywords."""
        for argument_name in self.function.args:
            parameter = self.signature.parameters.get(argument_name)
            if parameter is not None and (
                parameter.kind is inspect.Parameter.POSITIONAL_ONLY
                or (
                    parameter.kind is inspect.Parameter.VAR_POSITIONAL
                    and not self.signature.accepts_kwargs
                )
            ):
                raise errors.SpecError(
                    f"Implementation parameter {argument_name!r} is positional-only and "
                    "cannot be passed as a keyword",
                    code="invalid_implementation_signature",
                    path=("functions", self.function.id, "args", argument_name),
                )

    def inspect_argument_annotations(self) -> None:
        """Require annotated parameters to accept their declared argument types."""
        for argument_name, argument in self.function.args.items():
            parameter = self.signature.parameters.get(argument_name)
            if parameter is None:
                continue
            if parameter.annotation is inspect.Parameter.empty:
                continue
            supported = (
                arg_types.is_dataframe(argument.type)
                or not self.dataframe_inspection.recognizes(parameter.annotation, allow_none=True)
            ) and _supports_argument_type(
                parameter.annotation, argument.type, self.dataframe_inspection
            )
            if not supported:
                raise errors.SpecError(
                    f"Implementation parameter {argument_name!r} is annotated as "
                    f"{entrypoint.TypeAnnotation.name(parameter.annotation)}, but the function "
                    f"declares argument type {argument.type}",
                    code="invalid_implementation_signature",
                    path=("functions", self.function.id, "args", argument_name),
                )

    def inspect_required_parameters(self) -> None:
        """Reject required implementation parameters absent from the declaration."""
        for parameter_name in self.signature.required_parameters:
            if parameter_name not in self.function.args:
                raise errors.SpecError(
                    f"Implementation for function {self.function.id} requires undeclared "
                    f"parameter {parameter_name!r}",
                    code="invalid_implementation_signature",
                    path=("functions", self.function.id, "args"),
                )
            if not self.function.args[parameter_name].required:
                raise errors.SpecError(
                    f"Implementation for function {self.function.id} requires parameter "
                    f"{parameter_name!r}, but the function declares it optional",
                    code="invalid_implementation_signature",
                    path=("functions", self.function.id, "args", parameter_name),
                )

    def inspect_dataframe_contract(self) -> None:
        """Reject declarations with too many dataframe arguments."""
        max_dataframe_inputs = max(
            max(contract.dataframe_inputs)
            for contract in operator_bindings.OPERATOR_BINDINGS.values()
        )
        required_dataframe_inputs = sum(
            argument.required and arg_types.is_dataframe(argument.type)
            for argument in self.function.args.values()
        )
        if required_dataframe_inputs > max_dataframe_inputs:
            raise errors.SpecError(
                "Callable contracts support at most two dataframe argument slots",
                code="invalid_implementation_signature",
                path=("functions", self.function.id, "args"),
            )

    def inspect_return_annotation(self) -> None:
        """Reject known Python return annotations that contradict the function contract."""
        function = self.function
        annotation = self.signature.return_annotation
        returns = function.returns
        if returns == function_contracts.RETURN_ANY:
            return
        if annotation is inspect.Signature.empty:
            return

        if returns == function_contracts.RETURN_DATAFRAME:
            if not self.dataframe_inspection.accepts(annotation):
                raise errors.SpecError(
                    f"Function {function.id} declares returns={returns}, but its Python "
                    f"return annotation is {entrypoint.TypeAnnotation.name(annotation)}; "
                    "expected a registered dataframe class",
                    code="invalid_implementation_signature",
                    path=("functions", function.id, "returns"),
                )
            return

        if self.dataframe_inspection.recognizes(annotation, allow_none=True):
            raise errors.SpecError(
                f"Function {function.id} declares returns={returns}, but its Python "
                f"return annotation is {entrypoint.TypeAnnotation.name(annotation)}; expected None",
                code="invalid_implementation_signature",
                path=("functions", function.id, "returns"),
            )

        members = _annotation_names(annotation)
        contradictory = members & (
            function_contracts.KNOWN_ANNOTATION_NAMES - {function_contracts.NONE_ANNOTATION_NAME}
        )
        if contradictory:
            raise errors.SpecError(
                f"Function {function.id} declares returns={returns}, but its Python "
                f"return annotation is {entrypoint.TypeAnnotation.name(annotation)}; "
                f"expected {function_contracts.NONE_ANNOTATION_NAME}",
                code="invalid_implementation_signature",
                path=("functions", function.id, "returns"),
            )


def _annotation_names(annotation: object) -> set[str]:
    """Return supported leaf names for a resolved or string annotation."""
    if isinstance(annotation, str):
        return {part.strip().rsplit(".", 1)[-1] for part in annotation.split("|")}
    origin = typing.get_origin(annotation)
    if origin is typing.Annotated:
        return _annotation_names(typing.get_args(annotation)[0])
    if origin in (typing.Union, types.UnionType):
        return set().union(*(_annotation_names(member) for member in typing.get_args(annotation)))
    if origin is typing.Literal:
        return {type(value).__name__ for value in typing.get_args(annotation)}
    if annotation is None or annotation is type(None):
        return {function_contracts.NONE_ANNOTATION_NAME}
    if annotation is typing.Any or annotation is object:
        return {entrypoint.TypeAnnotation.name(annotation)}
    if origin is not None:
        return {entrypoint.TypeAnnotation.name(origin).rsplit(".", 1)[-1]}
    return {entrypoint.TypeAnnotation.name(annotation).rsplit(".", 1)[-1]}


def _supports_argument_type(
    annotation: object, declared_type: str, dataframe_inspection: inspection.DataFrameInspection
) -> bool:
    """Return whether a supported annotation accepts the declared argument type."""
    if annotation in (typing.Any, object):
        return True
    if arg_types.is_dataframe(declared_type):
        return dataframe_inspection.accepts(
            annotation, nullable=declared_type == arg_types.OPTIONAL_DATAFRAME, allow_none=True
        )
    origin = typing.get_origin(annotation)
    if origin is typing.Annotated:
        return _supports_argument_type(
            typing.get_args(annotation)[0], declared_type, dataframe_inspection
        )
    if origin in (typing.Union, types.UnionType):
        return any(
            _supports_argument_type(member, declared_type, dataframe_inspection)
            for member in typing.get_args(annotation)
        )
    if origin is typing.Literal:
        return all(
            _supports_argument_type(type(type_member), declared_type, dataframe_inspection)
            for type_member in typing.get_args(annotation)
        )

    expected = _ATOMIC_ANNOTATION_TYPES.get(declared_type)
    if expected is not None:
        if annotation is expected:
            return True
        return (
            entrypoint.TypeAnnotation.name(annotation).rsplit(".", 1)[-1]
            not in function_contracts.KNOWN_ANNOTATION_NAMES
        )

    array_item = arg_types.array_item_type(declared_type)
    if array_item is not None:
        if origin is None:
            name = entrypoint.TypeAnnotation.name(annotation).rsplit(".", 1)[-1]
            return (
                annotation in _ARRAY_ANNOTATION_TYPES
                or name not in function_contracts.KNOWN_ANNOTATION_NAMES
            )
        if origin not in _ARRAY_ANNOTATION_TYPES:
            name = entrypoint.TypeAnnotation.name(origin).rsplit(".", 1)[-1]
            return name not in function_contracts.KNOWN_ANNOTATION_NAMES
        arguments = typing.get_args(annotation)
        members = [member for member in arguments if member is not Ellipsis]
        return not members or all(
            _supports_argument_type(member, array_item, dataframe_inspection) for member in members
        )

    object_value = arg_types.object_value_type(declared_type)
    if object_value is not None:
        if origin is None:
            name = entrypoint.TypeAnnotation.name(annotation).rsplit(".", 1)[-1]
            return (
                annotation in _MAPPING_ANNOTATION_TYPES
                or name not in function_contracts.KNOWN_ANNOTATION_NAMES
            )
        if origin not in _MAPPING_ANNOTATION_TYPES:
            name = entrypoint.TypeAnnotation.name(origin).rsplit(".", 1)[-1]
            return name not in function_contracts.KNOWN_ANNOTATION_NAMES
        arguments = typing.get_args(annotation)
        return (
            len(arguments) == 2
            and arguments[0] is str
            and _supports_argument_type(arguments[1], object_value, dataframe_inspection)
        )

    return True
