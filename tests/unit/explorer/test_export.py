"""Tests for static Explorer directory and ZIP exports."""

import dataclasses
import datetime
import json
import pathlib
import shutil
import zipfile

import polars as pl
import pytest
from support import examples as example_support

from uptimely import application, engine
from uptimely import plan as execution_plan
from uptimely.build import bundle as build_bundle
from uptimely.explorer.export import static as export
from uptimely.run import models, store
from uptimely.test import models as test_models
from uptimely.test import store as test_store


def _copy_build(
    project_root: pathlib.Path,
    example_bundle_factory: example_support.BundleFactory,
) -> pathlib.Path:
    build = example_bundle_factory()
    root = project_root / application.BUILD_OUTPUT_DIR
    shutil.copytree(build.root, root)
    return root


def test_export_directory_uses_relative_assets_and_build_sections(
    tmp_path: pathlib.Path,
    example_bundle_factory: example_support.BundleFactory,
) -> None:
    project_root = tmp_path / "project"
    project_root.mkdir()
    _copy_build(project_root, example_bundle_factory)
    output = tmp_path / "docs" / "example" / "pump"

    exported = export.export_static(project_root, output)

    assert exported == output.resolve()
    assert (output / "index.html").is_file()
    assert (output / "css" / "explorer.css").is_file()
    assert (output / "js" / "application" / "bootstrap.js").is_file()
    assert (output / "js" / "application" / "view_controller.js").is_file()
    assert (output / "js" / "catalogs" / "catalog_renderer.js").is_file()
    assert (output / "js" / "lineage" / "feature_lineage.js").is_file()
    assert (output / "css" / "lineage.css").is_file()
    assert (output / "js" / "animation" / "playback_controller.js").is_file()
    config = (output / "config.js").read_text(encoding="utf-8")
    for section in ("build", "spec", "plan", "code", "runtime"):
        assert json.loads((output / "data" / f"{section}.json").read_bytes())
        assert f'"./data/{section}.json"' in config
    assert "/api/build" not in config
    assert '"./data/run.json"' in config
    assert '"./data/test.json"' in config
    assert json.loads((output / "data/run.json").read_bytes()) == {
        "run": None,
        "logs": [],
        "previews": {},
    }
    assert json.loads((output / "data/test.json").read_bytes()) is None
    index = (output / "index.html").read_text(encoding="utf-8")
    assert 'href="./css/explorer.css"' in index
    assert 'src="./js/application/bootstrap.js"' in index


def test_export_zip_contains_static_frontend_and_data(
    tmp_path: pathlib.Path,
    example_bundle_factory: example_support.BundleFactory,
) -> None:
    project_root = tmp_path / "project"
    project_root.mkdir()
    _copy_build(project_root, example_bundle_factory)
    output = tmp_path / "artifacts" / "pump.zip"

    exported = export.export_static(project_root, output)

    assert exported == output.resolve()
    with zipfile.ZipFile(output) as archive:
        assert {
            "index.html",
            "config.js",
            "css/explorer.css",
            "js/application/bootstrap.js",
            "js/application/view_controller.js",
            "js/catalogs/catalog_renderer.js",
            "js/lineage/feature_lineage.js",
            "css/lineage.css",
            "js/animation/playback_controller.js",
            "js/rendering/shared_markup.js",
            "js/navigation/sidebar_controls.js",
            "js/theme/tailwind_theme.js",
            "data/build.json",
            "data/spec.json",
            "data/plan.json",
            "data/code.json",
            "data/runtime.json",
            "data/run.json",
            "data/test.json",
        } <= set(archive.namelist())
        assert json.loads(archive.read("data/build.json"))["project"]["name"]
        config = archive.read("config.js").decode("utf-8")
        assert '"./data/spec.json"' in config
        assert "/api/build" not in config
        assert '"./data/run.json"' in config
        assert '"./data/test.json"' in config
        assert json.loads(archive.read("data/run.json"))["run"] is None
        assert json.loads(archive.read("data/test.json")) is None


