"""Responsibilities of Python binding and operator declarations."""

import typing

import polars as pl
import pytest

from uptimely.codebase.python import functions
from uptimely.spec import arg_types
from uptimely.spec import model as spec_model
from uptimely.spec.authoring import assembly, feature, ref, row_context


@functions.function(returns="any")
def calculate(value: str) -> str:
    """Calculate a value."""
    return value


def calculate_named_arguments(function: str, arguments: str) -> str:
    """Return values whose names overlap the binding constructor."""
    return function + arguments


def test_binding_and_operator_share_function_metadata_and_conversion() -> None:
    binding = assembly.Bind(calculate, value=ref.input("source"))
    operator = assembly.Operator(id="calculate", compute=binding)

    assert binding.reference == operator.reference == ref.function(calculate)
    assert operator.catalog_id == binding.reference.name
    assert binding.bound_arguments() == operator.bound_arguments() == binding.arguments
    assert binding.bound_arguments() is not binding.arguments
    assert binding.to_model() == operator.to_model().compute
    template = binding.to_function_template()
    assert operator.function_catalog()["calculate"] == template
    assert template.description == "Calculate a value."
    assert template.entrypoint == binding.reference.entrypoint
    assert template.args["value"].type == arg_types.STRING


def test_binding_rejects_features_and_preserves_input_and_output_references() -> None:
    with pytest.raises(
        TypeError,
        match="Bind arguments cannot be Feature instances; use ref.input\\(\\) or ref.output\\(\\)",
    ):
        assembly.Bind(
            ref.function("calculation:calculate", returns="dataframe"),
            source=feature.Feature(id="source"),
        ).to_model()

    binding = assembly.Bind(
        ref.function("calculation:calculate", returns="dataframe"),
        source=ref.input("source"),
        output=ref.output("result").id,
    )

    model = binding.to_model()

    assert model.args["source"].root == "$features.source"
    assert model.args["output"].root == "$features.result.id"
    assert model.inferred_feature_inputs == ("source",)
    assert model.inferred_feature_outputs == ("result",)


def test_compute_binding_supports_read_and_write_signatures() -> None:
    read = assembly.Operator(
        id="read",
        compute=assembly.Bind(ref.function("reader:read", returns="dataframe")),
    )
    write = assembly.Operator(
        id="write",
        compute=assembly.Bind(
            ref.function(
                "writer:write",
                returns="none",
                args={"dataset": arg_types.DATAFRAME},
            ),
            dataset=ref.dataset(),
        ),
    )

    assert read.to_model().compute.function == "read"
    assert read.function_catalog()["read"].returns == "dataframe"
    assert write.to_model().compute.function == "write"
    assert write.function_catalog()["write"].returns == "none"


def test_read_binding_can_merge_its_returned_fragment() -> None:
    operator = assembly.Operator(
        id="read",
        compute=assembly.Bind(ref.function("reader:read", returns="dataframe")),
        merge=assembly.Bind(
            ref.function(
                "merger:merge",
                returns="dataframe",
                args={"dataset": arg_types.DATAFRAME, "fragment": arg_types.DATAFRAME},
            ),
            dataset=ref.dataset(),
            fragment=ref.fragment(),
        ),
    )

    model = operator.to_model()
    assert model.compute.function == "read"
    assert model.merge is not None
    assert list(operator.function_catalog()) == ["read", "merge"]


@pytest.mark.parametrize(
    ("binding", "message"),
    [
        (
            assembly.Bind(
                ref.function(
                    "reader:read",
                    returns="dataframe",
                    args={"dataset": arg_types.DATAFRAME, "other": arg_types.DATAFRAME},
                ),
                dataset=ref.dataset(),
                other=ref.dataset("other"),
            ),
            "invalid dataframe arity: 2",
        ),
        (
            assembly.Bind(
                ref.function(
                    "writer:write",
                    returns="none",
                    args={"dataset": arg_types.DATAFRAME, "other": arg_types.DATAFRAME},
                ),
                dataset=ref.dataset(),
                other=ref.dataset("other"),
            ),
            "invalid dataframe arity: 2",
        ),
    ],
)
def test_compute_binding_limits_dataframe_arity(binding: assembly.Bind, message: str) -> None:
    operator = assembly.Operator(compute=binding)
    with pytest.raises(ValueError, match=message):
        operator.function_catalog()


def test_binding_accepts_arguments_named_like_constructor_parameters() -> None:
    binding = assembly.Bind(calculate_named_arguments, function="one", arguments="two")

    assert binding.bound_arguments() == {"function": "one", "arguments": "two"}


@pytest.mark.parametrize("arguments", [{}, {"value": "ok", "unexpected": True}])
@pytest.mark.parametrize("method", ["bound_arguments", "to_model", "to_function_template"])
def test_binding_defers_direct_callable_argument_validation(
    arguments: dict[str, typing.Any], method: str
) -> None:
    binding = assembly.Bind(calculate, **arguments)
    assert getattr(binding, method)() is not None


