import logging
import pathlib
from unittest import mock

import pytest

from uptimely import application, spec
from uptimely.build import builder
from uptimely.project import spec_source as project_spec_source
from uptimely.spec import validation

FIXTURE_SPEC = pathlib.Path(__file__).parents[2] / "fixtures/spec/observation_totals.json"


def test_yaml_source_discovery_and_explicit_path(tmp_path: pathlib.Path) -> None:
    directory = tmp_path / "spec"
    directory.mkdir()
    (directory / "index.yaml").write_text("name: Example\n", encoding="utf-8")
    resolver = project_spec_source.SpecSourceResolver(tmp_path)

    for source in (resolver.resolve(), resolver.resolve(yaml_spec="spec")):
        assert source == project_spec_source.YamlSpecSource(directory)
        assert project_spec_source.load_spec_source(source).name == "Example"


def test_yaml_source_discovery_reports_ambiguity(tmp_path: pathlib.Path) -> None:
    directory = tmp_path / "spec"
    directory.mkdir()
    (directory / "index.yaml").write_text("name: Example\n", encoding="utf-8")
    (directory / "spec.json").write_text("{}", encoding="utf-8")
    resolver = project_spec_source.SpecSourceResolver(tmp_path)
    with pytest.raises(ValueError, match="Ambiguous spec sources"):
        resolver.resolve()
    assert isinstance(resolver.resolve(yaml_spec="spec"), project_spec_source.YamlSpecSource)


def test_json_source_loads_configured_path(tmp_path: pathlib.Path) -> None:
    configured_path = tmp_path / "custom-spec.json"
    configured_path.write_bytes(FIXTURE_SPEC.read_bytes())
    source = project_spec_source.JsonSpecSource(configured_path)

    assert source.path == configured_path
    assert project_spec_source.load_spec_source(source) == spec.load_spec(FIXTURE_SPEC)


def test_spec_source_loads_explicit_json_without_default_source(tmp_path: pathlib.Path) -> None:
    configured_path = tmp_path / "custom-spec.json"
    configured_path.write_bytes(FIXTURE_SPEC.read_bytes())

    source = project_spec_source.SpecSourceResolver(tmp_path).resolve(json_spec=configured_path)
    loaded = project_spec_source.load_spec_source(source)

    assert loaded == spec.load_spec(FIXTURE_SPEC)


