"""Tests for JSON-ready Explorer presentation data."""

import dataclasses
import datetime
import json
import pathlib

import pytest
from cooling_pump import analytics
from support import examples as example_support

from uptimely import application, spec
from uptimely.explorer.build import presentation
from uptimely.project import python_imports
from uptimely.spec import operator_bindings


def test_build_presentation_data_returns_versioned_json_structures(
    example_bundle_factory: example_support.BundleFactory,
) -> None:
    bundle = example_bundle_factory(features=("health_signal_normalized",))

    data = presentation.build_presentation_data(
        bundle.spec_definition,
        bundle.execution_plan,
        features=["health_signal_normalized"],
    )
    serialized = json.dumps(data)

    assert data["format_version"] == presentation.EXPLORER_FORMAT_VERSION
    datetime.datetime.fromisoformat(data["build"]["built_at"])
    assert data["project"]["name"] == bundle.spec_definition.name
    assert data["scope"]["features"] == ["health_signal_normalized"]
    assert data["scope"]["is_scoped"]
    assert data["catalogs"]["configuration"]
    assert data["catalogs"]["binding_contracts"] == {
        name: json.loads(json.dumps(dataclasses.asdict(contract)))
        for name, contract in operator_bindings.OPERATOR_BINDINGS.items()
    }
    pump = data["catalogs"]["configuration"]["profiles"]["pump"]
    workflow = next(item for item in pump["operators"].values() if item.get("is_workflow"))
    assert workflow["binding_contract"] == data["catalogs"]["binding_contracts"]["compute"]
    merged = next(item for item in pump["operators"].values() if item.get("merge"))
    assert merged["merge_contract"] == data["catalogs"]["binding_contracts"]["merge"]
    assert {
        tuple(function["frame_signature"])
        for function in data["catalogs"]["configuration"]["functions"].values()
    } >= {(0, 1), (1, 0), (1, 1), (2, 1), (None, None)}
    assert all(
        operator["execution_form"]
        == bundle.spec_definition.operators_by_key[(profile_id, operator_id)].execution_form
        for profile_id, profile in data["catalogs"]["configuration"]["profiles"].items()
        for operator_id, operator in profile["operators"].items()
    )
    assert all(
        "binding_roles" in operator and "grain_relationships" in operator
        for profile in data["catalogs"]["configuration"]["profiles"].values()
        for operator in profile["operators"].values()
    )
    assert all(
        operator["grain_relationships"]
        == [
            {"source_profile": source, "relationship": relationship}
            for source, relationship in bundle.spec_definition.operators_by_key[
                (profile_id, operator_id)
            ]
            .grain_relationships(bundle.spec_definition, (profile_id, operator_id))
            .items()
        ]
        for profile_id, profile in data["catalogs"]["configuration"]["profiles"].items()
        for operator_id, operator in profile["operators"].items()
    )
    assert data["catalogs"]["configuration"]["profiles"]["pump"]["scope"] == (
        "Cooling-pump telemetry and external workflow inputs for data centers"
    )
    assert data["graphs"]["feature_lineage"]["nodes"]
    assert data["graphs"]["invocation_lineage"]["nodes"]
    assert data["plan"]["stage_count"] == len(bundle.execution_plan.execution_stages)
    assert data["stages"]
    assert data["animation"]["stages"]
    merge_steps = [
        step for stage in data["stages"] for step in stage["steps"] if step["role"] == "merge"
    ]
    merge_nodes = [
        node for node in data["graphs"]["invocation_lineage"]["nodes"] if node["role"] == "merge"
    ]
    assert merge_steps
    assert merge_nodes
    assert len(merge_steps) == sum(
        invocation.semantics.role == "merge" for invocation in bundle.execution_plan.invocations
    )
    assert all(step["merge_dataset"] and step["fragment_source"] for step in merge_steps)
    assert all(node["merge_keys"] is not None for node in merge_nodes)
    assert all(step["role"] == "merge" and step["result"] == "target" for step in merge_steps)
    assert any(
        link["dependency_type"] == "fragment"
        for link in data["graphs"]["invocation_lineage"]["links"]
    )
    assert data["plan"]["invocation_role_counts"] == [
        list(item) for item in bundle.execution_plan.count_per_role.items()
    ]
    assert "graph_data" not in serialized
    assert "invocation_lineage_data" not in serialized


