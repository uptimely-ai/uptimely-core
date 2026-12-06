"""Inspector checks for callable compatibility with declared function contracts."""

import functools
import inspect
import logging

import polars as pl
import pytest

from uptimely.codebase.python import dataframes, entrypoint
from uptimely.inspector import bindings as inspector
from uptimely.spec import model as spec_model
from uptimely.spec.validation import errors

DataFrame = pl.DataFrame
LazyFrame = pl.LazyFrame


class ExtraFrame:
    """Dataframe class explicitly recognized by a project."""


class UnregisteredFrame:
    """Class with no registered dataframe contract."""


def extra_dataframe(frame: ExtraFrame) -> ExtraFrame:
    return frame


def unregistered_dataframe(frame: UnregisteredFrame) -> UnregisteredFrame:
    return frame


def nullable_return(frame: DataFrame) -> DataFrame | None:
    return frame


def typed_dataframe(frame: DataFrame | LazyFrame) -> DataFrame | LazyFrame:
    return frame


def optional_dataframe(frame: DataFrame | None) -> DataFrame:
    return frame or DataFrame()


def required_dataframe(frame: DataFrame) -> DataFrame:
    return frame


def untyped_dataframe(frame):
    return frame


def positional_only_dataframe(frame: DataFrame, /) -> DataFrame:
    return frame


def variadic_positional_dataframe(*frame: DataFrame) -> DataFrame:
    return frame[0]


def requires_extra_parameter(frame: DataFrame, required: str) -> DataFrame:
    assert required
    return frame


def wrong_argument_annotation(frame: str) -> DataFrame:
    assert isinstance(frame, str)
    return DataFrame()


def wrong_return_annotation(frame: DataFrame) -> None:
    assert isinstance(frame, DataFrame)
    return


def accepts_kwargs(**arguments: object) -> object:
    return arguments


def defaulted_extra_parameter(frame: DataFrame, optional: str = "") -> DataFrame:
    assert isinstance(optional, str)
    return frame


def nested_arguments(values: list[int], options: dict[str, list[int]]) -> DataFrame:
    assert isinstance(values, list)
    assert isinstance(options, dict)
    return DataFrame()


def column_name_arguments(column: str, columns: list[str]) -> DataFrame:
    assert column and columns
    return DataFrame()


@functools.wraps(typed_dataframe)
def wrapped_dataframe(*args: object, **kwargs: object) -> object:
    assert args or kwargs
    return DataFrame()


def _function_template(
    *,
    arguments: dict[str, str] | None = None,
    returns: str = "dataframe",
) -> spec_model.FunctionTemplate:
    return spec_model.FunctionTemplate(
        id="calculate",
        returns=returns,
        entrypoint=f"{__name__}:typed_dataframe",
        args={
            name: spec_model.Argument(id=name, type=argument_type)
            for name, argument_type in (arguments or {"frame": "dataframe"}).items()
        },
    )


def _signature(name: str) -> entrypoint.Signature:
    function = entrypoint.Function(entrypoint.Module(__name__), name)
    return function.read_signature()


@pytest.mark.parametrize(
    "inspection_method",
    [
        "inspect_declared_arguments",
        "inspect_keyword_arguments",
        "inspect_argument_annotations",
        "inspect_required_parameters",
        "inspect_return_annotation",
    ],
)
def test_callable_rules_do_not_repeat_per_function_logs(
    caplog: pytest.LogCaptureFixture,
    inspection_method: str,
) -> None:
    caplog.set_level(logging.DEBUG, logger=inspector.__name__)
    callable_validation = inspector.BindingInspection(
        _function_template(), _signature("typed_dataframe")
    )

    getattr(callable_validation, inspection_method)()

    assert not caplog.records


@pytest.mark.parametrize("level", [logging.DEBUG, logging.INFO])
def test_callable_validation_does_not_repeat_summary(
    caplog: pytest.LogCaptureFixture, level: int
) -> None:
    caplog.set_level(level, logger=inspector.__name__)

    inspector.BindingInspection(_function_template(), _signature("typed_dataframe")).inspect()

    assert not caplog.messages


def test_callable_validation_class_runs_all_semantic_methods() -> None:
    callable_validation = inspector.BindingInspection(
        _function_template(),
        _signature("typed_dataframe"),
    )

    callable_validation.inspect()

    assert callable_validation.function == _function_template()
    assert callable_validation.signature == _signature("typed_dataframe")


def test_failed_signature_validation_preserves_function_diagnostic(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG, logger=inspector.__name__)

    with pytest.raises(errors.SpecError, match="positional-only") as error:
        inspector.BindingInspection(
            _function_template(), _signature("positional_only_dataframe")
        ).inspect()

    assert error.value.path == ("functions", "calculate", "args", "frame")
    assert not caplog.messages


