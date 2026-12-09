import pathlib

import polars as pl
import pytest

from uptimely import compiler
from uptimely.codebase.python import dataframes, entrypoint
from uptimely.engine.runtime import execution, state
from uptimely.inspector import bindings
from uptimely.spec import model as spec_model
from uptimely.spec import serialization, validation
from uptimely.spec import yaml as yaml_spec
from uptimely.spec.validation.rules import bindings as binding_rules


class CustomFrame:
    pass


def custom_frame_transform(dataset: CustomFrame) -> CustomFrame:
    return dataset


def publish_custom_frame(dataset: CustomFrame, features: list[str]) -> None:
    pass


def optional_custom_frame(dataset: CustomFrame | None = None) -> CustomFrame:
    return dataset if dataset is not None else CustomFrame()


def contract_export(value: str) -> None:
    pass


def workflow_category(value: str) -> None:
    pass


def contract_transform(dataset: CustomFrame, column: str, optional: str = "") -> CustomFrame:
    return dataset


def default_argument(value: str = "default") -> None:
    pass


def contract_dataset_export(dataset: str) -> None:
    pass


_COMMON_FUNCTIONS = """functions:
  aggregate:
    entrypoint: cooling_pump.analytics:aggregate
    returns: dataframe
    args:
      dataset: {type: dataframe}
      aggregations: {type: "object{str: string}"}
      dimensions: {type: "array[column_name]"}
      rename: {type: "object{str: column_name}"}
  select_columns:
    entrypoint: cooling_pump.analytics:select_columns
    returns: dataframe
    args:
      dataset: {type: dataframe}
      columns: {type: "array[column_name]"}
      rename: {type: "object{str: column_name}"}
  extract_field:
    entrypoint: cooling_pump.analytics:extract_field
    returns: dataframe
    args:
      dataset: {type: dataframe}
      field: {type: string}
      column: {type: column_name}
      output: {type: column_name}
  read_file:
    entrypoint: cooling_pump.io:read_file
    returns: dataframe
    args:
      source: {type: string}
      columns: {type: "array[column_name]", required: false}
      rename: {type: "object{str: string}", required: false}
      schema: {type: "object{str: string}", required: false}
  write_file:
    entrypoint: cooling_pump.io:write_file
    returns: none
    args:
      dataset: {type: dataframe}
      features: {type: "array[column_name]"}
      output: {type: string}
  custom_frame_transform:
    entrypoint: test_yaml:custom_frame_transform
    returns: dataframe
    args:
      dataset: {type: dataframe}
  optional_custom_frame:
    entrypoint: test_yaml:optional_custom_frame
    returns: dataframe
    args:
      dataset: {type: dataframe, required: false}
  default_argument:
    entrypoint: test_yaml:default_argument
    returns: none
    args:
      value: {type: string, required: false}
  publish_custom_frame:
    entrypoint: test_yaml:publish_custom_frame
    returns: none
    args:
      dataset: {type: dataframe}
      features: {type: "array[string]"}
"""


def _write_yaml(source: pathlib.Path, content: str) -> None:
    source.write_text(f"{_COMMON_FUNCTIONS}\n{content}", encoding="utf-8")


def test_concise_operator_uses_explicit_function_contract(
    tmp_path: pathlib.Path,
) -> None:
    source = tmp_path / "spec.yaml"
    source.write_text(
        f"""
functions:
  contract_export:
    entrypoint: {__name__}:contract_export
    category: export
    returns: any
    args:
      value: {{type: string}}
profiles:
  summary:
    publish:
      export:
        function: contract_export
        args: {{value: hello}}
""",
        encoding="utf-8",
    )

    document = yaml_spec.load_spec(source, validate=False)
    function = document.functions["contract_export"]

    assert function.returns == "any"
    assert function.category == "export"
    assert function.args["value"].type == "string"
    assert function.validate_signature is True
    bindings.BindingsInspection.inspect(document)


