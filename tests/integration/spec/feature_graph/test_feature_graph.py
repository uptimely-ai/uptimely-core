import pathlib
import sys

import pytest
from support import examples as example_support

from uptimely import application, spec
from uptimely.cli import cli
from uptimely.spec.feature_graph import models

SPEC_PATH = example_support.EXAMPLES_ROOT / "artifacts/build/spec.json"


def test_graph_metadata_uses_declared_operator_outputs(
    pump_bundle: application.BuildBundle,
) -> None:
    graph = spec.FeatureGraph(pump_bundle.spec_definition)
    rebuilt_features = [
        node.reference
        for node in graph._create_graph()
        if isinstance(node.reference, models.FeatureNode)
    ]
    assert rebuilt_features
    declared_types = {
        feature_id: feature.type
        for profile in graph.spec.profiles.values()
        for feature_id, feature in profile.features.items()
    }
    assert all(feature.data_type == declared_types[feature.name] for feature in rebuilt_features)


@pytest.mark.usefixtures("example_projects")
@pytest.mark.parametrize("debug", [False, True])
def test_graph_cli_inspects_without_exporting(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    debug: bool,
) -> None:
    arguments = [
        "uptimely",
        "feature-graph",
        "--spec",
        str(SPEC_PATH.resolve()),
        "--features",
        "health_signal_normalized",
    ]
    if debug:
        arguments.extend(["--log-level", "debug"])
    monkeypatch.setattr(sys, "argv", arguments)
    monkeypatch.chdir(tmp_path)

    cli.main()

    output = capsys.readouterr().out
    assert "Feature graph:" in output
    assert "Selected feature subset: 2 features" in output
    assert ("Selected feature subset\n" in output) == debug
    assert not list(tmp_path.iterdir())


@pytest.mark.usefixtures("example_projects")
def test_feature_graph_connects_operator_to_feature_outputs() -> None:
    spec_definition = spec.load_spec(SPEC_PATH)
    feature_graph = spec.FeatureGraph(spec_definition)
    pump_profile = spec_definition.profiles["pump"]
    warning_profile = spec_definition.profiles["pump_telemetry_by_hour_when_warning"]
    health_operator_id = example_support.operator_id_for_output(
        pump_profile.operators, "health_signal_normalized"
    )
    flow_rate_operator_id = example_support.operator_id_for_output(
        warning_profile.operators, "recommended_flow_rate"
    )
    pressure_operator_id = example_support.operator_id_for_output(
        warning_profile.operators, "recommended_differential_pressure"
    )
    energy_operator_id = example_support.operator_id_for_output(
        warning_profile.operators, "energy_cost_score"
    )
    converged_operator_id = example_support.operator_id_for_output(
        warning_profile.operators, "converged"
    )

    operator_function_ids = {operator.compute.function for operator in feature_graph.operators}
    assert "pump_analytics:aggregate" in operator_function_ids
    assert "pump_analytics:min_max_scale" in operator_function_ids
    assert "pump_analytics:extract_field" in operator_function_ids
    assert "LazyFrame.with_columns" in operator_function_ids
    assert "extract_converged_flag" not in operator_function_ids
    assert "extract_convergence_flag" not in operator_function_ids
    recommendation_nodes = [
        node
        for node in feature_graph.graph
        if isinstance(node.reference, models.OperatorNode)
        and node.reference.function.id == "pump_analytics:extract_field"
    ]
    recommendation_outputs = {
        neighbor.reference.name
        for operator_node in recommendation_nodes
        for neighbor, _attrs in feature_graph.graph.neighbors(operator_node)
        if isinstance(neighbor.reference, models.FeatureNode)
    }
    assert recommendation_outputs == {
        "recommended_differential_pressure",
        "energy_cost_score",
        "converged",
    }
    assert set().union(*(set(node.reference.features) for node in recommendation_nodes)) == (
        recommendation_outputs
    )

    actual_edges = {
        (
            source.reference.operator_id,
            neighbor_node.reference.name,
        )
        for source in feature_graph.graph
        if isinstance(source.reference, models.OperatorNode)
        for neighbor_node, _attrs in feature_graph.graph.neighbors(source)
        if isinstance(neighbor_node.reference, models.FeatureNode)
    }

    assert ("bearing_temperature_by_pump", "bearing_temperature_max") in actual_edges
    assert (health_operator_id, "health_signal_normalized") in actual_edges
    assert (flow_rate_operator_id, "recommended_flow_rate") in actual_edges
    assert (
        pressure_operator_id,
        "recommended_differential_pressure",
    ) in actual_edges
    assert (energy_operator_id, "energy_cost_score") in actual_edges
    assert (converged_operator_id, "converged") in actual_edges


