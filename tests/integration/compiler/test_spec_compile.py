import json
import pathlib
import sys

import pytest
from support import examples as example_support

from uptimely import compiler, spec
from uptimely import plan as compiler_plan
from uptimely.codebase.python import entrypoint
from uptimely.inspector import bindings as inspector
from uptimely.plan import serialization
from uptimely.spec import model as spec_model

SPEC_PATH = example_support.EXAMPLES_ROOT / "artifacts/build/spec.json"
pytestmark = pytest.mark.usefixtures("example_projects")


def _add_unknown_result_operator(
    configuration: dict,
    operator_id: str,
    function_id: str,
    input_features: list[str],
    entrypoint: str,
    output_features: list[str] | None = None,
) -> None:
    """Add an operator with logical feature dependencies and an unknown return contract."""
    configuration["functions"][function_id] = {
        "returns": "any",
        "entrypoint": entrypoint,
        "args": {},
    }
    configuration["profiles"]["pump_telemetry"]["operators"][operator_id] = {
        "role": "assembly",
        "compute": {
            "function": function_id,
            "args": {},
        },
        "interface": {
            "inputs": [f"$features.{feature_id}" for feature_id in input_features],
            "outputs": [f"$features.{feature_id}" for feature_id in (output_features or [])],
        },
    }


def _unknown_result_spec_configuration() -> dict:
    """Return a valid pump spec with input-only, output-only, and chained operators."""
    configuration = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
    profile = configuration["profiles"]["pump_telemetry"]
    profile["features"]["unknown_start_output"] = {"type": "float"}
    profile["features"]["unknown_chain_output"] = {"type": "float"}
    profile["features"]["unknown_source_output"] = {"type": "float"}
    entrypoint = "cooling_pump.util:dummy_pass"
    _add_unknown_result_operator(
        configuration,
        "unknown_start",
        "unknown_start",
        ["bearing_temperature"],
        entrypoint,
        ["unknown_start_output"],
    )
    _add_unknown_result_operator(
        configuration,
        "unknown_chain",
        "unknown_chain",
        ["unknown_start_output"],
        entrypoint,
        ["unknown_chain_output"],
    )
    _add_unknown_result_operator(
        configuration,
        "unknown_unrelated",
        "unknown_unrelated",
        ["bearing_temperature"],
        entrypoint,
    )
    _add_unknown_result_operator(
        configuration,
        "unknown_source",
        "unknown_source",
        [],
        entrypoint,
        ["unknown_source_output"],
    )
    return configuration


def test_compilation_preserves_the_saved_plan() -> None:
    expected_plan = serialization.from_json(SPEC_PATH.with_name("plan.json"))
    expected = serialization.to_dict(expected_plan)
    document = spec.load_spec(SPEC_PATH)
    actual = compiler_plan.to_dict(compiler.Compiler().compile(document))

    assert actual.keys() == expected.keys()
    assert actual["plan_version"] == expected["plan_version"]
    assert actual["invocations"] == expected["invocations"]
    assert [set(stage) for stage in actual["stages"]] == [
        set(stage) for stage in expected["stages"]
    ]


def test_profile_dimension_selector_is_resolved_in_the_portable_plan(
    tmp_path: pathlib.Path,
) -> None:
    configuration = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
    function = configuration["functions"]["pump_io:read_pump_telemetry"]
    function["validate_signature"] = False
    function["args"]["keys"] = {"type": "array[string]"}
    function["args"]["source_keys"] = {"type": "array[string]"}
    profile = configuration["profiles"]["pump_telemetry"]
    profile["operators"]["read_pump_telemetry"]["compute"]["args"].update(
        {
            "keys": "$profiles.@.grain.ids",
            "source_keys": "$profiles.pump.grain.ids",
        }
    )
    path = tmp_path / "dimension_keys.json"
    path.write_text(json.dumps(configuration), encoding="utf-8")

    definition = spec.load_spec(path)
    plan = compiler.Compiler().compile(definition)
    invocation = next(
        item
        for item in plan.invocations
        if item.semantics.function_id == "pump_io:read_pump_telemetry"
    )
    expected = definition.identifiers_by_profile["pump_telemetry"]
    expected_source = definition.identifiers_by_profile["pump"]

    assert invocation.arguments["keys"] == expected
    assert invocation.arguments["source_keys"] == expected_source
    portable = compiler_plan.to_dict(plan)
    portable_invocation = next(
        item
        for item in portable["invocations"]
        if item["semantics"]["function_id"] == "pump_io:read_pump_telemetry"
    )
    assert portable_invocation["arguments"]["keys"] == expected
    assert portable_invocation["arguments"]["source_keys"] == expected_source


