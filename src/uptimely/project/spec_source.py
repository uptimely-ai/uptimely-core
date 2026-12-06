"""Resolve and load specification sources for an Uptimely project."""

from __future__ import annotations

import dataclasses
import pathlib

from uptimely import spec
from uptimely.codebase.python import dataframes
from uptimely.spec import yaml as yaml_spec_module

from . import paths

JsonSourceInput = str | pathlib.Path | None
YamlSourceInput = str | pathlib.Path | None


@dataclasses.dataclass(frozen=True)
class JsonSpecSource:
    """Describe a resolved JSON spec source."""

    path: pathlib.Path

    @property
    def display_name(self) -> str:
        """Return the resolved JSON source path."""
        return str(self.path.resolve())


@dataclasses.dataclass(frozen=True)
class YamlSpecSource:
    """Describe a YAML Spec file or directory."""

    path: pathlib.Path

    @property
    def display_name(self) -> str:
        """Return the resolved YAML source path."""
        return str(self.path.resolve())


ResolvedSpecSource = JsonSpecSource | YamlSpecSource


class SpecSourceResolver:
    """Resolve explicit or conventional project specification sources."""

    def __init__(self, project_root: pathlib.Path) -> None:
        self.project_root = project_root.resolve()

    def resolve(
        self,
        json_spec: JsonSourceInput = None,
        yaml_spec: YamlSourceInput = None,
    ) -> ResolvedSpecSource:
        """Select one explicit or discovered source without loading it."""
        if json_spec is not None and yaml_spec is not None:
            raise ValueError("Specify only one JSON or YAML spec source")

        explicit_source = json_spec if json_spec is not None else yaml_spec
        if explicit_source is not None:
            path = pathlib.Path(explicit_source)
            if path.suffix.lower() == ".py":
                raise ValueError(
                    "Python Spec declarations are not supported. Use a JSON or YAML Spec."
                )
            path = self.project_root / path
            return JsonSpecSource(path) if json_spec is not None else YamlSpecSource(path)

        json_path = self.project_root / paths.SPEC_JSON_ENTRY_FILE
        yaml_path = self.project_root / paths.SPEC_SOURCE_DIR
        json_available = json_path.is_file()
        yaml_available = yaml_path.is_dir() and any(
            item.is_file() and item.suffix in {".yaml", ".yml"} for item in yaml_path.rglob("*")
        )
        if json_available and yaml_available:
            raise ValueError(
                f"Ambiguous spec sources in {yaml_path}. Specify one source explicitly."
            )
        if json_available:
            return JsonSpecSource(json_path)
        if yaml_available:
            return YamlSpecSource(yaml_path)
        raise FileNotFoundError(
            f"No spec source found. Expected {json_path} or YAML files in {yaml_path}. "
            "Specify a source explicitly."
        )


def load_spec_source(
    source: ResolvedSpecSource,
    *,
    validate: bool = True,
    dataframe_classes: dataframes.DataFrameClasses | None = None,
) -> spec.Spec:
    """Load and convert a resolved specification source."""
    if isinstance(source, JsonSpecSource):
        return spec.load_spec(source.path, validate=validate)
    return yaml_spec_module.load_spec(
        source.path, validate=validate, dataframe_classes=dataframe_classes
    )