def test_build_snapshot_preserves_complete_function_example(
    example_projects: pathlib.Path,
) -> None:
    snapshot = json.loads(
        (example_projects / application.EXPLORER_DATA_FILE).read_text(encoding="utf-8")
    )
    configuration = snapshot["catalogs"]["configuration"]["functions"]
    function = configuration["pump_analytics:operation_point_optimization"]
    examples = function["doc"]["examples"]

    assert len(examples) == 1
    assert examples[0].startswith('frame = pl.LazyFrame(\n    {"pressure":')
    assert '\n)\nfeatures = ["pressure", "flow", "power", "temp", "vib"]\n' in examples[0]
    assert examples[0].endswith('["converged"]\nTrue')
    assert (
        snapshot["catalogs"]["function_groups"]["estimate"][
            "pump_analytics:operation_point_optimization"
        ]["doc"]["examples"]
        == examples
    )


def test_saved_explorer_snapshot_matches_rebuilt_spec_and_plan(
    pump_bundle: application.BuildBundle,
) -> None:
    saved = json.loads(
        (pump_bundle.project_root / application.EXPLORER_DATA_FILE).read_text(encoding="utf-8")
    )
    project = application.Uptimely(pump_bundle.project_root)
    with python_imports.expose(pump_bundle.project_root, src_path=project.config.code.src):
        rebuilt = presentation.build_presentation_data(
            pump_bundle.spec_definition,
            pump_bundle.execution_plan,
            features=pump_bundle.manifest.features,
            project_root=pump_bundle.project_root,
            build_manifest=pump_bundle.manifest,
        )

    rebuilt["build"]["built_at"] = saved["build"]["built_at"]
    assert saved == json.loads(presentation.serialize_presentation_data(rebuilt))
    assert saved["format_version"] == 5
    assert saved["build"]["uptimely_version"] == pump_bundle.manifest.uptimely_version


def test_presentation_follows_referenced_results_and_stage_order(
    pump_bundle: application.BuildBundle,
) -> None:
    execution_plan = pump_bundle.execution_plan
    data = presentation.build_presentation_data(pump_bundle.spec_definition, execution_plan)
    merge = next(
        invocation
        for invocation in execution_plan.invocations
        if invocation.semantics is not None and invocation.semantics.role == "merge"
    )
    producer = next(
        invocation
        for invocation in execution_plan.invocations
        if invocation.returns == merge.arguments["fragment"]
    )

    assert {
        "source": producer.id,
        "target": merge.id,
        "dependency_type": "fragment",
    } in data["graphs"]["invocation_lineage"]["links"]
    assert [[step["invocation_id"] for step in stage["steps"]] for stage in data["stages"]] == [
        [invocation.id for invocation in stage] for stage in execution_plan.execution_stages
    ]
    assert [[step["invocation_id"] for step in stage] for stage in data["animation"]["stages"]] == [
        [invocation.id for invocation in stage] for stage in execution_plan.execution_stages
    ]


def test_topology_shows_logical_score_inputs_not_same_stage_dataframe_order(
    pump_bundle: application.BuildBundle,
) -> None:
    data = presentation.build_presentation_data(
        pump_bundle.spec_definition, pump_bundle.execution_plan
    )
    topology = data["graphs"]["invocation_lineage"]
    nodes = {
        node["function_id"]: node
        for node in topology["nodes"]
        if node["profile_id"] == "pump_telemetry"
        and node["function_id"] in {"pump_analytics:ratio", "pump_analytics:pump_health_score"}
    }
    deltas = [
        node
        for node in topology["nodes"]
        if node["profile_id"] == "pump_telemetry" and node["function_id"] == "pump_analytics:delta"
    ]
    ratio = nodes["pump_analytics:ratio"]
    score = nodes["pump_analytics:pump_health_score"]
    assert len(deltas) == 2
    assert all(delta["stage"] == ratio["stage"] for delta in deltas)
    links = {(link["source"], link["target"]) for link in topology["links"]}
    assert all((node["id"], score["id"]) in links for node in [ratio, *deltas])
    assert all((ratio["id"], delta["id"]) not in links for delta in deltas)
    assert set(score["dependency_ids"]) >= {node["id"] for node in [ratio, *deltas]}

    feature_graph = data["graphs"]["feature_lineage"]
    score_operator = next(
        node
        for node in feature_graph["nodes"]
        if node.get("is_operator") and node.get("function_id") == "pump_analytics:pump_health_score"
    )
    features_by_id = {node["id"]: node.get("feature_id") for node in feature_graph["nodes"]}
    assert {
        features_by_id[link["source"]]
        for link in feature_graph["links"]
        if link["target"] == score_operator["id"]
    } == {"bearing_temperature_delta", "vibration_delta", "pressure_flow_efficiency"}


