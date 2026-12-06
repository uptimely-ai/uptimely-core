"""Prepare versioned, JSON-ready presentation data for the Explorer."""

from __future__ import annotations

import contextlib
import dataclasses
import datetime
import enum
import json
import pathlib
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
from uptimely.project import python_imports
from uptimely.spec import operator_bindings

EXPLORER_FORMAT_VERSION = 5


class ExplorerBuildData(typing.TypedDict):
    """Build provenance shown in the Explorer."""

    built_at: str | None
    build_version: int
    uptimely_version: str | None
    features: list[str] | None
    spec_source: str | None
    code_language: str | None


class ExplorerPresentationData(typing.TypedDict):
    """Versioned data consumed by the Explorer frontend."""

    format_version: typing.Literal[5]
    project: dict[str, object]
    build: ExplorerBuildData
    scope: dict[str, object]
    catalogs: dict[str, object]
    graphs: dict[str, object]
    plan: dict[str, object]
    stages: list[dict[str, object]]
    animation: dict[str, object]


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
    manifest: build_models.BuildManifest | None,
    features: list[str] | None = None,
) -> dict[str, object]:
    """Prepare project and build provenance from the saved build."""
    selected = manifest.features if manifest is not None else features
    return {
        "format_version": EXPLORER_FORMAT_VERSION,
        "project": {"name": spec_definition.name, "spec_version": spec_definition.spec_version},
        "build": {
            "built_at": (
                manifest.built_at
                if manifest is not None
                else datetime.datetime.now().astimezone().isoformat(timespec="seconds")
            ),
            "build_version": manifest.build_version if manifest else build_models.BUILD_VERSION,
            "uptimely_version": manifest.uptimely_version if manifest else None,
            "features": selected,
            "spec_source": manifest.spec_source if manifest else None,
            "code_language": manifest.artifacts.code.language if manifest else None,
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
    inspection: inspection_models.Inspection | None = None,
    project_root: pathlib.Path | None = None,
    src_path: pathlib.Path | None = None,
    include_inspection: bool = True,
) -> dict[str, object]:
    """Prepare catalog and feature-lineage data from the saved Spec."""
    import_context = (
        python_imports.expose(project_root, src_path=src_path)
        if include_inspection and inspection is None and project_root is not None
        else contextlib.nullcontext()
    )
    with import_context:
        spec_data = spec_section.build_context(
            spec_section._build_context(
                spec_definition, False, project_root, inspection, include_inspection
            )
        )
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
    if include_inspection:
        catalogs["function_groups"] = spec_data["function_groups"]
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
        spec_section._build_context(spec_definition, False, inspection=inspection)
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


def build_presentation_data(
    spec_definition: spec.Spec,
    plan: plan_module.ExecutionPlan,
    *,
    features: list[str] | None = None,
    validate_spec: bool = True,
    project_root: pathlib.Path | None = None,
    src_path: pathlib.Path | None = None,
    build_manifest: build_models.BuildManifest | None = None,
    inspection: inspection_models.Inspection | None = None,
) -> ExplorerPresentationData:
    """Prepare complete Explorer presentation data without writing files.

    Args:
        spec_definition: Project specification used for catalog labels and metadata.
        plan: Compiled execution plan; analytical functions are not executed.
        features: Selected output features, or ``None`` for all features.
        validate_spec: Run semantic checks when building the feature graph.
        project_root: Project directory used to identify project-owned source files.
        src_path: Optional source directory, relative to the project root unless absolute.
            Defaults to ``src``.
        build_manifest: Manifest for the generated build, when available.
        inspection: Precomputed function inspection results, when available.

    Returns:
        Versioned JSON-ready project, catalog, graph, plan, and animation data.
    """
    overview = build_overview(spec_definition, build_manifest, features)
    spec_data = build_spec_section(
        spec_definition,
        validate_spec=validate_spec,
        inspection=inspection,
        project_root=project_root,
        src_path=src_path,
    )
    plan_data = build_plan_section(spec_definition, plan)
    graphs = {
        **typing.cast(dict[str, object], spec_data["graphs"]),
        **typing.cast(dict[str, object], plan_data["graphs"]),
    }
    return validate_presentation_data({**overview, **spec_data, **plan_data, "graphs": graphs})


def validate_presentation_data(value: object) -> ExplorerPresentationData:
    """Validate the versioned structure expected by the Explorer frontend."""
    required_keys = {
        "format_version",
        "project",
        "build",
        "scope",
        "catalogs",
        "graphs",
        "plan",
        "stages",
        "animation",
    }
    if not isinstance(value, dict):
        raise ValueError("Explorer presentation data must be an object")
    if (
        set(value) != required_keys
        or type(value.get("format_version")) is not int
        or value["format_version"] != EXPLORER_FORMAT_VERSION
    ):
        raise ValueError("Explorer presentation data has an unsupported schema")
    for key in ("project", "build", "scope", "catalogs", "graphs", "plan", "animation"):
        if not isinstance(value[key], dict):
            raise ValueError(f"Explorer presentation field {key!r} must be an object")
    if not isinstance(value["stages"], list):
        raise ValueError("Explorer presentation field 'stages' must be a list")
    return typing.cast(ExplorerPresentationData, value)


def serialize_presentation_data(data: ExplorerPresentationData) -> str:
    """Validate and serialize an Explorer presentation snapshot."""
    data = validate_presentation_data(data)
    return json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False)
