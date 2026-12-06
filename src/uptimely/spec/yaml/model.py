"""Build Spec bindings and operators from compact YAML declarations."""

from __future__ import annotations

import dataclasses
import inspect
import typing

import pydantic

from uptimely.codebase.python import dataframes, entrypoint, functions, inspection
from uptimely.inspector import bindings as binding_inspection
from uptimely.spec import arg_types, function_contracts, selectors
from uptimely.spec import model as spec_model
from uptimely.spec import row_context as row_context_module

_INPUT_PREFIX = "$input."
_OUTPUT_PREFIX = "$output."
_OPERATOR_FIELDS = frozenset(
    {
        "function",
        "input",
        "inputs",
        "outputs",
        "args",
        "merge",
        "row_context",
        "is_workflow",
    }
)
_MERGE_FIELDS = frozenset({"function", "args"})


class _BindingDeclaration(pydantic.BaseModel):
    """Validated function and arguments fields shared by compact bindings."""

    model_config = pydantic.ConfigDict(extra="forbid", strict=True)

    function: str
    args: dict[str, typing.Any] = pydantic.Field(default_factory=dict)

    @pydantic.model_validator(mode="before")
    @classmethod
    def validate_declaration(cls, value: object) -> object:
        if not isinstance(value, dict):
            return value
        if not isinstance(value.get("function"), str) or not value["function"]:
            raise ValueError("function must be an entrypoint or declared function ID")
        if "args" in value and not isinstance(value["args"], dict):
            raise ValueError("args must be a mapping")
        return value


class _MergeDeclaration(_BindingDeclaration):
    """Validated function binding used for an explicit merge."""

    @pydantic.model_validator(mode="before")
    @classmethod
    def validate_fields(cls, value: object) -> object:
        if isinstance(value, dict):
            unknown = value.keys() - _MERGE_FIELDS
            if unknown:
                raise ValueError(f"Unknown merge fields: {', '.join(sorted(unknown))}")
        return value


class _CompactOperator(_BindingDeclaration):
    """Validated compact operator fields before Spec model construction."""

    input: str | None = None
    inputs: list[str] | None = None
    outputs: list[str] | None = None
    merge: typing.Literal["default"] | _MergeDeclaration | None = None
    row_context: row_context_module.RowContext | None = None
    is_workflow: bool = False

    @pydantic.model_validator(mode="before")
    @classmethod
    def validate_fields(cls, value: object) -> object:
        if isinstance(value, dict):
            unknown = value.keys() - _OPERATOR_FIELDS
            if unknown:
                raise ValueError(f"Unknown operator fields: {', '.join(sorted(unknown))}")
        return value

    @pydantic.field_validator("input", mode="before")
    @classmethod
    def validate_input(cls, value: object) -> object:
        if not isinstance(value, str) or not value or "." in value:
            raise ValueError("input must be a profile ID or '@' for the current profile")
        return value

    @pydantic.field_validator("inputs", "outputs", mode="before")
    @classmethod
    def validate_identifiers(cls, value: object, info: pydantic.ValidationInfo) -> object:
        if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
            raise ValueError(f"{info.field_name} must be a list of feature IDs")
        return value

    @pydantic.field_validator("merge", mode="before")
    @classmethod
    def validate_merge(cls, value: object) -> object:
        if value is None or value == "default" or isinstance(value, dict):
            return value
        raise ValueError("merge must be 'default' or a function binding")