def test_yaml_function_contract_and_descriptions_do_not_import_entrypoint(
    tmp_path: pathlib.Path,
) -> None:
    source = tmp_path / "spec.yaml"
    source.write_text(
        """
functions:
  unavailable:
    entrypoint: missing_project_package.analytics:calculate
    returns: none
    description: Stable function description.
    args:
      value:
        type: string
        description: Stable argument description.
profiles:
  summary:
    publish:
      calculate:
        function: unavailable
        args: {value: example}
""",
        encoding="utf-8",
    )

    document = yaml_spec.load_spec(source, validate=False)

    assert document.functions["unavailable"].description == "Stable function description."
    assert (
        document.functions["unavailable"].args["value"].description
        == "Stable argument description."
    )


def test_yaml_function_declaration_requires_argument_contract(tmp_path: pathlib.Path) -> None:
    source = tmp_path / "spec.yaml"
    source.write_text(
        """
functions:
  calculate:
    entrypoint: missing_project_package.analytics:calculate
    returns: none
""",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match=r"functions\.calculate must declare args"):
        yaml_spec.load_spec(source, validate=False)


def test_workflow_classification_is_explicit_and_independent_of_category(
    tmp_path: pathlib.Path,
) -> None:
    source = tmp_path / "spec.yaml"
    source.write_text(
        f"""
functions:
  workflow_category:
    entrypoint: {__name__}:workflow_category
    category: workflow
    returns: any
    args:
      value: {{type: string}}
  contract_export:
    entrypoint: {__name__}:contract_export
    category: export
    returns: any
    args:
      value: {{type: string}}
  named:
    entrypoint: {__name__}:workflow_category
    category: workflow
    returns: any
    args:
      value: {{type: string}}
profiles:
  summary:
    publish:
      implicit:
        function: workflow_category
        args: {{value: first}}
      explicitly_false:
        function: workflow_category
        is_workflow: false
        args: {{value: second}}
      named:
        function: named
        args: {{value: third}}
      workflow:
        function: contract_export
        is_workflow: true
        args: {{value: fourth}}
""",
        encoding="utf-8",
    )

    document = yaml_spec.load_spec(source)
    operators = document.profiles["summary"].operators
    assert document.functions["workflow_category"].category == "workflow"
    assert document.functions["named"].category == "workflow"
    assert document.functions["contract_export"].category == "export"
    assert not operators["implicit"].is_workflow
    assert not operators["explicitly_false"].is_workflow
    assert not operators["named"].is_workflow
    assert operators["workflow"].is_workflow
    plan = compiler.Compiler().compile(document)
    semantics = {
        invocation.semantics.operator_id: invocation.semantics for invocation in plan.invocations
    }
    for name in ("implicit", "explicitly_false", "named"):
        assert not semantics[name].is_workflow
        assert not semantics[name].is_sink
    assert semantics["workflow"].is_workflow
    assert semantics["workflow"].is_sink


@pytest.mark.parametrize("workflow", [False, True])
def test_dataframe_category_does_not_imply_workflow(tmp_path: pathlib.Path, workflow: bool) -> None:
    source = tmp_path / "spec.yaml"
    source.write_text(
        f"""
functions:
  transform:
    entrypoint: {__name__}:custom_frame_transform
    category: workflow
    returns: dataframe
    args:
      dataset: {{type: dataframe}}
profiles:
  readings: {{}}
  summary:
    assembly:
      calculate:
        function: transform
        input: readings
        is_workflow: {str(workflow).lower()}
        outputs: [value]
""",
        encoding="utf-8",
    )

    if workflow:
        with pytest.raises(ValueError, match="Workflow cannot declare dataframe inputs"):
            yaml_spec.load_spec(source)
    else:
        document = yaml_spec.load_spec(source)
        assert not document.profiles["summary"].operators["calculate"].is_workflow