def test_collapse_feature_placeholder_uses_declared_output(tmp_path: pathlib.Path) -> None:
    configuration = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
    operator = configuration["profiles"]["pump"]["operators"]["bearing_temperature_by_pump"]
    operator["compute"]["args"]["rename"] = {"bearing_temperature": "$features.@.id"}
    path = tmp_path / "collapse_feature_placeholder.json"
    path.write_text(json.dumps(configuration), encoding="utf-8")

    definition = spec.load_spec(path)
    plan = compiler.Compiler().compile(definition)
    invocation = next(
        item
        for item in plan.invocations
        if item.semantics.operator_id == "bearing_temperature_by_pump"
    )

    assert "bearing_temperature_max" in invocation.semantics.output_features
    assert invocation.arguments["rename"] == {"bearing_temperature": "bearing_temperature_max"}


def test_compiler_keeps_reused_function_operators_as_distinct_invocations() -> None:
    plan = compiler.Compiler().compile(spec.load_spec(SPEC_PATH))
    invocations = [
        invocation
        for invocation in plan.invocations
        if invocation.semantics.function_id == "pump_analytics:extract_field"
    ]

    assert {
        feature for invocation in invocations for feature in invocation.semantics.output_features
    } == {
        "recommended_differential_pressure",
        "energy_cost_score",
        "converged",
    }
    assert len(invocations) == 3
    assert len({invocation.id for invocation in invocations}) == 3
    direct_invocations = [
        invocation
        for invocation in plan.invocations
        if invocation.semantics.function_id == "LazyFrame.with_columns"
    ]
    assert len(direct_invocations) == 1
    assert direct_invocations[0].semantics.operator_id == "set_recommended_flow_rate"
    assert direct_invocations[0].semantics.output_features == ["recommended_flow_rate"]
    assert direct_invocations[0].arguments["recommended_flow_rate"] == "warning_hour_mean_flow_rate"


def test_compact_invocation_ids_are_stable_across_recompilation_and_selection() -> None:
    document = spec.load_spec(SPEC_PATH)
    compiler_instance = compiler.Compiler()
    full_plan = compiler_instance.compile(document)
    repeated_plan = compiler_instance.compile(document)
    selected_plan = compiler_instance.compile(document, features=["health_signal_normalized"])
    full_by_binding = {
        (
            item.semantics.function_id,
            item.semantics.profile_id,
            item.semantics.operator_id,
            item.semantics.role,
        ): item.id
        for item in full_plan.invocations
    }

    assert {
        (
            item.semantics.function_id,
            item.semantics.profile_id,
            item.semantics.operator_id,
            item.semantics.role,
        ): item.id
        for item in repeated_plan.invocations
    } == full_by_binding
    assert selected_plan.invocations
    for item in selected_plan.invocations:
        assert (
            item.id
            == full_by_binding[
                (
                    item.semantics.function_id,
                    item.semantics.profile_id,
                    item.semantics.operator_id,
                    item.semantics.role,
                )
            ]
        )
        assert len(item.id) <= 36
        assert item.id.count("--") == 1
    assert compiler_plan.from_dict(compiler_plan.to_dict(selected_plan)) == selected_plan


def test_existing_invocation_ids_survive_unrelated_additions_and_reordering() -> None:
    document = spec.load_spec(SPEC_PATH)
    compiler_instance = compiler.Compiler()
    original = compiler_instance.compile(document)
    configuration = document.model_dump(mode="json")
    _add_unknown_result_operator(
        configuration,
        "unrelated_unknown_result",
        "unrelated_unknown_result",
        [],
        "pump_util:dummy_pass",
    )
    configuration["functions"]["unrelated_unknown_result"]["validate_signature"] = False
    configuration["profiles"] = dict(reversed(configuration["profiles"].items()))
    for profile in configuration["profiles"].values():
        profile["operators"] = dict(reversed(profile["operators"].items()))
    expanded = compiler_instance.compile(spec.Spec.model_validate(configuration))

    assert {item.id for item in original.invocations} < {item.id for item in expanded.invocations}
    assert len(expanded.invocations) == len(original.invocations) + 1