@pytest.mark.usefixtures("example_projects")
def test_feature_graph_contains_one_node_per_operator() -> None:
    spec_definition = spec.load_spec(SPEC_PATH)
    feature_graph = spec.FeatureGraph(spec_definition)

    operator_nodes = [
        node.reference
        for node in feature_graph.graph
        if isinstance(node.reference, models.OperatorNode)
    ]
    spec_function_ids = set(feature_graph.spec.functions)
    operator_count = sum(len(profile.operators) for profile in spec_definition.profiles.values())
    assert len(operator_nodes) == operator_count
    assert any(operator.operator_id == "bearing_temperature_by_pump" for operator in operator_nodes)
    assert all(operator.function.id in spec_function_ids for operator in operator_nodes)
    assert len({operator.node_id for operator in operator_nodes}) == operator_count
    assert feature_graph.feature_nodes == tuple(
        node.reference
        for node in feature_graph.graph
        if isinstance(node.reference, models.FeatureNode)
    )
    subset = feature_graph.subset(["health_signal_normalized"])
    assert subset.feature_nodes == tuple(
        node.reference for node in subset.graph if isinstance(node.reference, models.FeatureNode)
    )
    assert {feature.name for feature in subset.feature_nodes} <= {
        feature.name for feature in feature_graph.feature_nodes
    }
    assert "bearing_temperature" in feature_graph.input_names
    assert all(isinstance(name, str) for name in feature_graph.input_names)

    graph_text = feature_graph.print_graph()
    assert "OperatorNode(" not in graph_text
    assert "bearing_temperature_by_pump" in graph_text


@pytest.mark.usefixtures("example_projects")
def test_subset_raises_helpful_error_for_missing_output() -> None:
    spec_definition = spec.load_spec(SPEC_PATH)
    feature_graph = spec.FeatureGraph(spec_definition)

    with pytest.raises(ValueError, match=r"Unknown output feature\(s\): temperature_3"):
        feature_graph.subset(["temperature_3"])


@pytest.mark.usefixtures("example_projects")
@pytest.mark.parametrize("subset", [False, True])
def test_graph_rendering_and_explicit_printing(
    capsys: pytest.CaptureFixture[str], subset: bool
) -> None:
    feature_graph = spec.FeatureGraph(spec.load_spec(SPEC_PATH))
    graph = feature_graph.subset(["health_signal_normalized"]) if subset else feature_graph

    graph_text = graph.render_graph()
    assert "health_signal_normalized" in graph_text
    assert capsys.readouterr().out == ""

    assert graph.print_graph() == graph_text
    assert capsys.readouterr().out == graph_text + "\n"
    assert not hasattr(graph, "print")


@pytest.mark.usefixtures("example_projects")
def test_feature_graph_builds_from_profile_feature_bindings() -> None:
    spec_definition = spec.load_spec(SPEC_PATH)
    feature_graph = spec.FeatureGraph(spec_definition)

    assert "bearing_temperature_max" in feature_graph.feature_names
    assert "health_signal_normalized" in feature_graph.feature_names


@pytest.mark.usefixtures("example_projects")
def test_dependency_features_keep_their_producer_profile_without_becoming_source_inputs() -> None:
    feature_graph = spec.FeatureGraph(spec.load_spec(SPEC_PATH))
    features = {
        node.reference.name: node.reference
        for node in feature_graph.graph
        if isinstance(node.reference, models.FeatureNode)
    }

    assert features["bearing_temperature_max"].profile_id == "pump"
    assert (
        features["operating_point_recommendation"].profile_id
        == "pump_telemetry_by_hour_when_warning"
    )
    assert features["bearing_temperature_max"].is_source_input is False
    assert features["operating_point_recommendation"].is_source_input is False