def test_concise_operator_uses_explicit_argument_contract(
    tmp_path: pathlib.Path,
) -> None:
    source = tmp_path / "spec.yaml"
    source.write_text(
        f"""
functions:
  contract_transform:
    entrypoint: {__name__}:contract_transform
    category: transform
    returns: dataframe
    args:
      dataset: {{type: dataframe}}
      column: {{type: column_name}}
profiles:
  summary:
    assembly:
      transform:
        function: contract_transform
        input: readings
        args: {{column: temperature}}
""",
        encoding="utf-8",
    )
    classes = dataframes.DataFrameClasses(eager=[f"{__name__}.CustomFrame"])

    document = yaml_spec.load_spec(source, validate=False)
    function = document.functions["contract_transform"]
    binding = document.profiles["summary"].operators["transform"].compute

    assert function.returns == "dataframe"
    assert function.category == "transform"
    assert {name: arg.type for name, arg in function.args.items()} == {
        "dataset": "dataframe",
        "column": "column_name",
    }
    assert binding.args["dataset"].root == "$profiles.readings.dataset"
    bindings.BindingsInspection.inspect(document, dataframe_classes=classes)


def test_explicit_contract_reports_unknown_binding_arguments(
    tmp_path: pathlib.Path,
) -> None:
    source = tmp_path / "spec.yaml"
    source.write_text(
        f"""
functions:
  contract_dataset_export:
    entrypoint: {__name__}:contract_dataset_export
    returns: none
    validate_signature: false
    args:
      dataset: {{type: dataframe}}
profiles:
  summary:
    publish:
      export:
        function: contract_dataset_export
        input: '@'
        args: {{unexpected: value}}
""",
        encoding="utf-8",
    )

    document = yaml_spec.load_spec(source, validate=False)

    with pytest.raises(ValueError, match="unknown arguments: unexpected"):
        binding_rules.validate_arguments(document)


def test_declared_dataframe_contract_binds_inferred_profile(tmp_path: pathlib.Path) -> None:
    source = tmp_path / "spec.yaml"
    _write_yaml(
        source,
        """
profiles:
  summary:
    assembly:
      calculate:
        function: custom_frame_transform
        input: readings
""",
    )

    document = yaml_spec.load_spec(source, validate=False)

    function = document.functions["custom_frame_transform"]
    assert function.returns == "dataframe"
    assert function.args["dataset"].type == "dataframe"
    assert (
        document.profiles["summary"].operators["calculate"].compute.args["dataset"].root
        == "$profiles.readings.dataset"
    )


def test_declared_optional_arguments_work_across_reused_bindings(tmp_path: pathlib.Path) -> None:
    data = tmp_path / "input.csv"
    data.write_text("temperature,pressure\n10,20\n", encoding="utf-8")
    source = tmp_path / "spec.yaml"
    _write_yaml(
        source,
        f"""
profiles:
  readings:
    assembly:
      read:
        function: read_file
        outputs: [temperature]
        args: {{source: "{data}"}}
  filtered:
    assembly:
      read:
        function: read_file
        outputs: [pressure]
        args:
          source: "{data}"
          columns: [pressure]
""",
    )

    document = yaml_spec.load_spec(source)
    template = document.functions["read_file"]
    assert template.args["source"].required
    assert not template.args["columns"].required
    assert not template.args["rename"].required
    assert not template.args["schema"].required
    signatures = bindings.BindingsInspection.inspect(document)
    plan = compiler.Compiler().compile(document, signatures=signatures)
    arguments = {
        invocation.semantics.profile_id: invocation.arguments for invocation in plan.invocations
    }
    assert arguments["readings"] == {"source": str(data)}
    assert arguments["filtered"] == {"source": str(data), "columns": ["pressure"]}
    restored = serialization.to_document(document)
    assert restored["functions"]["read_file"]["args"]["columns"]["required"] is False
    roundtrip = spec_model.Spec.model_validate(restored)
    validation.validate_spec(roundtrip)
    assert roundtrip == document
    executor = execution.InvocationExecutor(
        {"cooling_pump.io:read_file": entrypoint.Entrypoint("cooling_pump.io:read_file")},
        {},
        state.RuntimeState(),
    )
    results = {
        invocation.semantics.profile_id: executor.execute(
            invocation, executor.resolve_arguments(invocation)
        )
        for invocation in plan.invocations
    }
    assert isinstance(results["readings"], pl.LazyFrame)
    assert results["readings"].collect().to_dicts() == [{"temperature": 10, "pressure": 20}]
    assert isinstance(results["filtered"], pl.LazyFrame)
    assert results["filtered"].collect().to_dicts() == [{"pressure": 20}]


