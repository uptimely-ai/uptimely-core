"""Reusable callable contracts and signature validation."""

import importlib

import pytest

import uptimely
from uptimely.codebase.python import functions
from uptimely.spec import model as spec_model


def dataframe(value: object) -> object:
    return value


def no_result(value: str) -> None:
    del value


def test_decorator_preserves_callable_identity() -> None:
    def original(value: str) -> str:
        return value

    result = functions.function(returns="any", args={"value": "string"})(original)

    assert result is original
    assert result("value") == "value"
    assert functions.declared_metadata(result).returns == "any"


def test_public_decorator_and_module_exports_are_unambiguous() -> None:
    module = importlib.import_module("uptimely.codebase.python.functions")
    assert functions is module
    assert uptimely.function is module.function


@pytest.mark.parametrize(
    ("returns", "dataframe_inputs", "expected_signature"),
    [
        ("dataframe", 0, (0, 1)),
        ("none", 1, (1, 0)),
        ("dataframe", 1, (1, 1)),
        ("any", 0, (None, None)),
        ("none", 2, (2, 0)),
        ("any", 2, (None, None)),
    ],
)
def test_frame_signature_tracks_dataframe_input_and_output_counts(
    returns: str,
    dataframe_inputs: int,
    expected_signature: tuple[int | None, int | None],
) -> None:
    function = spec_model.FunctionTemplate(
        id="operation",
        returns=returns,
        entrypoint="operations:operation",
        args={
            f"frame_{index}": spec_model.Argument(id=f"frame_{index}", type="dataframe")
            for index in range(dataframe_inputs)
        },
    )

    assert function.frame_signature == expected_signature