def test_compiler_emits_conform_invocation_with_its_dataset_dependency() -> None:
    definition = spec.load_spec(SPEC_PATH)
    pump_profile = definition.profiles["pump"]
    pump_profile = pump_profile
    read_operator = definition.profiles["pump_telemetry"].operators["read_pump_telemetry"]

    definition.profiles["auxiliary_dataset"] = spec_model.Profile(
        id="auxiliary_dataset",
        grain=list(pump_profile.grain),
        features={"auxiliary_value": spec_model.Feature(id="auxiliary_value")},
        operators={
            "read_auxiliary": spec_model.Operator(
                id="read_auxiliary",
                role=spec_model.OperatorRole.ASSEMBLY,
                compute=spec_model.Binding(
                    function="pump_io:read_pump_telemetry",
                    args=dict(read_operator.compute.args),
                ),
                interface=spec_model.Interface(outputs=["$features.auxiliary_value"]),
            ),
        },
    )
    pump_profile.features["conformed_auxiliary"] = spec_model.Feature(id="conformed_auxiliary")
    pump_profile.operators["conform_auxiliary"] = spec_model.Operator(
        id="conform_auxiliary",
        role=spec_model.OperatorRole.ASSEMBLY,
        compute=spec_model.Binding(
            function="conform_auxiliary",
            args={
                "source": "$profiles.auxiliary_dataset.dataset",
            },
        ),
        merge=spec_model.Binding(
            function="merge_by_grain",
            args={
                "dataset": "$profiles.@.dataset",
                "fragment": "$operators.@.fragment",
                "dataset_identifiers": "$profiles.@.grain.ids",
            },
        ),
        interface=spec_model.Interface(
            inputs=["$features.auxiliary_value"],
            outputs=["$features.conformed_auxiliary"],
        ),
    )
    definition.functions.root["conform_auxiliary"] = spec_model.FunctionTemplate(
        id="conform_auxiliary",
        returns="dataframe",
        entrypoint="cooling_pump.analytics:aggregate",
        validate_signature=False,
        args={
            "source": spec_model.Argument(id="source", type="dataframe"),
        },
    )

    definition = spec_model.Spec.model_validate(definition.model_dump())
    plan = compiler.Compiler().compile(definition, features=["conformed_auxiliary"])
    conform = next(
        invocation
        for invocation in plan.invocations
        if invocation.semantics.operator_id == "conform_auxiliary"
    )
    source = next(
        invocation
        for invocation in plan.invocations
        if invocation.semantics.operator_id == "read_auxiliary"
        and invocation.semantics.result == "target"
    )
    stage_by_id = {
        invocation_id: index for index, stage in enumerate(plan.stages) for invocation_id in stage
    }

    assert stage_by_id[source.id] < stage_by_id[conform.id]
    restored = compiler_plan.from_dict(json.loads(json.dumps(compiler_plan.to_dict(plan))))
    assert restored == plan


def test_compiler_creates_invocation_graph_subset_for_requested_features() -> None:
    plan = compiler.Compiler().compile(
        spec.load_spec(SPEC_PATH), features=["health_signal_normalized"]
    )

    assert [
        feature
        for stage in plan.execution_stages
        for invocation in stage
        if invocation.semantics.dataframe_input_scope == "target"
        for feature in invocation.semantics.output_features
    ] == [
        "max_capacity",
        "health_signal_normalized",
    ]
    assert all("operator_kind" not in invocation.model_dump() for invocation in plan.invocations)
    assert {
        feature
        for invocation in plan.invocations
        if invocation.semantics.dataframe_input_scope == "target"
        for feature in invocation.semantics.output_features
    } == {
        "max_capacity",
        "health_signal_normalized",
    }

    with pytest.raises(ValueError, match=r"Unknown output feature\(s\): missing"):
        compiler.Compiler().compile(spec.load_spec(SPEC_PATH), features=["missing"])