def test_optional_dataframe_can_be_omitted_or_explicitly_bound(
    tmp_path: pathlib.Path,
) -> None:
    source = tmp_path / "spec.yaml"
    _write_yaml(
        source,
        """
profiles:
  first:
    assembly:
      create:
        function: optional_custom_frame
        outputs: [first_value]
  second:
    assembly:
      copy:
        function: optional_custom_frame
        input: first
        outputs: [second_value]
  third:
    assembly:
      copy:
        function: optional_custom_frame
        inputs: [first_value]
        outputs: [third_value]
""",
    )
    classes = dataframes.DataFrameClasses(eager=[f"{__name__}.CustomFrame"])

    document = yaml_spec.load_spec(source)
    assert not document.functions["optional_custom_frame"].args["dataset"].required
    assert document.functions["optional_custom_frame"].frame_signature == (None, 1)
    assert document.profiles["first"].operators["create"].compute.args == {}
    assert (
        document.profiles["second"].operators["copy"].compute.args["dataset"].root
        == "$profiles.first.dataset"
    )
    assert (
        document.profiles["third"].operators["copy"].compute.args["dataset"].root
        == "$profiles.first.dataset"
    )
    signatures = bindings.BindingsInspection.inspect(document, dataframe_classes=classes)
    plan = compiler.Compiler().compile(document, signatures=signatures)
    invocations = {item.semantics.profile_id: item for item in plan.invocations}
    assert invocations["first"].arguments == {}
    assert invocations["first"].semantics.argument_types == {}
    assert "dataset" in invocations["second"].arguments


def test_declared_required_arguments_remain_required(tmp_path: pathlib.Path) -> None:
    source = tmp_path / "spec.yaml"
    _write_yaml(
        source,
        """
profiles:
  readings:
    assembly:
      read:
        function: read_file
        outputs: [temperature]
""",
    )

    with pytest.raises(ValueError, match="missing arguments: source"):
        yaml_spec.load_spec(source)


def test_declared_optional_argument_can_use_callable_default(tmp_path: pathlib.Path) -> None:
    source = tmp_path / "spec.yaml"
    _write_yaml(
        source,
        """
profiles:
  summary:
    publish:
      operation:
        function: default_argument
""",
    )

    document = yaml_spec.load_spec(source)
    assert not document.functions["default_argument"].args["value"].required
    bindings.BindingsInspection.inspect(document)


def test_publish_declarations_become_profile_operators(tmp_path: pathlib.Path) -> None:
    source = tmp_path / "spec.yaml"
    _write_yaml(
        source,
        """
profiles:
  summary:
    features:
      value: {}
    publish:
      write_results:
        function: publish_custom_frame
        args:
          features: ["$input.value"]
""",
    )
    document = yaml_spec.load_spec(source, validate=False)

    profile = document.profiles["summary"]
    assert list(profile.operators) == ["write_results"]
    assert profile.operators["write_results"].compute.args["dataset"].root == "$profiles.@.dataset"
    assert list(serialization.to_document(document)["profiles"]["summary"]["operators"]) == [
        "write_results"
    ]
    assert document.functions["publish_custom_frame"].returns == "none"