def test_deferred_binding_preserves_metadata_without_importing_entrypoint() -> None:
    reference = ref.function(
        "unavailable_assembly_test_package:calculate",
        returns="dataframe",
        args={"value": "string"},
        validate_signature=False,
        description="Deferred calculation.",
    )
    binding = assembly.Bind(
        reference,
        value=1,
    )
    assert binding.reference is reference
    assert binding.bound_arguments() == {"value": 1}
    assert binding.to_model().args["value"].root == 1
    template = binding.to_function_template()
    assert template.entrypoint == reference.entrypoint
    assert template.validate_signature is False
    assert template.description == reference.description


def test_plain_string_binding_conversion_does_not_require_function_semantics() -> None:
    binding = assembly.Bind(
        "unavailable_assembly_test_package:calculate",
    )
    assert binding.to_model().function == "calculate"
    with pytest.raises(ValueError, match="Explicit returns metadata is required"):
        binding.to_function_template()


def combine_optional(dataset: pl.DataFrame | None) -> pl.DataFrame:
    return dataset if dataset is not None else pl.DataFrame()


def combine_required(dataset: pl.DataFrame) -> pl.DataFrame:
    return dataset


@pytest.mark.parametrize(
    ("implementation", "expected"),
    [
        (combine_optional, arg_types.OPTIONAL_DATAFRAME),
        (combine_required, arg_types.DATAFRAME),
    ],
)
def test_binding_dataframe_optionality_follows_annotation(
    implementation: typing.Callable[..., object], expected: str
) -> None:
    binding = assembly.Bind(
        implementation,
        dataset=ref.dataset(),
    )
    assert binding.to_function_template().args["dataset"].type == expected


@pytest.mark.parametrize("explicit", [False, True])
def test_operator_owns_input_selection_and_output_exclusion(explicit: bool) -> None:
    operator = assembly.Operator(
        inputs=[] if explicit else None,
        outputs=[feature.Feature(id="result")],
        compute=assembly.Bind(
            "unavailable_assembly_test_package:calculate",
            values=[ref.input("second").id, ref.input("first"), ref.input("result").id],
        ),
    )
    model = operator.to_model()

    assert model.input_features == ([] if explicit else ["second", "first"])
    assert model.output_features == operator.output_ids == ["result"]


def test_operator_infers_outputs_and_excludes_them_from_inputs() -> None:
    operator = assembly.Operator(
        compute=assembly.Bind(
            ref.function("calculation:calculate", returns="dataframe"),
            source=ref.input("source"),
            returned=ref.output("result"),
        ),
    )

    model = operator.to_model()
    assert operator.outputs is None
    assert operator.output_ids == ["result"]
    assert model.input_features == ["source"]
    assert model.output_features == ["result"]


def test_operator_inferred_input_and_output_helpers_use_the_same_shape() -> None:
    compute = assembly.Bind(
        ref.function("calculation:calculate", returns="dataframe"),
        source=ref.input("source"),
        returned=ref.output("result"),
    )
    operator = assembly.Operator(compute=compute)

    assert operator._inferred_input_ids(compute, None, output_ids=["result"]) == ["source"]
    assert operator._inferred_output_ids(compute, None) == ["result"]


def test_binding_aggregates_inferred_output_facts_with_input_facts() -> None:
    binding = assembly.Bind(
        ref.function("calculation:calculate", returns="dataframe"),
        source=ref.input("source"),
        returned=ref.output("result").id,
    )

    model = binding.to_model()
    assert model.inferred_feature_inputs == ("source",)
    assert model.inferred_feature_outputs == ("result",)


def test_document_binding_accepts_python_output_references() -> None:
    model = spec_model.Binding(
        function="calculate",
        args={
            "source": ref.input("source"),
            "returned": ref.output("result").id,
        },
    )

    assert model.inferred_feature_inputs == ("source",)
    assert model.inferred_feature_outputs == ("result",)


def test_explicit_empty_outputs_disable_output_inference() -> None:
    operator = assembly.Operator(
        outputs=[],
        compute=assembly.Bind(
            ref.function("calculation:calculate", returns="dataframe"),
            returned=ref.output("result"),
        ),
    )

    model = operator.to_model()
    assert operator.output_ids == []
    assert model.output_features == []
    assert model.input_features == []


def test_output_metadata_does_not_infer_a_returned_feature() -> None:
    operator = assembly.Operator(
        compute=assembly.Bind(
            ref.function("calculation:calculate", returns="dataframe"),
            unit=ref.output("result").unit,
        ),
    )

    assert operator.output_ids == []
    assert operator.to_model().output_features == []