class _Argument:
    """Translate YAML reference syntax into binding arguments."""

    def __init__(self) -> None:
        self.outputs: list[str] = []

    def translate(self, value: typing.Any, dependencies: list[str]) -> typing.Any:
        """Convert nested argument values and track referenced input features."""
        if isinstance(value, dict):
            return self._mapping(value, dependencies)
        if isinstance(value, list):
            return [self.translate(item, dependencies) for item in value]
        if isinstance(value, str):
            return self._string(value, dependencies)
        return value

    def _mapping(
        self, value: dict[str, typing.Any], dependencies: list[str]
    ) -> dict[str, typing.Any]:
        result = {}
        for key, item in value.items():
            if key.startswith(_OUTPUT_PREFIX):
                raise ValueError(f"Output references cannot be mapping keys: {key!r}")
            if key.startswith(_INPUT_PREFIX):
                identifier = key.removeprefix(_INPUT_PREFIX)
                self._validate_feature_identifier(identifier, key)
                dependencies.append(identifier)
                key = identifier
            if key in result:
                raise ValueError(f"Duplicate argument key after resolving input reference: {key!r}")
            result[key] = self.translate(item, dependencies)
        return result

    def _string(self, value: str, dependencies: list[str]) -> typing.Any:
        for prefix in (_INPUT_PREFIX, _OUTPUT_PREFIX):
            if value.startswith(prefix):
                identifier = value.removeprefix(prefix)
                self._validate_feature_identifier(identifier, value)
                if prefix == _INPUT_PREFIX:
                    dependencies.append(identifier)
                else:
                    self.outputs.append(identifier)
                return f"{selectors.FEATURE_PREFIX}{identifier}"
        if value.startswith("$operators.@.row_context."):
            attribute = value.removeprefix("$operators.@.row_context.")
            if attribute not in {"before", "after", "dimension"}:
                raise ValueError(f"Invalid row context reference {value!r}")
            return f"{selectors.ROW_CONTEXT_PREFIX}{attribute}"
        argument = spec_model.BindingArgument(value)
        dependencies.extend(argument.inferred_feature_inputs)
        value_type = argument.selector_value_type
        if value_type in {arg_types.DATAFRAME, arg_types.array_of(arg_types.STRING)}:
            return value
        return value

    @staticmethod
    def _validate_feature_identifier(identifier: str, reference: str) -> None:
        if not identifier or "." in identifier or identifier == "@":
            raise ValueError(f"Invalid feature reference {reference!r}")


@dataclasses.dataclass(frozen=True)
class _ResolvedFunction:
    """Normalized implementation metadata used while translating YAML."""

    name: str
    entrypoint: str
    returns: function_contracts.ReturnRole | None
    args: dict[str, str] | None
    validate_signature: bool
    description: str | None = None
    category: str | None = None
    explicit_args: bool = False
    optional_args: frozenset[str] = frozenset()


@dataclasses.dataclass(frozen=True)
class _ResolvedBinding:
    """A YAML binding and its resolved function."""

    function: _ResolvedFunction
    arguments: dict[str, typing.Any]
    outputs: list[str] = dataclasses.field(default_factory=list)