def test_directory_paths_and_indexes_compose_spec(tmp_path: pathlib.Path) -> None:
    (tmp_path / "index.yaml").write_text("name: Example\n", encoding="utf-8")
    profiles = tmp_path / "profiles"
    profiles.mkdir()
    (profiles / "pump.yaml").write_text(
        "name: Pump\nfeatures:\n  pressure:\n    type: float\n", encoding="utf-8"
    )
    pump = profiles / "pump"
    pump.mkdir()
    (pump / "index.yml").write_text("category: Equipment\n", encoding="utf-8")
    (pump / "features.yaml").write_text("pressure:\n  type: float\n  unit: bar\n", encoding="utf-8")
    (pump / "grain.yaml").write_text("[]\n", encoding="utf-8")

    document = yaml_spec.load_spec(tmp_path, validate=False)

    assert document.name == "Example"
    assert document.profiles["pump"].category == "Equipment"
    assert document.profiles["pump"].features["pressure"].unit == "bar"
    assert document.profiles["pump"].grain == []


@pytest.mark.parametrize(
    ("first", "second"),
    [("value: [1, 2]\n", "value: [2, 1]\n"), ("value: true\n", "value: 1\n")],
)
def test_conflicting_fragments_report_both_files(
    tmp_path: pathlib.Path, first: str, second: str
) -> None:
    original = tmp_path / "index.yaml"
    original.write_text(f"profiles:\n  pump:\n    {first}", encoding="utf-8")
    path = tmp_path / "profiles"
    path.mkdir()
    other = path / "pump.yaml"
    other.write_text(second, encoding="utf-8")

    with pytest.raises(ValueError, match=r"profiles\.pump\.value") as error:
        yaml_spec.load_document(tmp_path)
    assert str(original) in str(error.value)
    assert str(other) in str(error.value)


@pytest.mark.parametrize(
    "content",
    [
        "name: one\nname: two\n",
        "name: !!python/object/apply:os.system ['echo unsafe']\n",
        "name: 2026-01-01\n",
        "name: .inf\n",
        "1: value\n",
    ],
)
def test_invalid_yaml_values_include_source_path(tmp_path: pathlib.Path, content: str) -> None:
    source = tmp_path / "spec.yaml"
    source.write_text(content, encoding="utf-8")
    with pytest.raises(ValueError, match="spec.yaml"):
        yaml_spec.load_document(source)


def test_yaml_aliases_and_yaml_12_scalars(tmp_path: pathlib.Path) -> None:
    source = tmp_path / "spec.yaml"
    source.write_text("first: &value [on, off]\nsecond: *value\n", encoding="utf-8")
    document = yaml_spec.load_document(source)
    assert document == {"first": ["on", "off"], "second": ["on", "off"]}
    document["first"].append("other")
    assert document["second"] == ["on", "off"]


def test_recursive_yaml_alias_fails(tmp_path: pathlib.Path) -> None:
    source = tmp_path / "spec.yaml"
    source.write_text("value: &recursive [*recursive]\n", encoding="utf-8")
    with pytest.raises(ValueError, match="recursive"):
        yaml_spec.load_document(source)


def test_concise_operator_uses_declared_contract_and_infers_interfaces(
    tmp_path: pathlib.Path,
) -> None:
    source = tmp_path / "spec.yaml"
    _write_yaml(
        source,
        """
profiles:
  summary:
    grain: [machine.pump]
    assembly:
      aggregate:
        function: aggregate
        input: readings
        merge: default
        args:
          aggregations:
            "$input.temperature": max
          dimensions: [pump_id]
          rename:
            temperature: "$output.maximum"
""",
    )
    document = yaml_spec.load_spec(source, validate=False)
    profile = document.profiles["summary"]
    operator = profile.operators["aggregate"]

    assert profile.grain[0].dimension == "machine"
    assert profile.grain[0].resolution == "pump"
    assert operator.input_features == ["temperature"]
    assert operator.output_features == ["maximum"]
    assert "maximum" in profile.features
    assert operator.compute.args["dataset"].root == "$profiles.readings.dataset"
    assert operator.compute.args["aggregations"].root == {"temperature": "max"}
    assert operator.compute.args["rename"].root == {"temperature": "$features.maximum"}
    assert operator.merge is not None
    assert operator.merge.function == "merge_by_grain"
    function = document.functions["aggregate"]
    assert function.entrypoint == "cooling_pump.analytics:aggregate"
    assert function.returns == "dataframe"
    assert function.args["dataset"].type == "dataframe"


