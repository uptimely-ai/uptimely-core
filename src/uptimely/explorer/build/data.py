"""Prepare independent Explorer sections from saved build artifacts."""

import typing

from uptimely.build import bundle

from . import presentation

Section = typing.Literal["build", "spec", "plan", "code", "runtime"]
SECTIONS: tuple[Section, ...] = ("build", "spec", "plan", "code", "runtime")


class BuildData(typing.TypedDict):
    """Project identity, build metadata, and selected scope."""

    format_version: typing.Literal[5]
    project: dict[str, object]
    build: presentation.ExplorerBuildData
    scope: dict[str, object]


class SpecData(typing.TypedDict):
    """Spec catalogs and feature lineage."""

    catalogs: dict[str, object]
    graphs: dict[str, object]


class PlanData(typing.TypedDict):
    """Execution-plan summary, stages, topology, and animation."""

    plan: dict[str, object]
    stages: list[dict[str, object]]
    graphs: dict[str, object]
    animation: dict[str, object]


class CodeData(typing.TypedDict):
    """Inspected functions and their category groups."""

    functions: dict[str, object]
    function_groups: dict[str, object]


class RuntimeData(typing.TypedDict):
    """Saved code language, source location, and runtime requirements."""

    language: str
    source: str | None
    requirements_path: str | None
    requirements: str | None


def read_section(artifacts: bundle.BundleArtifacts, section: Section) -> dict[str, object]:
    """Prepare one section from the artifacts it needs."""
    if section == "build":
        return presentation.build_overview(artifacts.spec_definition, artifacts.manifest)
    if section == "spec":
        return presentation.build_spec_section(
            artifacts.spec_definition, validate_spec=False, include_inspection=False
        )
    if section == "plan":
        return presentation.build_plan_section(artifacts.spec_definition, artifacts.execution_plan)
    if section == "code":
        return presentation.build_code_section(artifacts.spec_definition, artifacts.inspection)
    code = artifacts.manifest.artifacts.code
    return {
        "language": code.language,
        "source": code.src,
        "requirements_path": code.requirements,
        "requirements": artifacts.requirements(),
    }