class _FunctionBinding:
    """Resolve function declarations and bind explicit or inferred datasets."""

    def __init__(
        self, functions: spec_model.FunctionCatalog, dataframe_classes: dataframes.DataFrameClasses
    ) -> None:
        self.functions = functions
        self.arguments = _Argument()
        self.dataframe_classes = dataframe_classes.resolve()

    def bind(
        self,
        declaration: _BindingDeclaration,
        dependencies: list[str],
        *,
        infer_dataframe: bool = False,
    ) -> tuple[_ResolvedBinding, str | None]:
        """Build a binding and optionally infer its dataframe argument."""
        reference = self._function(declaration.function)
        self.arguments.outputs = []
        arguments = self.arguments.translate(declaration.args, dependencies)
        outputs = list(dict.fromkeys(self.arguments.outputs))
        inferred_argument = None
        if isinstance(declaration, _CompactOperator) and declaration.input is not None:
            profile = declaration.input
            argument = self._dataframe_argument(reference)
            if argument in arguments:
                raise ValueError(f"input and args.{argument} both bind the dataframe")
            profile_reference = (
                "$profiles.@.dataset" if profile == "@" else f"$profiles.{profile}.dataset"
            )
            arguments = {argument: profile_reference, **arguments}
        elif infer_dataframe:
            candidates = self._dataframe_arguments(reference)
            missing = [
                name
                for name in candidates
                if name not in arguments and name not in reference.optional_args
            ]
            if not missing and (declaration.inputs or dependencies):
                missing = [name for name in candidates if name not in arguments]
            if missing:
                if len(missing) != 1:
                    raise ValueError(
                        f"Cannot determine the single dataframe argument for "
                        f"{reference.entrypoint!r}. Bind the dataframe explicitly in args."
                    )
                argument = missing[0]
                arguments = {argument: "$profiles.@.dataset", **arguments}
                inferred_argument = argument
        return _ResolvedBinding(reference, arguments, outputs), inferred_argument

    def _function(self, name: str) -> _ResolvedFunction:
        declared = self.functions.get(name)
        if declared is not None:
            return _ResolvedFunction(
                name=name,
                entrypoint=declared.entrypoint,
                returns=declared.returns,
                args={key: argument.type for key, argument in declared.args.items()},
                category=declared.category,
                validate_signature=declared.validate_signature,
                description=declared.description,
                optional_args=frozenset(
                    key for key, argument in declared.args.items() if not argument.required
                ),
            )
        implementation = entrypoint.Entrypoint(name).load()
        metadata = functions.declared_metadata(implementation)
        callable_address = entrypoint.Function.from_callable(implementation)
        returns = metadata.returns
        argument_types = metadata.args
        optional_args: frozenset[str] = frozenset()
        if metadata.validate_signature:
            signature = entrypoint.Signature.from_callable(implementation)
            optional_args = frozenset(
                parameter_name
                for parameter_name, parameter in signature.parameters.items()
                if parameter.default is not inspect.Parameter.empty
            )
            dataframe_inspection = inspection.DataFrameInspection(signature, self.dataframe_classes)
            if metadata.args is not None or metadata.returns is not None:
                template = spec_model.FunctionTemplate(
                    id=callable_address.name,
                    entrypoint=name,
                    returns=metadata.returns or function_contracts.RETURN_ANY,
                    args={
                        key: spec_model.Argument(id=key, type=kind)
                        for key, kind in (metadata.args or {}).items()
                    },
                )
                validator = binding_inspection.BindingInspection(
                    template, signature, self.dataframe_classes
                )
                if metadata.args is not None:
                    validator.inspect()
                else:
                    validator.inspect_return_annotation()
            if returns is None:
                returns = function_contracts.return_role(signature.return_annotation)
                if returns is None and dataframe_inspection.returns_dataframe:
                    returns = function_contracts.RETURN_DATAFRAME
            if argument_types is None:
                argument_types = {
                    parameter_name: (
                        arg_types.DATAFRAME
                        if parameter_name in dataframe_inspection.dataframe_arguments
                        else self._argument_type(parameter.annotation)
                    )
                    for parameter_name, parameter in signature.parameters.items()
                }
        docstring = inspect.getdoc(implementation)
        description = " ".join(docstring.split("\n\n", 1)[0].split()) if docstring else None
        return _ResolvedFunction(
            name=callable_address.name,
            entrypoint=entrypoint.Entrypoint.format(
                callable_address.module.location,
                callable_address.name,
            ),
            returns=returns,
            args=argument_types,
            validate_signature=metadata.validate_signature,
            description=description,
            category=metadata.category,
            explicit_args=metadata.args is not None,
            optional_args=optional_args,
        )

    @staticmethod
    def _argument_type(annotation: object) -> str:
        names = function_contracts.annotation_names(annotation)
        if names is None:
            return arg_types.OBJECT
        if names == {function_contracts.NONE_ANNOTATION_NAME}:
            return arg_types.OBJECT
        if names and names <= {"bool"}:
            return arg_types.BOOLEAN
        if names and names <= {"int"}:
            return arg_types.INTEGER
        if names and names <= {"float"}:
            return arg_types.FLOAT
        if names and names <= {"str"}:
            return arg_types.STRING
        if names and names <= {"list", "list[str]", "List"}:
            return arg_types.array_of(arg_types.STRING)
        return arg_types.OBJECT

    def _dataframe_arguments(self, reference: _ResolvedFunction) -> list[str]:
        if reference.args is not None:
            return [name for name, kind in reference.args.items() if arg_types.is_dataframe(kind)]
        return []

    def _dataframe_argument(self, reference: _ResolvedFunction) -> str:
        candidates = self._dataframe_arguments(reference)
        if len(candidates) != 1:
            raise ValueError(
                f"Cannot determine the single dataframe argument for {reference.entrypoint!r}. "
                "Bind the dataframe explicitly in args."
            )
        return candidates[0]


@dataclasses.dataclass(frozen=True)
class _BuiltOperator:
    """Document operator and inferred function templates."""

    model: spec_model.Operator
    templates: dict[str, spec_model.FunctionTemplate]