def test_operator_normalizes_explicit_inputs_and_copies_collections() -> None:
    inputs = [feature.Feature(id="first"), ref.input("second"), "$features.third", "fourth"]
    outputs = [feature.Feature(id="result")]
    operator = assembly.Operator(
        inputs=inputs,
        outputs=outputs,
        compute=assembly.Bind(calculate, value="source"),
    )
    inputs.clear()
    outputs.clear()

    assert operator.to_model().input_features == ["first", "second", "third", "fourth"]
    assert operator.output_ids == ["result"]
    operator.outputs.clear()
    assert operator.output_ids == []


def test_operator_rejects_duplicate_outputs_at_construction() -> None:
    with pytest.raises(ValueError, match="Operator output feature IDs must not repeat"):
        assembly.Operator(
            outputs=[feature.Feature(id="result"), feature.Feature(id="result")],
            compute=assembly.Bind(calculate),
        )


@pytest.mark.parametrize(
    ("inputs", "message"),
    [
        ([ref.input("source"), "$features.source"], "input feature IDs must not repeat"),
        ([ref.dataset()], "Operator input must reference a feature"),
        (["$features.source.value"], "Invalid operator feature ID"),
        (["@"], "Invalid operator feature ID"),
        ([object()], "Operator inputs must be Feature objects"),
    ],
)
def test_operator_validates_inputs_at_construction(inputs: list[object], message: str) -> None:
    with pytest.raises((TypeError, ValueError), match=message):
        assembly.Operator(inputs=inputs, compute=assembly.Bind(calculate))


def test_operator_validates_mutated_inputs_again_when_converted() -> None:
    operator = assembly.Operator(
        inputs=["source"],
        compute=assembly.Bind(
            "unavailable_assembly_test_package:calculate",
        ),
    )
    operator.inputs.append("$features.source")

    with pytest.raises(ValueError, match="input feature IDs must not repeat"):
        operator.to_model()


@pytest.mark.parametrize(
    ("outputs", "error", "message"),
    [
        ("result", TypeError, "outputs must be a sequence"),
        ([object()], TypeError, "outputs must contain Features"),
        ([feature.Feature(id="value.name")], ValueError, "Invalid operator feature ID"),
    ],
)
def test_operator_validates_outputs_at_construction(
    outputs: object, error: type[Exception], message: str
) -> None:
    with pytest.raises(error, match=message):
        assembly.Operator(outputs=outputs, compute=assembly.Bind(calculate))


def test_operator_combines_binding_contracts_but_only_stage_row_context() -> None:
    stage = assembly.Bind(
        ref.function("unavailable_assembly_test_package:calculate", returns="dataframe"),
        value=row_context.rows(ref.input("source"), before=2),
    )
    merge = assembly.Bind(
        ref.function(
            "unavailable_assembly_test_package:combine",
            returns="dataframe",
            args={"dataset": "dataframe", "fragment": "dataframe"},
        ),
        dataset=row_context.rows(ref.dataset(), before=9),
        fragment=ref.fragment(),
    )
    operator = assembly.Operator(
        id="calculate",
        compute=stage,
        merge=merge,
        row_context=row_context.rows("explicit", after=3),
    )
    model = operator.to_model()
    assert model.compute == stage.to_model()
    assert model.merge == merge.to_model()
    assert model.row_context == row_context.rows("expected", before=2, after=3).row_context
    assert list(operator.function_catalog()) == ["calculate", "combine"]
    assert operator.function_catalog()["combine"] == merge.to_function_template()


def test_operator_rejects_merge_with_wrong_dataframe_arity() -> None:
    operator = assembly.Operator(
        id="calculate",
        compute=assembly.Bind(
            ref.function("unavailable_assembly_test_package:calculate", returns="dataframe"),
        ),
        merge=assembly.Bind(
            ref.function(
                "unavailable_assembly_test_package:combine",
                returns="dataframe",
                args={"dataset": "dataframe"},
            ),
            dataset=ref.dataset(),
        ),
    )
    with pytest.raises(ValueError, match="invalid dataframe arity: 1"):
        operator.function_catalog()


@pytest.mark.parametrize("compute", [None, object()])
def test_operator_requires_a_compute_binding(compute: object) -> None:
    with pytest.raises(TypeError, match="compute must be a Bind"):
        assembly.Operator(compute=compute)


def test_compute_with_merge_requires_dataframe_result() -> None:
    operator = assembly.Operator(
        compute=assembly.Bind(ref.function("example:work", returns="none")),
        merge=assembly.Bind(
            ref.function(
                "example:merge",
                returns="dataframe",
                args={"dataset": "dataframe", "fragment": "dataframe"},
            ),
            dataset=ref.dataset(),
            fragment=ref.fragment(),
        ),
    )
    with pytest.raises(ValueError, match="compute binding must return a dataframe when merging"):
        operator.function_catalog()