def test_presentation_captures_project_source_in_catalog_and_snapshot(
    pump_bundle: application.BuildBundle,
) -> None:
    assert analytics.__file__ is not None
    root = pathlib.Path(analytics.__file__).resolve().parents[1]
    data = presentation.build_presentation_data(
        pump_bundle.spec_definition, pump_bundle.execution_plan, project_root=root
    )
    serialized = json.loads(presentation.serialize_presentation_data(data))
    function = serialized["catalogs"]["configuration"]["functions"]["pump_analytics:ratio"]
    assert function["source_origin"] == "project"
    assert (
        serialized["catalogs"]["function_groups"]["calculate"]["pump_analytics:ratio"][
            "source_origin"
        ]
        == "project"
    )


def test_presentation_captures_installed_distribution_origin(
    pump_bundle: application.BuildBundle, tmp_path: pathlib.Path
) -> None:
    pump_bundle.spec_definition.functions[
        "pump_analytics:ratio"
    ].entrypoint = "polars:thread_pool_size"

    data = presentation.build_presentation_data(
        pump_bundle.spec_definition, pump_bundle.execution_plan, project_root=tmp_path
    )
    serialized = json.loads(presentation.serialize_presentation_data(data))
    function = serialized["catalogs"]["configuration"]["functions"]["pump_analytics:ratio"]
    assert function["source_origin"] == "third_party"
    assert function["source_distribution"] == "polars"
    assert (
        serialized["catalogs"]["function_groups"]["calculate"]["pump_analytics:ratio"][
            "source_origin"
        ]
        == "third_party"
    )


def test_reexport_uses_implementation_origin_not_local_module(
    pump_bundle: application.BuildBundle, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "reexport_provenance_fixture.py").write_text(
        "from polars import thread_pool_size as calculate\n", encoding="utf-8"
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    pump_bundle.spec_definition.functions[
        "pump_analytics:ratio"
    ].entrypoint = "reexport_provenance_fixture:calculate"

    data = presentation.build_presentation_data(
        pump_bundle.spec_definition, pump_bundle.execution_plan, project_root=tmp_path
    )

    function = data["catalogs"]["configuration"]["functions"]["pump_analytics:ratio"]
    assert function["source_origin"] == "third_party"
    assert function["source_distribution"] == "polars"


def test_project_build_persists_source_origin(
    pump_bundle: application.BuildBundle, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "source_provenance_fixture.py").write_text(
        "import polars as pl\n"
        "def calculate(dataset: pl.LazyFrame, numerator_features: list[str], "
        "denominator_features: list[str], output: str, scale: float = 1.0) -> pl.LazyFrame:\n"
        "    return dataset\n",
        encoding="utf-8",
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    pump_bundle.spec_definition.functions[
        "pump_analytics:ratio"
    ].entrypoint = "source_provenance_fixture:calculate"
    source = tmp_path / "source.json"
    spec.write_document(pump_bundle.spec_definition, source)

    application.build(tmp_path, json_spec=source)

    snapshot = json.loads((tmp_path / application.EXPLORER_DATA_FILE).read_text(encoding="utf-8"))
    assert (
        snapshot["catalogs"]["configuration"]["functions"]["pump_analytics:ratio"]["source_origin"]
        == "project"
    )
    assert (
        snapshot["catalogs"]["function_groups"]["calculate"]["pump_analytics:ratio"][
            "source_origin"
        ]
        == "project"
    )