class _OperatorBuilder:
    """Build operators and register their inferred function contracts."""

    def __init__(
        self,
        explicit_functions: spec_model.FunctionCatalog,
        dataframe_classes: dataframes.DataFrameClasses | None = None,
    ) -> None:
        self.explicit_functions = explicit_functions
        self.functions = explicit_functions
        self.bindings = _FunctionBinding(
            explicit_functions, dataframe_classes or dataframes.DataFrameClasses()
        )

    def author(
        self, identifier: str, declaration: dict[str, typing.Any]
    ) -> tuple[spec_model.Operator, str | None]:
        """Build an operator and add its inferred function contracts.

        Args:
            identifier: Operator identifier within its profile.
            declaration: Compact YAML operator declaration.

        Returns:
            The declared operator, its document model, and any inferred dataframe argument name.

        Raises:
            ValueError: A declaration or function contract is invalid.
        """
        declaration = _CompactOperator.model_validate(declaration)
        operator, inferred_argument = self._operator(identifier, declaration)
        self.functions = spec_model.FunctionCatalog.merge(
            [self.functions, spec_model.FunctionCatalog(root=operator.templates)]
        )
        return operator.model, inferred_argument

    def _template(self, function_id: str, binding: _ResolvedBinding) -> spec_model.FunctionTemplate:
        existing = self.explicit_functions.get(function_id)
        if existing is not None:
            if existing.entrypoint != binding.function.entrypoint:
                raise ValueError(f"Conflicting function definition for '{function_id}'")
            return existing
        if binding.function.returns is None:
            raise ValueError(
                f"Explicit returns metadata is required for absent or ambiguous "
                f"return annotation: {binding.function.entrypoint}"
            )
        argument_definitions = {}
        for name, kind in (binding.function.args or {}).items():
            argument_definitions[name] = spec_model.Argument(
                id=name, type=kind, required=name not in binding.function.optional_args
            )
        for name, value in binding.arguments.items():
            if name not in argument_definitions and not binding.function.explicit_args:
                kind = (
                    arg_types.DATAFRAME
                    if value == "$profiles.@.dataset"
                    or (
                        isinstance(value, str)
                        and value.startswith("$profiles.")
                        and value.endswith(".dataset")
                    )
                    else arg_types.STRING
                )
                argument_definitions[name] = spec_model.Argument(id=name, type=kind)
        return spec_model.FunctionTemplate(
            id=function_id,
            category=binding.function.category,
            returns=binding.function.returns,
            entrypoint=binding.function.entrypoint,
            validate_signature=binding.function.validate_signature,
            args=argument_definitions,
            description=binding.function.description,
        )

    def _operator(
        self, identifier: str, declaration: _CompactOperator
    ) -> tuple[_BuiltOperator, str | None]:
        merge_binding = self._merge(declaration.merge)
        dependencies: list[str] = []
        compute, inferred_argument = self.bindings.bind(
            declaration, dependencies, infer_dataframe=True
        )
        output_ids = declaration.outputs
        if output_ids is None:
            output_ids = compute.outputs
        input_ids = declaration.inputs
        if input_ids is None:
            input_ids = self._inferred_inputs(dependencies, output_ids)

        function_id = (
            declaration.function
            if declaration.function in self.explicit_functions
            else compute.function.name
        )
        compute_template = self._template(function_id, compute)
        templates = {function_id: compute_template}
        merge_model = None
        if merge_binding is not None:
            if declaration.merge == "default":
                merge_function_id = "merge_by_grain"
            else:
                merge_function_id = (
                    declaration.merge.function
                    if isinstance(declaration.merge, _MergeDeclaration)
                    and declaration.merge.function in self.explicit_functions
                    else merge_binding.function.name
                )
                merge_template = self._template(merge_function_id, merge_binding)
                templates[merge_function_id] = merge_template
            merge_model = spec_model.Binding(
                function=merge_function_id,
                args=merge_binding.arguments,
            )

        operator_model = spec_model.Operator(
            id=identifier,
            role="assembly",
            is_workflow=declaration.is_workflow or compute_template.category == "workflow",
            interface=spec_model.Interface(
                inputs=[f"{selectors.FEATURE_PREFIX}{value}" for value in input_ids],
                outputs=[f"{selectors.FEATURE_PREFIX}{value}" for value in output_ids],
            ),
            row_context=declaration.row_context,
            compute=spec_model.Binding(
                function=function_id,
                args=compute.arguments,
            ),
            merge=merge_model,
        )
        return _BuiltOperator(operator_model, templates), inferred_argument

    @staticmethod
    def _inferred_inputs(dependencies: list[str], output_ids: list[str]) -> list[str]:
        return list(dict.fromkeys(value for value in dependencies if value not in output_ids))

    def _merge(
        self, declaration: typing.Literal["default"] | _MergeDeclaration | None
    ) -> _ResolvedBinding | None:
        if declaration == "default":
            return _ResolvedBinding(
                _ResolvedFunction(
                    name="merge_by_grain",
                    entrypoint="uptimely.library.merge.polars:merge_by_grain",
                    returns="dataframe",
                    args={
                        "dataset": "dataframe | null",
                        "fragment": "dataframe",
                        "dataset_identifiers": "array[string]",
                    },
                    validate_signature=False,
                    description="Merge a fragment into the dataset by grain keys.",
                ),
                {
                    "dataset": "$profiles.@.dataset",
                    "fragment": "$operators.@.fragment",
                    "dataset_identifiers": "$profiles.@.grain.ids",
                },
            )
        if declaration is None:
            return None
        binding, _ = self.bindings.bind(declaration, [])
        return binding
