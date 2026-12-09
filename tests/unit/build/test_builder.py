"""Tests for reusable root-bound build and bundle services."""

import pathlib
import shutil

import pydantic
import pytest

from uptimely import application
from uptimely.build import builder, bundle
from uptimely.engine import engine


def test_yaml_build_and_run_reused_function_with_optional_arguments(tmp_path: pathlib.Path) -> None:
    source_dir = tmp_path / "src"
    source_dir.mkdir()
    (source_dir / "optional_argument_reader.py").write_text(
        """
import polars as pl

def read(label: str, include_extra: bool = False) -> pl.LazyFrame:
    data = {label: [1]}
    if include_extra:
        data["extra"] = [2]
    return pl.LazyFrame(data)
""",
        encoding="utf-8",
    )
    (tmp_path / "spec.yaml").write_text(
        """
functions:
  read:
    entrypoint: optional_argument_reader:read
    returns: dataframe
    args:
      label: {type: string}
      include_extra: {type: boolean, required: false}
profiles:
  readings:
    assembly:
      read:
        function: read
        outputs: [reading]
        args: {label: reading}
  filtered:
    assembly:
      read:
        function: read
        outputs: [filtered, extra]
        args: {label: filtered, include_extra: true}
""",
        encoding="utf-8",
    )

    built = builder.ProjectBuilder(tmp_path).build(yaml_spec="spec.yaml")
    result = engine.Engine(built).run(validate=True)

    assert not result.failures
    assert set(result.invocation_statuses.values()) == {"succeeded"}
    assert built.spec_definition.functions["read"].args["include_extra"].required is False
    assert set(result.datasets) == {"readings", "filtered"}


def test_build_services_resolve_root_once(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "project"
    monkeypatch.chdir(tmp_path)
    project_builder = builder.ProjectBuilder("project")
    store = bundle.BundleStore("project")
    monkeypatch.chdir(tmp_path.parent)

    assert project_builder.root == root
    assert store.root == root
    assert not root.exists()


def test_builder_and_store_can_be_reused_after_failed_build(tmp_path: pathlib.Path) -> None:
    spec_path = tmp_path / application.SPEC_JSON_ENTRY_FILE
    spec_path.parent.mkdir()
    spec_path.write_text('{"spec_version": 10, "name": "First build"}', encoding="utf-8")
    project_builder = builder.ProjectBuilder(tmp_path)
    store = bundle.BundleStore(tmp_path)
    first = project_builder.build()
    assert store.load().spec_definition.name == "First build"
    assert "features" not in first.manifest.model_dump()
    legacy_manifest = first.manifest.model_dump()
    legacy_manifest["features"] = None
    with pytest.raises(pydantic.ValidationError, match="features"):
        application.BuildManifest.model_validate(legacy_manifest)

    spec_path.write_text("{invalid", encoding="utf-8")
    with pytest.raises(application.ProjectBuildError, match="source loading"):
        project_builder.build()
    assert store.load().spec_definition.name == "First build"

    spec_path.write_text('{"spec_version": 10, "name": "Second build"}', encoding="utf-8")
    second = project_builder.build()
    assert second.spec_definition.name == "Second build"
    assert first.spec_definition.name == "First build"

    with store.read() as saved:
        assert saved.spec_definition.name == "Second build"
        with pytest.raises(application.BuildLockError):
            project_builder.build()
    assert project_builder.build().spec_definition.name == "Second build"


def test_store_loads_staged_bundle_under_existing_lock(tmp_path: pathlib.Path) -> None:
    spec_path = tmp_path / application.SPEC_JSON_ENTRY_FILE
    spec_path.parent.mkdir()
    spec_path.write_text('{"spec_version": 10, "name": "Active build"}', encoding="utf-8")
    active = builder.ProjectBuilder(tmp_path).build()
    staging_root = tmp_path / application.ARTIFACTS_DIR / "staged"
    shutil.copytree(active.root, staging_root)
    (staging_root / "spec.json").write_text(
        '{"spec_version": 10, "name": "Staged build"}', encoding="utf-8"
    )
    store = bundle.BundleStore(tmp_path)

    with application.build_lock(tmp_path, exclusive=True, wait=False):
        staged = store.load_at(staging_root, validate=False, log_structure=False)

    assert staged.root == staging_root
    assert staged.project_root == tmp_path
    assert staged.spec_definition.name == "Staged build"
    assert store.load().spec_definition.name == "Active build"
