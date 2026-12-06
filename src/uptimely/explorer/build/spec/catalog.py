"""Prepare Explorer spec catalog data."""

from __future__ import annotations

import dataclasses
import datetime
import pathlib
import typing

from uptimely.explorer.build.code import functions as code_functions
from uptimely.inspector import models as inspection_models
from uptimely.inspector import spec as spec_inspector
from uptimely.spec import model as spec_model
from uptimely.spec import operator_bindings, selectors

__all__ = [
    "ExplorerContext",
    "ExplorerSummary",
    "_build_context",
    "build_context",
    "_feature_data",
]


@dataclasses.dataclass(frozen=True)
class ExplorerSummary:
    """Typed summary values displayed in the explorer overview."""

    profile_count: int
    operator_count: int
    dimension_count: int
    feature_count: int
    bound_feature_count: int
    function_count: int
    feature_buckets: dict[str, int]
    computed_feature_count: int
    function_buckets: dict[str, int]


@dataclasses.dataclass(frozen=True)
class ExplorerContext:
    """Spec catalog metadata for one Explorer presentation."""

    configuration: dict[str, typing.Any]
    summary: ExplorerSummary
    feature_dependencies: list[dict[str, typing.Any]]
    generated_at: str | None = None


def build_context(
    context: ExplorerContext,
) -> dict[str, object]:
    """Prepare catalog data for the Explorer presentation.

    Args:
        context: Reference data shared with the Explorer presentation.

    Returns:
        Spec metadata and function groups for the catalog views.
    """
    data = dataclasses.asdict(context)
    groups: dict[str, dict[str, typing.Any]] = {}
    for function_id, function in context.configuration["functions"].items():
        groups.setdefault(function.get("category") or "Uncategorized", {})[function_id] = function
    data["function_groups"] = groups
    return data


def _feature_data(
    spec_definition: spec_model.Spec,
) -> tuple[list[dict], list[dict], set[str]]:
    """Collect operator-produced feature metadata and calculated feature references."""
    fragment_features: list[dict] = []
    calculated_features: list[dict] = []
    seen_inputs: set[tuple[str, str]] = set()
    for key, operator in spec_definition.operator_items:
        dataset = spec_definition.profiles_by_key[key[0]]
        for feature_id in operator.output_features:
            if feature_id in spec_definition.key_ids_by_profile[key[0]]:
                continue
            metadata = dataset.features.get(feature_id)
            feature = (
                metadata.model_dump(mode="json", exclude_none=True) if metadata is not None else {}
            )
            feature["id"] = feature_id
            if operator.produces_target_features(spec_definition, key):
                calculated_features.append(
                    {
                        **feature,
                        "compute": operator.compute.model_dump(mode="json", exclude_none=True),
                        "inputs": operator.interface.inputs,
                    }
                )
            elif (dataset.id, feature_id) not in seen_inputs:
                fragment_features.append(feature)
                seen_inputs.add((dataset.id, feature_id))
    referenced_features = {
        dependency
        for calculation in calculated_features
        for dependency in (
            reference.removeprefix(selectors.FEATURE_PREFIX)
            for reference in calculation.get("inputs", [])
        )
    }
    return fragment_features, calculated_features, referenced_features


def _build_context(
    spec_definition: spec_model.Spec,
    include_generated_at: bool,
    project_root: pathlib.Path | None = None,
    inspection: inspection_models.Inspection | None = None,
    include_inspection: bool = True,
) -> ExplorerContext:
    """Build typed Explorer catalog data from a spec document model."""
    configuration = spec_definition.model_dump(mode="json", exclude_none=True)
    dimensions = configuration.get("dimensions", {})
    function_definitions = configuration.get("functions", {})
    function_groups: dict[str, dict[str, dict[str, typing.Any]]] = {}
    for function_id, function in function_definitions.items():
        if not isinstance(function, dict):
            continue
        function["frame_signature"] = list(spec_definition.functions[function_id].frame_signature)
        category = function.get("category") or "Uncategorized"
        function_groups.setdefault(category, {})[function_id] = function
        function["declared_returns"] = function["returns"]
        function["operator_usages"] = []
    for key, operator in spec_definition.operator_items:
        relationships_by_source = operator.grain_relationships(spec_definition, key)
        relationships = [
            {
                "source_profile": (
                    spec_definition.profiles_by_key[source].id if source is not None else None
                ),
                "relationship": relationship,
            }
            for source, relationship in relationships_by_source.items()
        ]
        operator_data = configuration["profiles"][key[0]]["operators"][key[1]]
        operator_data["binding_contract"] = dataclasses.asdict(
            operator_bindings.OPERATOR_BINDINGS["compute"]
        )
        if operator.merge is not None:
            operator_data["merge_contract"] = dataclasses.asdict(
                operator_bindings.OPERATOR_BINDINGS["merge"]
            )
        operator_data["execution_form"] = operator.execution_form
        operator_data["binding_roles"] = list(operator.binding_roles)
        operator_data["grain_relationships"] = relationships
        operator_data["source_status"] = operator.source_details(spec_definition, key)[1]
        operator_data["produces_target_features"] = operator.produces_target_features(
            spec_definition, key
        )
        for role, binding in operator.bindings.items():
            function = function_definitions[binding.function]
            function["operator_usages"].append(
                {
                    "profile": key[0],
                    "operator": operator.id,
                    "role": role,
                    "execution_form": operator.execution_form,
                    "grain_relationships": relationships,
                }
            )
    if include_inspection:
        if inspection is None:
            inspection = spec_inspector.SpecInspector.inspect(spec_definition, project_root)
        inspection.validate_spec(spec_definition)
        code_functions.enrich_functions(function_definitions, inspection)
    (
        fragment_features,
        calculated_features,
        referenced_features,
    ) = _feature_data(spec_definition)
    feature_buckets = {
        "input": len(fragment_features),
        "intermediate": sum(
            calculation["id"] in referenced_features for calculation in calculated_features
        ),
        "output": sum(
            calculation["id"] not in referenced_features for calculation in calculated_features
        ),
    }
    function_buckets = {category: len(group) for category, group in function_groups.items()}
    profile_count = len(spec_definition.profiles)
    operator_count = len(spec_definition.operator_items)
    summary = ExplorerSummary(
        profile_count=profile_count,
        operator_count=operator_count,
        dimension_count=len(dimensions),
        feature_count=len([*fragment_features, *calculated_features]),
        bound_feature_count=len(calculated_features),
        function_count=sum(
            len(group) for group in function_groups.values() if isinstance(group, dict)
        ),
        feature_buckets=feature_buckets,
        computed_feature_count=feature_buckets["intermediate"] + feature_buckets["output"],
        function_buckets=function_buckets,
    )
    dependencies = [
        {
            "function": operator.compute.function,
            "execution_form": operator.execution_form,
            "binding_roles": list(operator.binding_roles),
            "grain_relationships": [
                {
                    "source_profile": (
                        spec_definition.profiles_by_key[source].id if source is not None else None
                    ),
                    "relationship": relationship,
                }
                for source, relationship in operator.grain_relationships(
                    spec_definition, key
                ).items()
            ],
            "feature": feature,
            "dependencies": operator.input_features,
        }
        for key, operator in spec_definition.operator_items
        for feature in operator.output_features
        if feature not in spec_definition.key_ids_by_profile[key[0]]
    ]
    generated_at = (
        datetime.datetime.now().astimezone().isoformat(timespec="seconds")
        if include_generated_at
        else None
    )
    return ExplorerContext(
        configuration=configuration,
        summary=summary,
        feature_dependencies=dependencies,
        generated_at=generated_at,
    )