@pytest.mark.parametrize("suffix", ["", ".zip"])
def test_export_includes_validated_run_previews_and_all_log_pages(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    example_bundle_factory: example_support.BundleFactory,
    suffix: str,
) -> None:
    project_root = tmp_path / "project"
    project_root.mkdir()
    _copy_build(project_root, example_bundle_factory)
    bundle = dataclasses.replace(example_bundle_factory(), project_root=project_root)
    runtime = engine.Engine(bundle, engine.EngineConfig())
    frame = pl.DataFrame({"value": range(20)})
    result = engine.ExecutionResult(
        datasets={"telemetry": frame},
        calculated_outputs={},
        invocation_statuses={},
        durations={},
        failures={},
        plan_version=execution_plan.PLAN_VERSION,
    )
    monkeypatch.setattr(runtime, "_execute", lambda **kwargs: result)
    runtime.run(preview_rows=10)
    test_report = test_models.TestReport(
        started_at=datetime.datetime(2026, 11, 24, tzinfo=datetime.UTC),
        finished_at=datetime.datetime(2026, 11, 24, 0, 1, tzinfo=datetime.UTC),
        status="failed",
        cases=[
            test_models.CaseResult(
                profile="pump",
                operator="calculate",
                case="basic",
                status="failed",
                data=test_models.Case.model_validate(
                    {"inputs": {"dataset": [{"x": 1}]}, "expected": {"return": [{"x": 2}]}}
                ),
                actual=[{"x": 3}],
                call=test_models.ResolvedCall(
                    function="example:calculate",
                    arguments={"dataset": "$dataset", "limit": 7},
                    dataframe_inputs={"/dataset": "dataset"},
                ),
            )
        ],
    )
    tests = test_store.TestStore(project_root)
    tests.save_cases(test_report)
    tests.save_report(test_report)
    runs = store.RunStore(project_root)
    manifest = runs.read_manifest()
    entries = [
        models.LogEntry(
            timestamp=manifest.started_at,
            level="DEBUG",
            logger="demo",
            message=f"Event {index}",
        )
        for index in range(1001)
    ]
    (runs.root / manifest.log_path).write_text(
        "".join(entry.model_dump_json() + "\n" for entry in entries), encoding="utf-8"
    )
    output = tmp_path / f"export{suffix}"

    export.export_static(project_root, output)

    if suffix:
        with zipfile.ZipFile(output) as archive:
            snapshot = json.loads(archive.read("data/run.json"))
    else:
        snapshot = json.loads((output / "data/run.json").read_bytes())
    assert snapshot["run"] == manifest.model_dump(mode="json")
    assert snapshot["logs"] == [entry.model_dump(mode="json") for entry in entries]
    assert snapshot["previews"]["telemetry"]["rows"] == [[value] for value in range(10)]
    assert snapshot["previews"]["telemetry"]["columns"] == [{"name": "value", "dtype": "Int64"}]
    if suffix:
        with zipfile.ZipFile(output) as archive:
            exported_test = json.loads(archive.read("data/test.json"))
            exported_cases = json.loads(archive.read("data/test/cases/pump.json"))
    else:
        exported_test = json.loads((output / "data/test.json").read_bytes())
        exported_cases = json.loads((output / "data/test/cases/pump.json").read_bytes())
    assert exported_test == json.loads(tests.report_json(test_report))
    assert exported_cases["calculate"]["cases"]["basic"]["actual"] == [{"x": 3}]
    assert exported_cases["calculate"]["cases"]["basic"]["call"]["function"] == "example:calculate"

    (project_root / "artifacts" / "test" / "cases" / "pump.json").unlink()
    with pytest.raises(FileNotFoundError):
        export.export_static(project_root, tmp_path / "incomplete-cases")

    tests.save_cases(test_report)
    (runs.root / manifest.profiles["telemetry"].preview_path).unlink()
    with pytest.raises(FileNotFoundError):
        export.export_static(project_root, tmp_path / "incomplete")


def test_export_rejects_invalid_run_manifest(
    tmp_path: pathlib.Path,
    example_bundle_factory: example_support.BundleFactory,
) -> None:
    _copy_build(tmp_path, example_bundle_factory)
    runs = store.RunStore(tmp_path)
    runs.root.mkdir()
    (runs.root / models.MANIFEST_FILE).write_text("{}", encoding="utf-8")

    with pytest.raises(ValueError):
        export.export_static(tmp_path, tmp_path / "invalid")


def test_export_reads_spec_once(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    example_bundle_factory: example_support.BundleFactory,
) -> None:
    project_root = tmp_path / "project"
    project_root.mkdir()
    _copy_build(project_root, example_bundle_factory)
    original_load = build_bundle.BundleStore._load_spec_definition
    reads = 0

    def track_spec_read(*args: object, **kwargs: object) -> object:
        nonlocal reads
        reads += 1
        return original_load(*args, **kwargs)

    monkeypatch.setattr(build_bundle.BundleStore, "_load_spec_definition", track_spec_read)

    export.export_static(project_root, tmp_path / "export.zip")

    assert reads == 1


@pytest.mark.parametrize("kind", ["missing", "invalid"])
def test_export_rejects_missing_or_invalid_build(
    tmp_path: pathlib.Path,
    kind: str,
    example_bundle_factory: example_support.BundleFactory,
) -> None:
    project_root = tmp_path / "project"
    project_root.mkdir()
    if kind == "invalid":
        _copy_build(project_root, example_bundle_factory)
        (project_root / application.BUILD_MANIFEST_FILE).write_text("{}", encoding="utf-8")

    with pytest.raises(application.BuildError):
        export.export_static(project_root, tmp_path / "missing.zip")