def test_concise_operator_supports_explicit_function_alias(tmp_path: pathlib.Path) -> None:
    source = tmp_path / "spec.yaml"
    source.write_text(
        """
functions:
  my_aggregate:
    entrypoint: cooling_pump.analytics:aggregate
    returns: dataframe
    args:
      dataset: {type: dataframe}
      aggregations: {type: "object{str: string}"}
      dimensions: {type: "array[string]"}
      rename: {type: "object{str: string}"}
profiles:
  summary:
    assembly:
      calculate:
        function: my_aggregate
        input: readings
        inputs: [temperature]
        outputs: [maximum]
        args:
          aggregations: {temperature: max}
          dimensions: [pump_id]
          rename: {temperature: maximum}
""",
        encoding="utf-8",
    )
    document = yaml_spec.load_spec(source, validate=False)
    assert document.profiles["summary"].operators["calculate"].compute.function == "my_aggregate"
    assert document.functions["my_aggregate"].entrypoint == "cooling_pump.analytics:aggregate"


def test_feature_metadata_reference_is_not_a_data_dependency(tmp_path: pathlib.Path) -> None:
    source = tmp_path / "spec.yaml"
    _write_yaml(
        source,
        """
profiles:
  summary:
    features:
      temperature: {}
    assembly:
      extract:
        function: extract_field
        args:
          column: "$input.temperature"
          field: "$features.metadata.name"
          output: "$output.value"
""",
    )
    document = yaml_spec.load_spec(source, validate=False)
    assert document.profiles["summary"].operators["extract"].input_features == ["temperature"]


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ("function: builtins:len\ninput: readings", "no declarative definition"),
        (
            "function: aggregate\nargs:\n  aggregations:\n"
            '    "$input.temperature": max\n    temperature: min',
            "Duplicate argument key",
        ),
    ],
)
def test_concise_operator_reports_invalid_declarations(
    tmp_path: pathlib.Path, body: str, message: str
) -> None:
    source = tmp_path / "spec.yaml"
    indented = "\n".join(f"        {line}" for line in body.splitlines())
    _write_yaml(
        source,
        f"profiles:\n  summary:\n    assembly:\n      calculate:\n{indented}\n",
    )
    with pytest.raises(ValueError, match=message):
        yaml_spec.load_spec(source, validate=False)


def test_function_entrypoint_is_not_an_implicit_function_id(tmp_path: pathlib.Path) -> None:
    source = tmp_path / "spec.yaml"
    source.write_text(
        """
functions:
  aggregate:
    entrypoint: cooling_pump.io:read_file
    returns: dataframe
    args:
      source: {type: string}
      columns: {type: "array[column_name]", required: false}
      rename: {type: "object{str: string}", required: false}
      schema: {type: "object{str: string}", required: false}
profiles:
  summary:
    assembly:
      calculate:
        function: cooling_pump.analytics:aggregate
        input: readings
        args:
          aggregations: {"$input.temperature": max}
          dimensions: [pump_id]
          rename: {temperature: "$output.maximum"}
""",
        encoding="utf-8",
    )
    with pytest.raises(
        ValueError, match=r"summary\.assembly\.calculate.*no declarative definition"
    ):
        yaml_spec.load_spec(source, validate=False)


def test_dataframe_source_inference_uses_all_profile_outputs(tmp_path: pathlib.Path) -> None:
    source = tmp_path / "spec.yaml"
    _write_yaml(
        source,
        """
profiles:
  summary:
    assembly:
      select:
        function: select_columns
        args:
          columns: ["$input.temperature"]
          rename: {temperature: "$output.maximum"}
      write:
        function: write_file
        args:
          features: ["$input.maximum"]
          output: result.csv
  readings:
    assembly:
      read:
        function: read_file
        outputs: [temperature]
        args:
          source: readings.csv
""",
    )
    document = yaml_spec.load_spec(source, validate=False)
    operators = document.profiles["summary"].operators
    assert operators["select"].compute.args["dataset"].root == "$profiles.readings.dataset"
    assert operators["write"].compute.args["dataset"].root == "$profiles.@.dataset"
    assert document.profiles["readings"].features["temperature"].id == "temperature"


