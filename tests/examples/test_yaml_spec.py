import polars as pl
import pytest
from cooling_pump import analytics
from support import examples as example_support

from uptimely import spec
from uptimely.spec import yaml as yaml_spec

SPEC_PATH = example_support.EXAMPLES_ROOT / "artifacts/build/spec.json"
pytestmark = pytest.mark.usefixtures("example_projects")


def test_aggregate_executes_independently() -> None:
    frame = pl.LazyFrame({"pump": ["a", "a"], "temperature": [10.0, 20.0]})

    result = analytics.aggregate(
        frame, {"temperature": "max"}, ["pump"], {"temperature": "maximum"}
    )

    assert isinstance(result, pl.LazyFrame)
    assert result.collect().to_dicts() == [{"pump": "a", "maximum": 20.0}]
    assert frame.collect().to_dicts() == [
        {"pump": "a", "temperature": 10.0},
        {"pump": "a", "temperature": 20.0},
    ]


def test_pump_dimensions_are_declared_in_spec_order() -> None:
    inferred = yaml_spec.load_spec(example_support.EXAMPLES_ROOT / "spec").dimensions

    assert list(inferred) == ["machine_dimension", "machine_timestamp", "facility_dimension"]
    assert list(inferred["machine_dimension"].resolutions) == [
        "machine",
        "machine_series",
        "machine_category",
    ]
    assert inferred["machine_dimension"].resolutions["machine"].parent == "machine_series"
    assert inferred["machine_dimension"].resolutions["machine_series"].parent == "machine_category"
    assert list(inferred["machine_timestamp"].resolutions) == [
        "timestamp",
        "minute",
        "hour",
        "day",
    ]
    assert inferred["machine_timestamp"].resolutions["timestamp"].parent == "minute"
    assert inferred["machine_timestamp"].resolutions["minute"].parent == "hour"
    assert inferred["machine_timestamp"].resolutions["hour"].parent == "day"
    facility = inferred["facility_dimension"]
    assert list(facility.resolutions) == [
        "server_room",
        "data_center",
    ]
    assert facility.resolutions["server_room"].parent == "data_center"


def test_pump_profiles_have_expected_categories_and_grains() -> None:
    profiles = yaml_spec.load_spec(example_support.EXAMPLES_ROOT / "spec").profiles
    assert profiles["pump_telemetry"].category == "Telemetry"
    assert profiles["pump"].category == "Cooling System"
    assert profiles["constants"].category == "Configuration"
    assert profiles["pump_telemetry"].grain_reference_set == {
        ("machine_dimension", "machine"),
        ("machine_timestamp", "timestamp"),
    }
    assert profiles["pump"].grain_reference_set == {("machine_dimension", "machine")}


def test_function_catalog_contracts_are_independent_of_grain_relationships() -> None:
    spec_definition = yaml_spec.load_spec(example_support.EXAMPLES_ROOT / "spec")

    user_functions = {
        function_id: function
        for function_id, function in spec_definition.functions.root.items()
        if function.entrypoint.startswith(
            ("cooling_pump.analytics:", "cooling_pump.io:", "cooling_pump.merge:")
        )
    }
    assert all(function.category for function in user_functions.values())
    assert user_functions["pump_analytics:aggregate"].category == "aggregate"
    assert user_functions["pump_io:read_pump_telemetry"].category == "read"


def test_recommended_flow_rate_binds_polars_with_columns() -> None:
    spec_definition = spec.load_spec(SPEC_PATH)
    operator = next(
        operator
        for operator in spec_definition.profiles[
            "pump_telemetry_by_hour_when_warning"
        ].operators.values()
        if operator.output_features == ["recommended_flow_rate"]
    )
    template = spec_definition.functions.root[operator.compute.function]

    assert template.entrypoint == "polars.lazyframe.frame:LazyFrame.with_columns"
    assert template.returns == "dataframe"

    assert template.validate_signature is False
    assert operator.compute.inferred_feature_inputs == ("warning_hour_mean_flow_rate",)
    assert operator.output_features == ["recommended_flow_rate"]


def test_example_manifest_parses_complete_spec() -> None:
    spec_definition = spec.load_spec(SPEC_PATH)
    spec_from_directory = spec.load_spec(SPEC_PATH.parent)

    assert spec_from_directory == spec_definition
    assert "facility_dimension" in spec_definition.dimensions
    assert set(spec_definition.profiles) == {
        "pump_telemetry",
        "pump",
        "constants",
        "pump_series",
        "pump_category",
        "pump_telemetry_by_minute",
        "pump_telemetry_when_warning",
        "pump_telemetry_by_hour_when_warning",
        "pump_telemetry_by_hour",
        "pump_telemetry_by_day",
    }
    assert spec_definition.profiles["pump_telemetry"].dimension_ids == [
        "machine_dimension",
        "machine_timestamp",
    ]
    assert spec_definition.profiles["pump_telemetry"].grain_reference_set == {
        ("machine_dimension", "machine"),
        ("machine_timestamp", "timestamp"),
    }
    assert spec_definition.identifiers_by_profile["pump_telemetry"] == [
        "pump_id",
        "timestamp",
    ]
    assert isinstance(spec_definition, spec.Spec)
    assert spec_definition.source.name == "yaml"
    assert spec_definition.source.generated is False
    assert spec_definition.functions["pump_analytics:aggregate"].returns == "dataframe"

    pump_profile = spec_definition.profiles["pump"]
    collapse = pump_profile.operators["bearing_temperature_by_pump"]
    assert (
        collapse.grain_relationships(spec_definition, ("pump", "bearing_temperature_by_pump"))[
            "pump_telemetry"
        ]
        == "collapse"
    )
    assert not hasattr(collapse, "source")
    assert collapse.compute.function == "pump_analytics:aggregate"
    assert "bearing_temperature_max" in collapse.output_features
    assert (
        spec_definition.profiles["pump_telemetry"].operators["read_pump_telemetry"].role
        == "assembly"
    )
    assert (
        spec_definition.profiles["pump_telemetry"].operators["write_pump_telemetry"].role
        == "publish"
    )


def test_yaml_example_matches_exported_spec() -> None:
    authored = yaml_spec.load_spec(example_support.EXAMPLES_ROOT / "spec")
    exported = spec.load_spec(SPEC_PATH)
    assert authored.model_dump() == exported.model_dump()


def test_example_timestamp_order_matches_yaml_declaration() -> None:
    authored = yaml_spec.load_spec(example_support.EXAMPLES_ROOT / "spec")
    exported = spec.load_spec(SPEC_PATH)
    expected = [
        {
            "dimension": "machine_timestamp",
            "resolution": "timestamp",
            "direction": "asc",
        }
    ]
    for spec_definition in (authored, exported):
        assert [
            key.model_dump() for key in spec_definition.profiles["pump_telemetry"].order
        ] == expected
        assert spec_definition.profiles["pump"].order == []
