"""Prepare JSON-ready presentation sections for the Explorer."""

from __future__ import annotations

import dataclasses
import enum
import json
import typing

import pydantic

from uptimely import plan as plan_module
from uptimely import spec
from uptimely.build import models as build_models
from uptimely.explorer.build.plan import data_lineage
from uptimely.explorer.build.plan import presentation as plan_section
from uptimely.explorer.build.spec import catalog as spec_section
from uptimely.explorer.build.spec import feature_lineage
from uptimely.inspector import models as inspection_models
from uptimely.spec import operator_bindings


class ExplorerBuildData(typing.TypedDict):
    """Build provenance shown in the Explorer."""

    built_at: str | None
    build_version: int
    uptimely_version: str | None
    features: list[str] | None
    spec_source: str | None
    code_language: str | None


def _json_value(value: object) -> object:
    """Convert section models into ordinary JSON-compatible values."""
    if isinstance(value, pydantic.BaseModel):
        return _json_value(value.model_dump())
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return _json_value(dataclasses.asdict(value))
    if isinstance(value, enum.Enum):
        return _json_value(value.value)
    if isinstance(value, dict):
        return {str(key): _json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_value(item) for item in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise TypeError(f"Explorer presentation contains a non-JSON value: {type(value).__name__}")


def _graph_payload(value: object) -> dict[str, object]:
    """Decode a section graph payload into the containing JSON structure."""
    if not isinstance(value, str):
        raise TypeError("Explorer graph payload must be a serialized string")
    payload = json.loads(value)
    if (
        not isinstance(payload, dict)
        or not isinstance(payload.get("nodes"), list)
        or not isinstance(payload.get("links"), list)
    ):
        raise ValueError("Explorer graph payload must contain nodes and links")
    return payload


def build_overview(
    spec_definition: spec.Spec,
    manifest: build_models.BuildManifest,
) -> dict[str, object]:
    """Prepare project and build provenance from the saved build."""
    selected = manifest.features
    return {
        "project": {"name": spec_definition.name, "spec_version": spec_definition.spec_version},
        "build": {
            "built_at": manifest.built_at,
            "build_version": manifest.build_version,
            "uptimely_version": manifest.uptimely_version,
            "features": selected,
            "spec_source": manifest.spec_source,
            "code_language": manifest.artifacts.code.language,
        },
        "scope": {
            "label": (
                "all features" if selected is None else f"selected features: {', '.join(selected)}"
            ),
            "features": selected,
            "is_scoped": selected is not None,
        },
    }


def build_spec_section(
    spec_definition: spec.Spec,
    *,
    validate_spec: bool = True,
) -> dict[str, object]:
    """Prepare catalog and feature-lineage data from the saved Spec."""
    spec_data = spec_section.build_context(spec_section._build_context(spec_definition))
    feature_data = feature_lineage.build_context(
        spec.FeatureGraph(spec_definition, validate=validate_spec)
    )
    catalogs = {
        "configuration": spec_data["configuration"],
        "summary": spec_data["summary"],
        "feature_dependencies": spec_data["feature_dependencies"],
        "binding_contracts": {
            name: dataclasses.asdict(contract)
            for name, contract in operator_bindings.OPERATOR_BINDINGS.items()
        },
    }
    return typing.cast(
        dict[str, object],
        _json_value(
            {
                "catalogs": catalogs,
                "graphs": {
                    "feature_lineage": _graph_payload(feature_data["graph_data"]),
                    "feature_style": feature_data["graph_style_data"],
                },
            }
        ),
    )


def build_code_section(
    spec_definition: spec.Spec, inspection: inspection_models.Inspection
) -> dict[str, object]:
    """Prepare function metadata from the Spec and saved inspection."""
    data = spec_section.build_context(
        spec_section._build_context(spec_definition, inspection=inspection)
    )
    return typing.cast(
        dict[str, object],
        _json_value(
            {
                "functions": data["configuration"]["functions"],
                "function_groups": data["function_groups"],
            }
        ),
    )


def build_plan_section(
    spec_definition: spec.Spec, plan: plan_module.ExecutionPlan
) -> dict[str, object]:
    """Prepare plan, stages, topology and animation from saved models."""
    plan_data = plan_section.build_context(plan, spec_definition)
    return typing.cast(
        dict[str, object],
        _json_value(
            {
                "graphs": {
                    "invocation_lineage": _graph_payload(plan_data["invocation_lineage_data"]),
                    "invocation_style": plan_data["graph_style_data"],
                },
                "plan": {
                    key: value
                    for key, value in plan_data.items()
                    if key not in {"stages", "invocation_lineage_data", "graph_style"}
                },
                "stages": plan_data["stages"],
                "animation": data_lineage.build_context(spec_definition, plan),
            }
        ),
    )