def test_dataframe_source_uses_explicit_inputs_and_ignores_keys(tmp_path: pathlib.Path) -> None:
    source = tmp_path / "spec.yaml"
    _write_yaml(
        source,
        """
dimensions:
  machine:
    resolutions:
      pump: {key: pump_id, type: string}
profiles:
  readings:
    grain: [machine.pump]
    features:
      temperature: {}
  summary:
    assembly:
      select:
        function: select_columns
        inputs: [pump_id, temperature]
        args:
          columns: [pump_id, temperature]
          rename: {}
""",
    )
    document = yaml_spec.load_spec(source, validate=False)
    binding = document.profiles["summary"].operators["select"].compute
    assert binding.args["dataset"].root == "$profiles.readings.dataset"


def test_dataframe_source_uses_inferred_output_in_later_profile(tmp_path: pathlib.Path) -> None:
    source = tmp_path / "spec.yaml"
    _write_yaml(
        source,
        """
profiles:
  summary:
    assembly:
      select:
        function: select_columns
        args:
          columns: ["$input.temperature"]
          rename: {}
  readings:
    assembly:
      select:
        function: extract_field
        args:
          dataset: "$profiles.raw.dataset"
          column: value
          field: temperature
          output: "$output.temperature"
""",
    )
    document = yaml_spec.load_spec(source, validate=False)
    assert (
        document.profiles["summary"].operators["select"].compute.args["dataset"].root
        == "$profiles.readings.dataset"
    )


@pytest.mark.parametrize(
    ("profiles", "inputs", "detail"),
    [
        ("", "[]", "no non-key input features"),
        ("", "[temperature]", "temperature: no owner"),
        (
            "  readings: {features: {temperature: {}}}\n"
            "  duplicate: {features: {temperature: {}}}\n",
            "[temperature]",
            "temperature: readings, duplicate",
        ),
        (
            "  readings: {features: {temperature: {}}}\n  other: {features: {pressure: {}}}\n",
            "[temperature, pressure]",
            "temperature: readings, pressure: other",
        ),
    ],
)
def test_unresolved_dataframe_source_requires_explicit_binding(
    tmp_path: pathlib.Path, profiles: str, inputs: str, detail: str
) -> None:
    source = tmp_path / "spec.yaml"
    _write_yaml(
        source,
        f"""profiles:
{profiles}  summary:
    assembly:
      select:
        function: select_columns
        inputs: {inputs}
        args:
          columns: []
          rename: {{}}
""",
    )
    with pytest.raises(ValueError, match=r"profiles\.summary\.assembly\.select") as error:
        yaml_spec.load_spec(source, validate=False)
    assert detail in str(error.value)
    assert "Bind args.dataset explicitly" in str(error.value)


def test_explicit_dataframe_argument_needs_no_inferred_source(tmp_path: pathlib.Path) -> None:
    source = tmp_path / "spec.yaml"
    _write_yaml(
        source,
        """
profiles:
  summary:
    assembly:
      select:
        function: select_columns
        args:
          dataset: "$profiles.readings.dataset"
          columns: []
          rename: {}
""",
    )
    document = yaml_spec.load_spec(source, validate=False)
    binding = document.profiles["summary"].operators["select"].compute
    assert binding.args["dataset"].root == "$profiles.readings.dataset"


def test_multiple_dataframe_arguments_require_explicit_bindings(tmp_path: pathlib.Path) -> None:
    source = tmp_path / "spec.yaml"
    source.write_text(
        """
functions:
  combine:
    entrypoint: cooling_pump.analytics:select_columns
    returns: dataframe
    validate_signature: false
    args:
      left: {type: dataframe}
      right: {type: dataframe}
profiles:
  summary:
    assembly:
      combine:
        function: combine
""",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Cannot determine the single dataframe argument"):
        yaml_spec.load_spec(source, validate=False)