def test_workflow_is_selected_only_for_its_profile_and_keeps_logical_dependencies(
    tmp_path: pathlib.Path,
) -> None:
    configuration = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
    assembly = configuration["profiles"]["pump"]["operators"]
    operator = next(item for item in assembly.values() if item.get("is_workflow"))
    operator["interface"]["inputs"] = ["$features.bearing_temperature_max"]
    operator["interface"]["outputs"] = ["$features.external_result"]
    configuration["profiles"]["pump"]["features"]["external_result"] = {"type": "float"}
    path = tmp_path / "workflow.json"
    path.write_text(json.dumps(configuration), encoding="utf-8")
    document = spec.load_spec(path)
    selected = compiler.Compiler().compile(document, features=["measurement"])
    workflow = next(item for item in selected.invocations if item.semantics.is_workflow)
    assert workflow.semantics.input_features == ["bearing_temperature_max"]
    assert workflow.semantics.output_features == ["external_result"]
    producer = next(
        item
        for item in selected.invocations
        if "bearing_temperature_max" in item.semantics.output_features
    )
    publisher = next(
        item
        for item in selected.invocations
        if item.semantics.operator_id == producer.semantics.operator_id
        and item.semantics.role == "merge"
    )
    stage_by_id = {
        invocation_id: index
        for index, stage in enumerate(selected.stages)
        for invocation_id in stage.invocation_ids
    }
    assert stage_by_id[publisher.id] < stage_by_id[workflow.id]
    other = compiler.Compiler().compile(document, features=["pressure_flow_efficiency"])
    assert not any(item.semantics.is_workflow for item in other.invocations)
    by_logical_output = compiler.Compiler().compile(document, features=["external_result"])
    assert any(item.semantics.is_workflow for item in by_logical_output.invocations)


def test_compiler_emits_one_invocation_for_multi_output_operator(
    tmp_path: pathlib.Path,
) -> None:
    spec_definition = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
    profile = spec_definition["profiles"]["pump"]
    operator_id = example_support.operator_id_for_output(
        profile["operators"], "health_signal_normalized"
    )
    operator = profile["operators"][operator_id]
    operator["interface"]["outputs"].append("$features.health_signal_secondary")
    profile["features"]["health_signal_secondary"] = {"type": "float"}
    spec_path = tmp_path / "spec.json"
    spec_path.write_text(json.dumps(spec_definition), encoding="utf-8")

    plan = compiler.Compiler().compile(
        spec.load_spec(spec_path), features=["health_signal_normalized"]
    )
    target_dataframe_invocations = [
        invocation
        for invocation in plan.invocations
        if invocation.semantics.dataframe_input_scope == "target"
        and "health_signal_normalized" in invocation.semantics.output_features
    ]

    assert len(target_dataframe_invocations) == 1
    assert target_dataframe_invocations[0].semantics.output_features == [
        "health_signal_normalized",
        "health_signal_secondary",
    ]


def test_unknown_result_inputs_and_outputs_define_logical_dependencies(
    tmp_path: pathlib.Path,
) -> None:
    configuration = _unknown_result_spec_configuration()
    path = tmp_path / "unknown_result_spec.json"
    path.write_text(json.dumps(configuration), encoding="utf-8")
    document = spec.load_spec(path)
    compiled = compiler.Compiler().compile(document)
    by_operator = {
        invocation.semantics.operator_id: invocation for invocation in compiled.invocations
    }
    process_operator_id = next(
        operator_id
        for operator_id, operator in document.profiles["pump"].operators.items()
        if operator.is_workflow
    )
    assert {
        invocation.semantics.operator_id
        for invocation in compiled.invocations
        if document.functions[invocation.semantics.function_id].returns == "any"
    } == {
        "unknown_start",
        "unknown_chain",
        "unknown_unrelated",
        "unknown_source",
        process_operator_id,
    }
    stage_by_id = {
        invocation_id: index
        for index, stage in enumerate(compiled.stages)
        for invocation_id in stage.invocation_ids
    }
    reader = next(
        invocation
        for invocation in compiled.invocations
        if invocation.semantics.operator_id == "read_pump_telemetry"
    )
    assert stage_by_id[reader.id] < stage_by_id[by_operator["unknown_start"].id]
    assert (
        stage_by_id[by_operator["unknown_start"].id] < stage_by_id[by_operator["unknown_chain"].id]
    )
    assert stage_by_id[reader.id] < stage_by_id[by_operator["unknown_unrelated"].id]
    assert by_operator["unknown_start"].semantics.output_features == ["unknown_start_output"]
    assert by_operator["unknown_chain"].semantics.output_features == ["unknown_chain_output"]
    assert by_operator["unknown_source"].semantics.input_features == []
    assert by_operator["unknown_source"].semantics.output_features == ["unknown_source_output"]
    assert {
        "unknown_chain_output",
        "unknown_source_output",
    } <= spec.FeatureGraph(document).feature_names
    feature_subset = compiler.Compiler().compile(document, features=["unknown_chain_output"])
    assert {"unknown_start", "unknown_chain"} <= {
        invocation.semantics.operator_id for invocation in feature_subset.invocations
    }
    compiled_unknown = {
        invocation.semantics.operator_id: invocation
        for invocation in compiled.invocations
        if document.functions[invocation.semantics.function_id].returns == "any"
    }
    assert compiled_unknown["unknown_start"].semantics.output_features == ["unknown_start_output"]
    assert compiled_unknown["unknown_chain"].semantics.output_features == ["unknown_chain_output"]
    assert compiled_unknown["unknown_source"].semantics.input_features == []
    assert compiled_unknown["unknown_source"].semantics.output_features == ["unknown_source_output"]
    restored = compiler_plan.from_dict(json.loads(json.dumps(compiler_plan.to_dict(compiled))))
    assert restored == compiled
    assert restored.invocations == compiled.invocations


