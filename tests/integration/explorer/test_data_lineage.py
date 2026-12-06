"""Tests for the typed data-lineage presentation model."""

import pytest

from uptimely import plan as execution_plan
from uptimely import spec
from uptimely.explorer.build.plan import data_lineage


@pytest.mark.parametrize(
    ("source_dimensions", "target_dimensions", "expected_relationship", "row_counts"),
    [
        (["id", "time"], ["id"], "collapse", (3, 1)),
        (["id"], ["id", "time"], "expand", (1, 3)),
        (["id"], ["id"], "same", (3, 3)),
    ],
)
def test_transfer_tables_preserve_source_grain_and_shared_keys(
    source_dimensions: list[str],
    target_dimensions: list[str],
    expected_relationship: str,
    row_counts: tuple[int, int],
) -> None:
    definition = spec.Spec.model_validate(
        {
            "dimensions": {
                dimension: {"resolutions": {dimension: {"key": dimension, "type": "integer"}}}
                for dimension in ("id", "time")
            },
            "functions": {
                "transfer": {
                    "returns": "dataframe",
                    "entrypoint": "example:transfer",
                    "args": {"dataset": {"type": "dataframe"}},
                }
            },
            "profiles": {
                name: {
                    "grain": [
                        {"dimension": dimension, "resolution": dimension}
                        for dimension in dimensions
                    ],
                    "features": {feature: {"type": "float"}},
                    **(
                        {
                            "operators": {
                                "transfer": {
                                    "role": "assembly",
                                    "compute": {
                                        "function": "transfer",
                                        "args": {"dataset": "$profiles.source.dataset"},
                                    },
                                    "interface": {
                                        "inputs": ["$features.input_value"],
                                        "outputs": ["$features.result"],
                                    },
                                }
                            }
                        }
                        if name == "target"
                        else {}
                    ),
                }
                for name, dimensions, feature in (
                    ("source", source_dimensions, "input_value"),
                    ("target", target_dimensions, "result"),
                )
            },
        }
    )
    operator = definition.profiles["target"].operators["transfer"]
    invocation = execution_plan.Invocation(
        id="transfer",
        entrypoint="example:transfer",
        arguments={},
        returns="$dataset.target.transfer",
        semantics=execution_plan.InvocationSemantics(
            role="compute",
            result="target",
            function_id="transfer",
            operator_id=operator.id,
            profile_id="target",
            input_features=["input_value"],
            output_features=["result"],
        ),
    )
    plan = execution_plan.ExecutionPlan(
        plan_version=execution_plan.PLAN_VERSION,
        required_backend="polars",
        invocations=[invocation],
        stages=[["transfer"]],
        datasets={"target": "$dataset.target.transfer"},
    )

    step = data_lineage.build_context(definition, plan)["stages"][0][0]
    source = step.input_tables[0]

    assert step.operator == "Transfer"
    assert (
        definition.operators_by_key[("target", "transfer")].grain_relationships(
            definition, ("target", "transfer")
        )["source"]
        == expected_relationship
    )
    assert step.grain_relationships == [
        {"source_profile": "source", "relationship": expected_relationship}
    ]
    assert source.dataset == "source"
    assert [key.name for key in source.keys] == source_dimensions
    assert source.join_dimensions == ["id"]
    assert (source.row_count, step.row_count) == row_counts


def test_main_table_tracks_only_materialized_outputs(pump_bundle) -> None:
    accumulated: dict[str | None, list[str]] = {}
    steps = [
        step
        for stage in data_lineage._build_stages(
            pump_bundle.spec_definition, pump_bundle.execution_plan
        )
        for step in stage
    ]

    for step in steps:
        expected = accumulated.setdefault(step.dataset, [])
        current_outputs = [
            column.name
            for column in step.columns
            if column.role == "Output" and step.function_returns == "dataframe"
        ]
        expected[:] = [name for name in expected if name not in current_outputs]
        expected.extend(current_outputs)
        assert [column.name for column in step.main_columns] == expected
        assert [column.name for column in step.main_columns if column.role == "Output"] == (
            current_outputs
        )
        for source in step.input_tables:
            assert source.dataset != step.dataset


def test_animation_stages_match_compiled_execution_order(pump_bundle) -> None:
    stages = data_lineage._build_stages(pump_bundle.spec_definition, pump_bundle.execution_plan)

    assert [len(stage) for stage in stages] == [
        len(stage) for stage in pump_bundle.execution_plan.execution_stages
    ]
    for animation_stage, plan_stage in zip(
        stages, pump_bundle.execution_plan.execution_stages, strict=True
    ):
        assert {step.invocation_id for step in animation_stage} == {
            invocation.id for invocation in plan_stage
        }
    for stage in stages:
        for step in stage:
            if (
                pump_bundle.execution_plan.invocations_by_id[step.invocation_id].semantics.role
                == "merge"
            ):
                assert all(column.role == "Dimension" for column in step.columns)
            else:
                assert step.columns
