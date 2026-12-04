"""Argument type names and helpers for spec function arguments."""

from __future__ import annotations

import typing

DATAFRAME: typing.Final[str] = "dataframe"
OPTIONAL_DATAFRAME: typing.Final[str] = "dataframe | null"
STRING: typing.Final[str] = "string"
COLUMN_NAME: typing.Final[str] = "column_name"
INTEGER: typing.Final[str] = "integer"
FLOAT: typing.Final[str] = "float"
BOOLEAN: typing.Final[str] = "boolean"
ARRAY: typing.Final[str] = "array"
OBJECT: typing.Final[str] = "object"

AtomicArgumentType = typing.Literal[
    "dataframe", "string", "column_name", "integer", "float", "boolean", "array", "object"
]
ATOMIC_ARGUMENT_TYPES: typing.Final[tuple[AtomicArgumentType, ...]] = typing.get_args(
    AtomicArgumentType
)


def array_of(item_type: str) -> str:
    """Return the spec expression for an array with homogeneous item types."""
    return f"{ARRAY}[{item_type}]"


def object_values_of(value_type: str) -> str:
    """Return the spec expression for a string-keyed object with homogeneous values."""
    return f"{OBJECT}{{str: {value_type}}}"


def array_item_type(type_expression: str) -> str | None:
    """Return the item type from an array expression, if it is homogeneous."""
    prefix = f"{ARRAY}["
    if type_expression.startswith(prefix) and type_expression.endswith("]"):
        item_type = type_expression[len(prefix) : -1]
        return item_type or None
    return None


def object_value_type(type_expression: str) -> str | None:
    """Return the value type from a homogeneous string-keyed object expression."""
    prefix = f"{OBJECT}{{str: "
    if type_expression.startswith(prefix) and type_expression.endswith("}"):
        value_type = type_expression[len(prefix) : -1]
        return value_type or None
    return None


def is_dataframe(type_expression: str) -> bool:
    """Return whether an argument accepts a dataframe, optionally including null."""
    return type_expression in {DATAFRAME, OPTIONAL_DATAFRAME}


def accepts_type(expected_type: str, actual_type: str) -> bool:
    """Return whether a value declared with ``actual_type`` satisfies ``expected_type``."""
    if expected_type == actual_type or (expected_type == STRING and actual_type == COLUMN_NAME):
        return True

    expected_item = array_item_type(expected_type)
    actual_item = array_item_type(actual_type)
    if expected_item is not None and actual_item is not None:
        return accepts_type(expected_item, actual_item)

    expected_value = object_value_type(expected_type)
    actual_value = object_value_type(actual_type)
    if expected_value is not None and actual_value is not None:
        return accepts_type(expected_value, actual_value)

    return False


__all__ = [
    "ARRAY",
    "ATOMIC_ARGUMENT_TYPES",
    "AtomicArgumentType",
    "BOOLEAN",
    "COLUMN_NAME",
    "DATAFRAME",
    "OPTIONAL_DATAFRAME",
    "FLOAT",
    "INTEGER",
    "OBJECT",
    "STRING",
    "array_item_type",
    "array_of",
    "accepts_type",
    "object_value_type",
    "object_values_of",
    "is_dataframe",
]