def test_feature_index_uses_declared_interface_outputs(tmp_path: pathlib.Path) -> None:
    path = tmp_path / "feature_contract_spec.json"
    path.write_text(json.dumps(_unknown_result_spec_configuration()), encoding="utf-8")
    document = spec.load_spec(path)

    plan = compiler.Compiler().compile(document)
    chain = next(item for item in plan.invocations if item.semantics.operator_id == "unknown_chain")
    start = next(item for item in plan.invocations if item.semantics.operator_id == "unknown_start")
    stage_by_id = {
        invocation_id: index
        for index, stage in enumerate(plan.stages)
        for invocation_id in stage.invocation_ids
    }
    assert stage_by_id[start.id] < stage_by_id[chain.id]
    assert any(
        invocation.semantics.operator_id == "unknown_start"
        for invocation in compiler.Compiler()
        .compile(document, features=["unknown_start_output"])
        .invocations
    )


def test_unknown_result_annotations_do_not_constrain_compilation(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module_name = f"unknown_functions_{tmp_path.name.replace('-', '_')}"
    module_path = tmp_path / f"{module_name}.py"
    module_path.write_text(
        "import polars as pl\n"
        "import uptimely_test_missing_dependency\n"
        "def returns_none() -> None:\n    raise RuntimeError('must not run')\n"
        "def returns_scalar() -> int:\n    raise RuntimeError('must not run')\n"
        "def returns_object() -> object:\n    raise RuntimeError('must not run')\n"
        "def returns_dataframe() -> pl.DataFrame:\n    raise RuntimeError('must not run')\n"
        "def returns_unannotated():\n    raise RuntimeError('must not run')\n",
        encoding="utf-8",
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    configuration = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
    for function_id in (
        "returns_none",
        "returns_scalar",
        "returns_object",
        "returns_dataframe",
        "returns_unannotated",
    ):
        _add_unknown_result_operator(
            configuration,
            function_id,
            function_id,
            ["bearing_temperature"],
            f"{module_name}:{function_id}",
        )
    path = tmp_path / "unknown_signatures.json"
    path.write_text(json.dumps(configuration), encoding="utf-8")

    document = spec.load_spec(path)
    compiled = compiler.Compiler().compile(document)
    unknown_results = {
        invocation.semantics.function_id: invocation for invocation in compiled.invocations
    }

    assert all(
        "return_type" not in unknown_results[function_id].semantics.model_dump()
        for function_id in (
            "returns_none",
            "returns_scalar",
            "returns_object",
            "returns_dataframe",
            "returns_unannotated",
        )
    )
    assert all(
        unknown_results[function_id].semantics.output_features == []
        for function_id in (
            "returns_none",
            "returns_scalar",
            "returns_object",
            "returns_dataframe",
            "returns_unannotated",
        )
    )


def test_compiler_builds_static_plan_from_spec_without_importing_entrypoints(
    tmp_path: pathlib.Path,
) -> None:
    module_name = f"static_build_missing_{tmp_path.name.replace('-', '_')}"
    function_id = "static_compile"
    output_feature = "static_compile_output"
    configuration = json.loads(SPEC_PATH.read_text(encoding="utf-8"))
    profile = configuration["profiles"]["pump_telemetry"]
    profile["features"][output_feature] = {"type": "float"}
    _add_unknown_result_operator(
        configuration,
        function_id,
        function_id,
        ["bearing_temperature"],
        f"{module_name}:calculate",
        [output_feature],
    )
    configuration["functions"][function_id]["args"] = {"scale": {"type": "float"}}
    profile["operators"][function_id]["compute"]["args"] = {"scale": 2.5}

    path = tmp_path / "static_spec.json"
    path.write_text(json.dumps(configuration), encoding="utf-8")
    document = spec.load_spec(path)

    compiled = compiler.Compiler().compile(document)
    invocation = next(
        item for item in compiled.invocations if item.semantics.function_id == function_id
    )
    stage_positions = {
        invocation_id: index
        for index, stage in enumerate(compiled.stages)
        for invocation_id in stage
    }
    input_publishers = [
        item
        for item in compiled.invocations
        if "bearing_temperature" in item.semantics.output_features
    ]

    assert module_name not in sys.modules
    assert all(
        "entrypoint" not in invocation
        for invocation in compiler_plan.to_dict(compiled)["invocations"]
    )
    assert invocation.arguments == {"scale": 2.5}
    assert invocation.semantics.output_features == [output_feature]
    assert input_publishers
    assert all(
        stage_positions[item.id] < stage_positions[invocation.id] for item in input_publishers
    )
    assert compiled == compiler.Compiler().compile(document)


def test_controlled_function_return_annotations_remain_validated() -> None:
    function = spec.load_spec(SPEC_PATH).functions["pump_analytics:ratio"]

    with pytest.raises(ValueError, match="expected a registered dataframe class"):
        inspector.BindingInspection(
            function,
            entrypoint.Signature(
                parameters={},
                return_annotation="int",
            ),
        ).inspect_return_annotation()


def test_compiler_feature_subset_contains_requested_output_and_ancestors() -> None:
    document = spec.load_spec(SPEC_PATH)
    subset = compiler.Compiler().compile(document, features=["health_signal_normalized"])
    normalized = next(
        invocation
        for invocation in subset.invocations
        if "health_signal_normalized" in invocation.semantics.output_features
    )

    assert normalized.semantics.output_features == ["health_signal_normalized"]
    stage_by_id = {
        invocation_id: index
        for index, stage in enumerate(subset.stages)
        for invocation_id in stage.invocation_ids
    }
    ancestors = {
        (invocation.semantics.role, invocation.semantics.function_id)
        for invocation in subset.invocations
        if stage_by_id[invocation.id] < stage_by_id[normalized.id]
    }
    assert {("merge", "merge_by_grain"), ("compute", "pump_io:read_file")} <= ancestors
    assert {
        invocation.semantics.operator_id
        for invocation in subset.invocations
        if invocation.semantics.operator_id == "bearing_temperature_by_pump"
    } == {"bearing_temperature_by_pump"}

    with pytest.raises(ValueError, match=r"Unknown output feature\(s\): missing"):
        compiler.Compiler().compile(document, features=["missing"])
    assert not document.identifier_ids.intersection(document.feature_producers)
    grain_key_output = next(iter(document.identifier_ids))
    with pytest.raises(
        ValueError,
        match=rf"Unknown output feature\(s\): {grain_key_output}",
    ):
        compiler.Compiler().compile(document, features=[grain_key_output])


def test_compiled_inputs_match_each_profile_operator() -> None:
    document = spec.load_spec(SPEC_PATH)
    execution_plan = compiler.Compiler().compile(document)
    profiles = document.profiles

    assert len(profiles) > 1
    for invocation in execution_plan.invocations:
        operator = profiles[invocation.semantics.profile_id].operators[
            invocation.semantics.operator_id
        ]
        if invocation.semantics.role == "merge":
            assert invocation.semantics.input_features == []
            assert invocation.semantics.output_features == []
            continue
        assert invocation.semantics.input_features == operator.input_features
        assert invocation.semantics.output_features == operator.output_features


def test_compiler_feature_subset_uses_source_profile_and_operator_declarations() -> None:
    document = spec.load_spec(SPEC_PATH)
    subset = compiler.Compiler().compile(document, features=["health_signal_normalized"])

    for invocation in subset.invocations:
        operator = document.profiles[invocation.semantics.profile_id].operators[
            invocation.semantics.operator_id
        ]
        if invocation.semantics.role == "merge":
            assert invocation.semantics.input_features == []
            assert invocation.semantics.output_features == []
            continue
        assert invocation.semantics.input_features == operator.input_features
        assert invocation.semantics.output_features == operator.output_features