@pytest.mark.parametrize("implementation", ["untyped_dataframe", "accepts_kwargs"])
def test_signature_validation_does_not_log_individual_annotation_skips(
    caplog: pytest.LogCaptureFixture, implementation: str
) -> None:
    caplog.set_level(logging.DEBUG, logger=inspector.__name__)

    inspector.BindingInspection(_function_template(), _signature(implementation)).inspect()

    assert not caplog.messages


def test_unrestricted_return_annotation_skip_is_quiet(caplog: pytest.LogCaptureFixture) -> None:
    function = _function_template(returns="any")
    caplog.set_level(logging.DEBUG, logger=inspector.__name__)

    inspector.BindingInspection(function, _signature("typed_dataframe")).inspect_return_annotation()

    assert not caplog.messages


def test_callable_validation_stops_after_a_failed_prerequisite(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []
    callable_validation = inspector.BindingInspection(
        _function_template(), _signature("typed_dataframe")
    )

    def failing_validator() -> None:
        calls.append("failing")
        raise ValueError("invalid callable signature")

    def dependent_validator() -> None:
        calls.append("dependent")

    monkeypatch.setattr(
        callable_validation,
        "INSPECTION_DEPENDENCIES",
        {
            "failing_validator": (),
            "dependent_validator": ("failing_validator",),
        },
    )
    monkeypatch.setattr(callable_validation, "failing_validator", failing_validator, raising=False)
    monkeypatch.setattr(
        callable_validation, "dependent_validator", dependent_validator, raising=False
    )

    with pytest.raises(ValueError, match="invalid callable signature"):
        callable_validation.inspect()

    assert calls == ["failing"]


def test_signature_inspection_follows_wrapped_callable() -> None:
    signature = _signature("wrapped_dataframe")

    assert signature.parameters["frame"].kind is inspect.Parameter.POSITIONAL_OR_KEYWORD
    assert signature.display.args["frame"] == "polars.DataFrame | polars.LazyFrame"
    assert signature.return_annotation_name == "DataFrame | LazyFrame"


def test_signature_properties_follow_current_parameters() -> None:
    signature = _signature("requires_extra_parameter")
    assert list(signature.required_parameters) == ["frame", "required"]
    assert not signature.accepts_kwargs
    signature.parameters = _signature("accepts_kwargs").parameters
    assert signature.accepts_kwargs
    assert signature.required_parameters == {}
    signature.parameters = _signature("defaulted_extra_parameter").parameters
    assert list(signature.required_parameters) == ["frame"]


def test_typed_and_untyped_callables_satisfy_supported_contracts() -> None:
    function = _function_template()

    inspector.BindingInspection(function, _signature("typed_dataframe")).inspect()
    inspector.BindingInspection(function, _signature("untyped_dataframe")).inspect()


def test_optional_dataframe_contract_requires_nullable_implementation() -> None:
    function = _function_template(arguments={"frame": "dataframe | null"})

    inspector.BindingInspection(function, _signature("optional_dataframe")).inspect()

    with pytest.raises(errors.SpecError, match="declares argument type dataframe \\| null"):
        inspector.BindingInspection(function, _signature("required_dataframe")).inspect()


def test_nullable_implementation_accepts_nonnullable_dataframe_contract() -> None:
    function = _function_template(arguments={"frame": "dataframe"})

    inspector.BindingInspection(function, _signature("optional_dataframe")).inspect()


def test_dataframe_contract_rejects_more_than_two_declared_inputs() -> None:
    function = _function_template(
        arguments={
            "first": "dataframe",
            "second": "dataframe",
            "third": "dataframe",
        }
    )

    with pytest.raises(errors.SpecError, match="at most two dataframe argument slots"):
        inspector.BindingInspection(
            function, _signature("typed_dataframe")
        ).inspect_dataframe_contract()


def test_dataframe_contract_allows_optional_slots_used_by_different_bindings() -> None:
    function = _function_template(
        arguments={"first": "dataframe", "second": "dataframe", "third": "dataframe"}
    )
    for argument in function.args.values():
        argument.required = False

    inspector.BindingInspection(function, _signature("accepts_kwargs")).inspect()


def test_callable_must_accept_declared_arguments_as_keywords() -> None:
    function = _function_template()

    with pytest.raises(errors.SpecError, match="positional-only") as error:
        inspector.BindingInspection(function, _signature("positional_only_dataframe")).inspect()

    assert error.value.code == "invalid_implementation_signature"
    assert error.value.path == ("functions", "calculate", "args", "frame")


def test_var_positional_parameter_does_not_accept_a_declared_keyword() -> None:
    with pytest.raises(errors.SpecError, match="cannot be passed as a keyword"):
        inspector.BindingInspection(
            _function_template(), _signature("variadic_positional_dataframe")
        ).inspect()


def test_callable_cannot_require_undeclared_parameters() -> None:
    with pytest.raises(errors.SpecError, match="requires undeclared parameter 'required'"):
        inspector.BindingInspection(
            _function_template(), _signature("requires_extra_parameter")
        ).inspect()


def test_optional_contract_cannot_hide_required_parameter() -> None:
    function = _function_template()
    function.args["frame"].required = False

    with pytest.raises(errors.SpecError, match="requires parameter 'frame'.*declares it optional"):
        inspector.BindingInspection(function, _signature("required_dataframe")).inspect()


def test_declared_arguments_are_forwarded_to_kwargs_and_defaults_are_allowed() -> None:
    inspector.BindingInspection(_function_template(), _signature("accepts_kwargs")).inspect()
    inspector.BindingInspection(
        _function_template(), _signature("defaulted_extra_parameter")
    ).inspect()


def test_nested_declared_argument_types_are_compared_recursively() -> None:
    function = _function_template(
        arguments={
            "values": "array[integer]",
            "options": "object{str: array[integer]}",
        }
    )
    signature = _signature("nested_arguments")

    inspector.BindingInspection(function, signature).inspect()


def test_column_name_argument_types_use_string_annotations() -> None:
    function = _function_template(
        arguments={"column": "column_name", "columns": "array[column_name]"}
    )

    inspector.BindingInspection(function, _signature("column_name_arguments")).inspect()


def test_supported_argument_annotation_must_match_declared_type() -> None:
    with pytest.raises(errors.SpecError, match="declares argument type dataframe"):
        inspector.BindingInspection(
            _function_template(), _signature("wrong_argument_annotation")
        ).inspect()


def test_missing_return_annotation_is_permitted_but_none_contradicts_dataframe() -> None:
    inspector.BindingInspection(_function_template(), _signature("untyped_dataframe")).inspect()
    with pytest.raises(errors.SpecError, match="expected a registered dataframe class") as error:
        inspector.BindingInspection(
            _function_template(), _signature("wrong_return_annotation")
        ).inspect()

    assert error.value.path == ("functions", "calculate", "returns")


def test_registered_classes_are_checked_for_inputs_and_returns() -> None:
    function = _function_template()
    extra = _signature("extra_dataframe")
    classes = dataframes.DataFrameClasses(eager=[f"{__name__}.ExtraFrame"]).resolve()

    with pytest.raises(errors.SpecError, match="declares argument type dataframe"):
        inspector.BindingInspection(function, extra).inspect()
    inspector.BindingInspection(function, extra, classes).inspect()

    wrong_return = entrypoint.Signature(
        parameters=extra.parameters, return_annotation=UnregisteredFrame
    )
    with pytest.raises(errors.SpecError, match="expected a registered dataframe class"):
        inspector.BindingInspection(function, wrong_return, classes).inspect()
    with pytest.raises(errors.SpecError, match="declares argument type dataframe"):
        inspector.BindingInspection(
            function, _signature("unregistered_dataframe"), classes
        ).inspect()


def test_dataframe_return_cannot_include_none() -> None:
    with pytest.raises(errors.SpecError, match="expected a registered dataframe class"):
        inspector.BindingInspection(_function_template(), _signature("nullable_return")).inspect()


def test_nested_dataframe_annotations_use_registered_classes() -> None:
    function = _function_template(arguments={"frames": "array[dataframe]"})
    signature = entrypoint.Signature(
        parameters={
            "frames": inspect.Parameter(
                "frames", inspect.Parameter.POSITIONAL_OR_KEYWORD, annotation=list[ExtraFrame]
            )
        },
        return_annotation=DataFrame,
    )
    classes = dataframes.DataFrameClasses(eager=[f"{__name__}.ExtraFrame"]).resolve()

    with pytest.raises(errors.SpecError, match="declares argument type"):
        inspector.BindingInspection(function, signature).inspect()
    inspector.BindingInspection(function, signature, classes).inspect()


def test_unregistered_class_with_same_name_is_not_a_polars_frame() -> None:
    other_dataframe = type("DataFrame", (), {})
    signature = entrypoint.Signature(
        parameters={
            "frame": inspect.Parameter(
                "frame", inspect.Parameter.POSITIONAL_OR_KEYWORD, annotation=other_dataframe
            )
        },
        return_annotation=other_dataframe,
    )

    with pytest.raises(errors.SpecError, match="declares argument type dataframe"):
        inspector.BindingInspection(_function_template(), signature).inspect()


def test_class_registry_reports_invalid_and_conflicting_entries() -> None:
    with pytest.raises(ValueError, match="not a class"):
        dataframes.DataFrameClasses(eager=["builtins.len"]).resolve()
    with pytest.raises(ValueError, match="Cannot import dataframe class"):
        dataframes.DataFrameClasses(eager=["polars.DoesNotExist"]).resolve()
    with pytest.raises(ValueError, match="both eager and lazy"):
        dataframes.DataFrameClasses(lazy=["polars.DataFrame"]).resolve()
