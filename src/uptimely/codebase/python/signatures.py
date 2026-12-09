"""Inspect and format annotated Python callable signatures."""

from __future__ import annotations

import ast
import dataclasses
import inspect
import types
import typing

if typing.TYPE_CHECKING:
    from . import address

FRAME_ANNOTATION_NAMES: typing.Final = frozenset({"DataFrame", "LazyFrame"})
NONE_ANNOTATION_NAME: typing.Final = "None"


class TypeAnnotation:
    """Inspect and format Python type annotations."""

    @staticmethod
    def names(annotation: object) -> set[str] | None:
        """Return syntactic annotation leaves without importing or evaluating code."""
        if annotation is inspect.Signature.empty:
            return None
        if annotation is None or annotation is type(None):
            return {NONE_ANNOTATION_NAME}
        if isinstance(annotation, typing.ForwardRef):
            annotation = annotation.__forward_arg__
        if not isinstance(annotation, str):
            origin = typing.get_origin(annotation)
            if origin is typing.Annotated:
                return TypeAnnotation.names(typing.get_args(annotation)[0])
            if origin in (typing.Union, types.UnionType):
                return TypeAnnotation._merge_names(
                    [TypeAnnotation.names(member) for member in typing.get_args(annotation)]
                )
            if origin is typing.Literal:
                return {type(value).__name__ for value in typing.get_args(annotation)}
            return {getattr(origin or annotation, "__name__", str(origin or annotation))}
        return TypeAnnotation._parse_names(annotation)

    @staticmethod
    def _merge_names(members: list[set[str] | None]) -> set[str] | None:
        """Combine member names when all members are understood."""
        names: set[str] = set()
        for member in members:
            if member is None:
                return None
            names.update(member)
        return names

    @staticmethod
    def _parse_names(annotation: str) -> set[str] | None:
        """Parse annotation leaves from a string without evaluating it."""
        try:
            return TypeAnnotation._names(ast.parse(annotation, mode="eval").body)
        except SyntaxError:
            return None

    @staticmethod
    def _names(node: ast.expr) -> set[str] | None:
        """Resolve annotation leaves without importing or evaluating code."""
        if isinstance(node, ast.Constant):
            if node.value is None:
                return {NONE_ANNOTATION_NAME}
            if isinstance(node.value, str):
                return TypeAnnotation._parse_names(node.value)
        if isinstance(node, ast.Name):
            return {node.id}
        if isinstance(node, ast.Attribute):
            return {node.attr}
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
            left = TypeAnnotation._names(node.left)
            right = TypeAnnotation._names(node.right)
            return left | right if left is not None and right is not None else None
        if isinstance(node, ast.Subscript):
            name = TypeAnnotation._names(node.value)
            if name == {"Annotated"}:
                first = node.slice.elts[0] if isinstance(node.slice, ast.Tuple) else node.slice
                return TypeAnnotation._names(first)
            if name in ({"Union"}, {"Optional"}):
                nodes = node.slice.elts if isinstance(node.slice, ast.Tuple) else [node.slice]
                result = TypeAnnotation._merge_names(
                    [TypeAnnotation._names(member) for member in nodes]
                )
                if result is None:
                    return None
                return result | {NONE_ANNOTATION_NAME} if name == {"Optional"} else result
            return name
        return None

    @staticmethod
    def name(annotation: object, *, include_module: bool = True) -> str:
        """Return a readable name for a type annotation."""
        if annotation is None or annotation is type(None):
            return "None"

        origin = typing.get_origin(annotation)
        if origin in (typing.Union, types.UnionType):
            return " | ".join(
                TypeAnnotation.name(arg, include_module=include_module)
                for arg in typing.get_args(annotation)
            )

        if origin is not None:
            arguments = ", ".join(
                TypeAnnotation.name(arg, include_module=include_module)
                for arg in typing.get_args(annotation)
            )
            return (
                f"{TypeAnnotation.name(origin, include_module=include_module)}[{arguments}]"
                if arguments
                else TypeAnnotation.name(origin, include_module=include_module)
            )

        name = getattr(annotation, "__name__", str(annotation))
        module = getattr(annotation, "__module__", "")
        package = module.partition(".")[0]
        if include_module and package and package != "builtins":
            return f"{package}.{name}"
        return name


@dataclasses.dataclass
class DisplaySignature:
    """Formatted input and output annotations for presentation."""

    args: dict[str, str] = dataclasses.field(default_factory=dict)
    returns: str | None = None

    @classmethod
    def from_signature(cls, signature: inspect.Signature) -> DisplaySignature:
        """Create display metadata from an inspected Python signature."""
        return cls(
            args={
                name: TypeAnnotation.name(parameter.annotation)
                for name, parameter in signature.parameters.items()
                if parameter.annotation is not inspect.Parameter.empty
            },
            returns=(
                TypeAnnotation.name(signature.return_annotation)
                if signature.return_annotation is not inspect.Signature.empty
                else None
            ),
        )


@dataclasses.dataclass
class Signature:
    """Raw reflection data required to validate a Python function signature."""

    parameters: dict[str, inspect.Parameter] = dataclasses.field(default_factory=dict)
    return_annotation: object = dataclasses.field(default=inspect.Signature.empty, repr=False)

    @property
    def accepts_kwargs(self) -> bool:
        """Return whether the callable accepts arbitrary keyword arguments."""
        return any(
            parameter.kind is inspect.Parameter.VAR_KEYWORD
            for parameter in self.parameters.values()
        )

    @property
    def required_parameters(self) -> dict[str, inspect.Parameter]:
        """Return non-variadic parameters without defaults, in signature order."""
        return {
            name: parameter
            for name, parameter in self.parameters.items()
            if parameter.default is inspect.Parameter.empty
            and parameter.kind
            not in {inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD}
        }

    @property
    def inferred_return_role(self) -> typing.Literal["dataframe", "none"] | None:
        """Infer a dataframe or no-result role from an unambiguous return annotation."""
        names = TypeAnnotation.names(self.return_annotation)
        if names and names <= FRAME_ANNOTATION_NAMES:
            return "dataframe"
        if names == {NONE_ANNOTATION_NAME}:
            return "none"
        return None

    @property
    def display(self) -> DisplaySignature:
        """Return presentation-oriented annotation metadata."""
        return DisplaySignature(
            args={
                name: TypeAnnotation.name(parameter.annotation)
                for name, parameter in self.parameters.items()
                if parameter.annotation is not inspect.Parameter.empty
            },
            returns=(
                TypeAnnotation.name(self.return_annotation)
                if self.return_annotation is not inspect.Signature.empty
                else None
            ),
        )

    @property
    def return_annotation_name(self) -> str | None:
        """Return the unqualified return annotation name, if one is declared."""
        if self.return_annotation is inspect.Signature.empty:
            return None
        return TypeAnnotation.name(self.return_annotation, include_module=False)

    @classmethod
    def read(cls, function: address.Function) -> Signature:
        """Read the annotated argument and return types of a function."""
        return cls.from_callable(function.load())

    @classmethod
    def from_callable(cls, function: typing.Callable[..., typing.Any]) -> Signature:
        """Read the annotated argument and return types of a loaded callable."""
        signature = inspect.signature(function, follow_wrapped=True, eval_str=True)
        return cls.from_signature(signature)

    @classmethod
    def from_signature(cls, signature: inspect.Signature) -> Signature:
        """Create validation metadata from an inspected Python signature."""
        return cls(
            parameters=dict(signature.parameters),
            return_annotation=signature.return_annotation,
        )