def test_spec_source_resolves_relative_json_from_project_root(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project_root = tmp_path / "project"
    project_root.mkdir()
    configured_path = project_root / "custom-spec.json"
    configured_path.write_bytes(FIXTURE_SPEC.read_bytes())
    working_directory = tmp_path / "working-directory"
    working_directory.mkdir()
    (working_directory / "custom-spec.json").write_text('{"spec_version": 999}', encoding="utf-8")
    monkeypatch.chdir(working_directory)

    source = project_spec_source.SpecSourceResolver(project_root).resolve(
        json_spec=pathlib.Path("custom-spec.json")
    )

    assert source == project_spec_source.JsonSpecSource(configured_path)
    assert project_spec_source.load_spec_source(source) == spec.load_spec(FIXTURE_SPEC)


def test_spec_source_discovers_conventional_json_source(tmp_path: pathlib.Path) -> None:
    configured_path = tmp_path / application.SPEC_JSON_ENTRY_FILE
    configured_path.parent.mkdir(parents=True)
    configured_path.write_bytes(FIXTURE_SPEC.read_bytes())

    source = project_spec_source.SpecSourceResolver(tmp_path).resolve()
    loaded = project_spec_source.load_spec_source(source)

    assert loaded == spec.load_spec(FIXTURE_SPEC)


def test_spec_source_rejects_ambiguous_discovered_sources(tmp_path: pathlib.Path) -> None:
    yaml_path = tmp_path / application.SPEC_SOURCE_DIR / "index.yaml"
    yaml_path.parent.mkdir(parents=True)
    yaml_path.write_text("name: Example\n", encoding="utf-8")
    json_path = tmp_path / application.SPEC_JSON_ENTRY_FILE
    json_path.write_bytes(FIXTURE_SPEC.read_bytes())

    with pytest.raises(ValueError, match="Ambiguous spec sources") as error:
        project_spec_source.SpecSourceResolver(tmp_path).resolve()
    assert "--json-spec" not in str(error.value)


def test_spec_source_missing_source_error_is_not_cli_specific(tmp_path: pathlib.Path) -> None:
    with pytest.raises(FileNotFoundError, match="No spec source found") as error:
        project_spec_source.SpecSourceResolver(tmp_path).resolve()

    assert "--json-spec" not in str(error.value)


@pytest.mark.parametrize(
    ("option", "suffix"),
    [
        ("json_spec", ".py"),
        ("yaml_spec", ".py"),
        ("yaml_spec", ".PY"),
    ],
)
def test_spec_source_rejects_python_declarations(
    tmp_path: pathlib.Path,
    option: str,
    suffix: str,
) -> None:
    path = tmp_path / f"spec{suffix}"
    path.write_text("def declarations():\n    return None\n", encoding="utf-8")

    with pytest.raises(ValueError, match="Python Spec declarations are not supported"):
        project_spec_source.SpecSourceResolver(tmp_path).resolve(**{option: path})


@pytest.mark.parametrize("validate", [False, True])
def test_json_source_forwards_validation_option(tmp_path: pathlib.Path, validate: bool) -> None:
    source = project_spec_source.SpecSourceResolver(tmp_path).resolve(json_spec=FIXTURE_SPEC)
    with mock.patch.object(validation, "validate_spec", wraps=validation.validate_spec) as check:
        project_spec_source.load_spec_source(source, validate=validate)

    assert check.call_count == int(validate)


def test_build_defers_source_semantic_validation_to_compiler(tmp_path: pathlib.Path) -> None:
    json_path = tmp_path / "spec.json"
    json_path.write_text('{"spec_version": 10}', encoding="utf-8")

    with mock.patch.object(validation, "validate_spec", wraps=validation.validate_spec) as check:
        project_builder = builder.ProjectBuilder(tmp_path)
        source = project_spec_source.SpecSourceResolver(tmp_path).resolve(json_spec=json_path)
        document = project_spec_source.load_spec_source(source, validate=False)
        check.assert_not_called()
        project_builder._compile_plan(document, None)
        check.assert_called_once_with(document)


def test_build_reports_deferred_semantic_error_at_compilation(tmp_path: pathlib.Path) -> None:
    path = tmp_path / "spec.json"
    path.write_text(
        (
            '{"dimensions": {"child": {"resolutions": {"default": '
            '{"key": "child", "type": "integer", "parent": "missing"}}}}}'
        ),
        encoding="utf-8",
    )
    project_builder = builder.ProjectBuilder(tmp_path)
    source = project_spec_source.SpecSourceResolver(tmp_path).resolve(json_spec=path)
    document = project_spec_source.load_spec_source(source, validate=False)

    with pytest.raises(application.ProjectBuildError, match="compilation.*unknown parent"):
        project_builder._compile_plan(document, None)


def test_build_reports_source_loading_errors(tmp_path: pathlib.Path) -> None:
    source = tmp_path / "source.json"
    source.write_text("{", encoding="utf-8")
    options = {"json_spec": str(source)}

    with pytest.raises(application.ProjectBuildError) as error:
        builder.ProjectBuilder(tmp_path).build(**options)

    assert error.value.stage == "source loading"
    assert isinstance(error.value.__cause__, (ValueError, TypeError))


def test_complete_build_validates_spec_semantics_once(
    tmp_path: pathlib.Path, caplog: pytest.LogCaptureFixture
) -> None:
    path = tmp_path / "source.json"
    path.write_text('{"spec_version": 10}', encoding="utf-8")
    caplog.set_level(logging.DEBUG, logger="uptimely")

    original_resolve = project_spec_source.SpecSourceResolver.resolve
    with (
        mock.patch.object(validation, "validate_spec", wraps=validation.validate_spec) as check,
        mock.patch.object(
            project_spec_source.SpecSourceResolver,
            "resolve",
            autospec=True,
            side_effect=original_resolve,
        ) as resolve,
    ):
        bundle = application.build(tmp_path, json_spec=path)

    check.assert_called_once()
    resolve.assert_called_once()
    assert caplog.messages.count("Check spec version is an integer") == 1
    assert bundle.manifest.spec_source == str(path.resolve())
    assert bundle.spec_path.is_file()
    assert (tmp_path / application.BUILD_INSPECTION_FILE).is_file()
    assert application.load_build_bundle(tmp_path).spec_definition == bundle.spec_definition


@pytest.mark.parametrize("project_root", [None, ""])
def test_build_defaults_to_current_directory(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, project_root: str | None
) -> None:
    spec_path = tmp_path / application.SPEC_JSON_ENTRY_FILE
    spec_path.parent.mkdir(parents=True)
    spec_path.write_bytes(FIXTURE_SPEC.read_bytes())
    monkeypatch.chdir(tmp_path)

    bundle = application.build() if project_root is None else application.build(project_root)

    assert bundle.project_root == tmp_path.resolve()
