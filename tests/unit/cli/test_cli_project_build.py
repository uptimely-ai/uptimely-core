import json
import logging
import os
import pathlib
import shutil
import subprocess
import sys
import tomllib
from collections import abc

import pytest
from support import examples as example_support

from uptimely import application, spec
from uptimely import plan as plan_module
from uptimely.build import builder as project_build
from uptimely.cli import cli
from uptimely.codebase.python import inspection as python_inspection
from uptimely.compiler import compiler as compiler_module
from uptimely.explorer.build import presentation

REPOSITORY_ROOT = pathlib.Path(__file__).parents[3]


def invoke(monkeypatch: pytest.MonkeyPatch, *arguments: str) -> None:
    monkeypatch.setattr(sys, "argv", ["uptimely", "build", *arguments])
    cli.main()


def copy_project_spec(root: pathlib.Path) -> pathlib.Path:
    bundle = example_support.example_bundle()
    source = root / application.SPEC_JSON_ENTRY_FILE
    source.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(bundle.spec_path, source)
    return source


def bundle_files(root: pathlib.Path) -> dict[str, bytes]:
    build_root = root / application.BUILD_OUTPUT_DIR
    return {
        path.relative_to(build_root).as_posix(): path.read_bytes()
        for path in build_root.rglob("*")
        if path.is_file()
    }


def copy_unbuilt_example(tmp_path: pathlib.Path) -> pathlib.Path:
    root = tmp_path / "example"
    shutil.copytree(
        REPOSITORY_ROOT / "example",
        root,
        ignore=shutil.ignore_patterns("artifacts", "__pycache__"),
    )
    return root


@pytest.mark.parametrize(
    "debug",
    [False, True],
)
@pytest.mark.parametrize("explicit_root", [False, True])
@pytest.mark.parametrize("empty_artifacts", [False, True])
def test_project_build_examples(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    debug: bool,
    explicit_root: bool,
    empty_artifacts: bool,
) -> None:
    root = copy_unbuilt_example(tmp_path)
    if empty_artifacts:
        (root / application.ARTIFACTS_DIR).mkdir()
    arguments = ["--project-root", str(root)] if explicit_root else []
    if debug:
        arguments.extend(["--log-level", "debug"])
    monkeypatch.chdir(tmp_path if explicit_root else root)
    invoke(monkeypatch, *arguments)
    result = capsys.readouterr()

    assert not result.err
    if debug:
        assert "Check operator feature dependencies are acyclic" in result.out
        assert result.out.count("Check feature selection is a collection, not a string") == 0
        assert result.out.index("Check spec version is an integer") < result.out.index(
            "Check globally unique profile IDs"
        )
        assert "Validate dependency graph ordering" in result.out
        assert "\nCompiler operator: " not in result.out
        assert "Validate function entrypoint declarations" not in result.out
        assert result.out.count("Resolve structural argument references") == 1
        assert result.out.count("Validate invocation IDs, dependencies, and execution stages") == 1
        assert result.out.count("Parse ") == 1
        assert result.out.count("Inspect callable signatures for ") == 1
        assert "\nCompiler function:" not in result.out
        assert result.out.index("Build summary\n+") > result.out.index(
            "Validate invocation IDs, dependencies, and execution stages"
        )
        assert "Compiled plan:" not in result.out
        assert result.out.count("Check spec version is an integer") == 1
        for line in result.out.splitlines():
            if " | " in line and not line.startswith("|"):
                level, message = line.split(" | ", maxsplit=1)
                assert len(level) == 8
                assert message == message.lstrip()
                assert not message.startswith("- ")
                assert not message.endswith(":")
        assert result.out.endswith(
            f"Build files created to {root / application.BUILD_OUTPUT_DIR}\n"
        )
        assert str(root / "spec") in result.out
    else:
        assert result.out == (
            "INFO     | Start spec validation\n"
            "INFO     | Spec validated\n"
            "INFO     | Inspecting Python function bindings\n"
            "INFO     | Compiling execution plan\n"
            "INFO     | Execution plan compiled\n"
            "INFO     | Collecting function inspection metadata\n"
            "INFO     | Packaging project code\n"
            "INFO     | Validating staged build bundle\n"
            "INFO     | Publishing build bundle\n"
            f"{'INFO':8} | "
            f"Build files created to {root / application.BUILD_OUTPUT_DIR}\n"
        )
    bundle = application.load_build_bundle(root)
    assert spec.load_spec(bundle.spec_path).profiles
    assert bundle.execution_plan.invocations
    assert set(bundle_files(root)) == {
        "build.json",
        "plan.json",
        "inspection.json",
        "spec.json",
        "packages/project/__init__.py",
        "packages/project/cooling_pump/__init__.py",
        "packages/project/cooling_pump/analytics.py",
        "packages/project/cooling_pump/io.py",
        "packages/project/cooling_pump/merge.py",
        "packages/project/cooling_pump/util.py",
        "packages/project/cooling_pump/validation/__init__.py",
        "runtime/pyproject.toml",
    }
    assert bundle.manifest.artifacts.execution_plan == "plan.json"
    project_metadata = tomllib.loads((root / "code" / "pyproject.toml").read_text(encoding="utf-8"))
    assert bundle.requirements_file is not None
    assert tomllib.loads(bundle.requirements_file.read_text(encoding="utf-8")) == project_metadata
    assert bundle.manifest.built_at is not None


def test_yaml_cli_source_overrides_configured_source(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = copy_unbuilt_example(tmp_path)
    config = root / "uptimely.toml"
    config.write_text(
        config.read_text(encoding="utf-8").replace(
            'yaml_spec = "spec"', 'json_spec = "missing.json"'
        ),
        encoding="utf-8",
    )

    invoke(monkeypatch, "--project-root", str(root), "--yaml-spec", "spec")

    bundle = application.load_build_bundle(root)
    assert bundle.manifest.spec_source == str(root / "spec")
    assert "pump_telemetry" in bundle.spec_definition.profiles


def test_project_build_accepts_custom_src_path(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = copy_unbuilt_example(tmp_path)
    (root / "code" / "src").rename(root / "python")
    monkeypatch.chdir(tmp_path)

    invoke(monkeypatch, str(root), "--src-path", "python")

    assert application.load_build_bundle(root).execution_plan.invocations


def test_project_build_uses_named_config_and_cli_spec_override(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = tmp_path / "project"
    spec_dir = root / "spec"
    spec_dir.mkdir(parents=True)
    spec.write_document(spec.Spec(name="Default spec"), spec_dir / "default.json")
    spec.write_document(spec.Spec(name="Production spec"), spec_dir / "production.json")
    spec.write_document(spec.Spec(name="CLI spec"), tmp_path / "cli.json")
    (root / "uptimely.toml").write_text(
        '[application]\njson_spec = "spec/default.json"\n', encoding="utf-8"
    )
    config_dir = root / application.CONFIG_DIR
    config_dir.mkdir()
    (config_dir / "production.toml").write_text(
        '[application]\njson_spec = "spec/production.json"\n', encoding="utf-8"
    )
    monkeypatch.chdir(tmp_path)

    invoke(monkeypatch, "--project-root", str(root), "--config", "production")

    assert application.load_build_bundle(root).spec_definition.name == "Production spec"

    invoke(
        monkeypatch,
        "--project-root",
        str(root),
        "--config",
        "production",
        "--json-spec",
        str(tmp_path / "cli.json"),
    )

    assert application.load_build_bundle(root).spec_definition.name == "CLI spec"


def test_installed_console_script_builds_example(tmp_path: pathlib.Path) -> None:
    root = copy_unbuilt_example(tmp_path)
    executable = shutil.which("uptimely")
    assert executable is not None, "The installed uptimely console script is required"
    environment = os.environ.copy()
    environment.pop("PYTHONPATH", None)

    result = subprocess.run(
        [executable, "build"],
        cwd=root,
        env=environment,
        capture_output=True,
        text=True,
        timeout=90,
    )

    assert result.returncode == 0, result.stderr
    assert not result.stderr
    assert result.stdout == (
        "INFO     | Start spec validation\n"
        "INFO     | Spec validated\n"
        "INFO     | Inspecting Python function bindings\n"
        "INFO     | Compiling execution plan\n"
        "INFO     | Execution plan compiled\n"
        "INFO     | Collecting function inspection metadata\n"
        "INFO     | Packaging project code\n"
        "INFO     | Validating staged build bundle\n"
        "INFO     | Publishing build bundle\n"
        f"{'INFO':8} | "
        f"Build files created to {root / application.BUILD_OUTPUT_DIR}\n"
    )
    bundle = application.load_build_bundle(root)
    assert spec.load_spec(bundle.spec_path).profiles
    assert bundle.execution_plan.invocations
    assert (root / application.BUILD_INSPECTION_FILE).is_file()


def test_project_rebuild_replaces_previous_bundle(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = example_support.copy_example_project(tmp_path / "example")
    bundle = application.load_build_bundle(root)
    old_plan = bundle.execution_plan
    old_spec = bundle.spec_path.read_bytes()
    stale_file = bundle.root / "stale.html"
    stale_file.write_text("stale", encoding="utf-8")

    invoke(monkeypatch, "--project-root", str(root))

    rebuilt_bundle = application.load_build_bundle(root)
    assert rebuilt_bundle.spec_path.read_bytes() == old_spec
    assert {item.id: item for item in rebuilt_bundle.execution_plan.invocations} == {
        item.id: item for item in old_plan.invocations
    }
    assert len(rebuilt_bundle.execution_plan.execution_stages) == len(old_plan.execution_stages)
    assert not (rebuilt_bundle.root / "stale.html").exists()
    assert not (root / "artifacts/spec/spec.json").exists()
    assert not (root / "artifacts/compile/execution_plan.json").exists()


@pytest.mark.parametrize("debug", [False, True])
def test_project_build_explicit_source_does_not_execute_workflow(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    debug: bool,
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delitem(sys.modules, "build_functions", raising=False)
    root = tmp_path / "project"
    root.mkdir()
    (root / "build_functions.py").write_text(
        "import polars\n"
        "def read() -> polars.DataFrame:\n"
        "    raise RuntimeError('Build must not execute spec')\n",
        encoding="utf-8",
    )
    monkeypatch.syspath_prepend(str(root))
    source = root / "source.json"
    source.write_text(
        json.dumps(
            {
                "spec_version": 10,
                "name": "Build-only test",
                "functions": {
                    "read": {
                        "entrypoint": "build_functions:read",
                        "returns": "dataframe",
                    }
                },
                "profiles": {
                    "values": {
                        "features": {"value": {}},
                        "operators": {
                            "read": {
                                "role": "assembly",
                                "compute": {"function": "read"},
                                "interface": {"outputs": ["$features.value"]},
                            }
                        },
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    arguments = ["--json-spec", "source.json"]

    if debug:
        arguments.extend(["--log-level", "debug"])
    invoke(monkeypatch, "--project-root", str(root), *arguments)

    result = capsys.readouterr()
    bundle = application.load_build_bundle(root)
    assert not result.err
    if debug:
        rows = [
            [cell.strip() for cell in line.split("|")[1:-1]]
            for line in result.out.splitlines()
            if line.startswith("|")
        ]
        assert ["Spec", "Spec source", str(source)] in rows
        assert ["Spec", "Number of functions", "1"] in rows
        assert ["Spec", "Number of profiles", "1"] in rows
        assert ["Spec", "Number of features", "1"] in rows
    else:
        assert result.out == (
            "INFO     | Start spec validation\n"
            "INFO     | Spec validated\n"
            "INFO     | Inspecting Python function bindings\n"
            "INFO     | Compiling execution plan\n"
            "INFO     | Execution plan compiled\n"
            "INFO     | Collecting function inspection metadata\n"
            "INFO     | Packaging project code\n"
            "INFO     | Validating staged build bundle\n"
            "INFO     | Publishing build bundle\n"
            f"{'INFO':8} | "
            f"Build files created to {bundle.root}\n"
        )
    assert spec.load_spec(bundle.spec_path).profiles
    assert bundle.execution_plan.invocations
    assert (root / application.BUILD_INSPECTION_FILE).is_file()
    assert not (root / "artifacts/spec").exists()


def test_build_saves_inspection_and_loads_it_without_project_imports(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "project"
    root.mkdir()
    module = root / "inspection_test_functions.py"
    module.write_text(
        "def calculate(value: int, *, scale: float = 2.0) -> float:\n"
        '    """Calculate a scaled value."""\n'
        "    raise RuntimeError('The build must not call this function')\n",
        encoding="utf-8",
    )
    source = root / "source.json"
    source.write_text(
        json.dumps(
            {
                "functions": {
                    "calculate": {
                        "entrypoint": "inspection_test_functions:calculate",
                        "returns": "any",
                    },
                    "disabled": {
                        "entrypoint": "inspection_test_missing:calculate",
                        "returns": "any",
                        "validate_signature": False,
                    },
                }
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.delitem(sys.modules, "inspection_test_functions", raising=False)
    original_read = python_inspection.CallableInspection.read
    reads: list[str] = []

    def read_once(*args: object, **kwargs: object) -> python_inspection.CallableInspection:
        reads.append("read")
        return original_read(*args, **kwargs)

    monkeypatch.setattr(python_inspection.CallableInspection, "read", read_once)
    built = project_build.build(root, json_spec=source)

    assert reads == ["read"]
    assert built.manifest.artifacts.inspection == "inspection.json"
    assert built.inspection_path == root / application.BUILD_INSPECTION_FILE
    assert built.inspection is not None
    record = built.inspection.functions["calculate"]
    assert record.status == "inspected"
    assert record.source_file == module.as_uri()
    assert record.source_origin == "project"
    assert record.signature == "(value: int, *, scale: float = 2.0) -> float"
    assert record.arguments == {"value": "int", "scale": "float"}
    assert record.return_type == "float"
    assert record.docstring == "Calculate a scaled value."
    assert built.inspection.functions["disabled"].status == "disabled"
    assert "inspection_test_missing" not in sys.modules
    module.unlink()
    monkeypatch.delitem(sys.modules, "inspection_test_functions", raising=False)
    loaded = application.load_build_bundle(root)
    assert loaded.inspection == built.inspection
    assert loaded.inspection is not None
    code = presentation.build_code_section(loaded.spec_definition, loaded.inspection)
    rebuilt = code["functions"]["calculate"]
    assert rebuilt["python_args"] == record.arguments
    assert rebuilt["doc"]["summary"] == record.docstring
    assert reads == ["read"]
    assert "inspection_test_functions" not in sys.modules


@pytest.mark.parametrize(
    "damage", ["missing", "malformed", "version", "mismatch", "collision", "undeclared"]
)
def test_bundle_loader_rejects_invalid_inspection(tmp_path: pathlib.Path, damage: str) -> None:
    source = tmp_path / "source.json"
    spec.write_document(spec.Spec(), source)
    built = project_build.build(tmp_path, json_spec=source)
    assert built.inspection_path is not None
    if damage == "missing":
        built.inspection_path.unlink()
    elif damage == "malformed":
        built.inspection_path.write_text("{", encoding="utf-8")
    elif damage == "version":
        built.inspection_path.write_text('{"inspection_version": 2, "functions": {}}')
    elif damage == "mismatch":
        built.inspection_path.write_text(
            json.dumps(
                {
                    "inspection_version": 1,
                    "functions": {
                        "unexpected": {"entrypoint": "missing:call", "status": "disabled"}
                    },
                }
            ),
            encoding="utf-8",
        )
    else:
        manifest_path = built.root / "build.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if damage == "collision":
            manifest["artifacts"]["spec"] = "inspection.json"
        else:
            del manifest["artifacts"]["inspection"]
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(application.BuildError):
        application.load_build_bundle(tmp_path)


def test_failed_inspection_preserves_previous_build(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = copy_unbuilt_example(tmp_path)
    project_build.build(root, code=application.Uptimely(root).config.code)
    before = bundle_files(root)

    def fail_inspection(*_args: object, **_kwargs: object) -> None:
        raise ValueError("inspection failed")

    monkeypatch.setattr(python_inspection.CallableInspection, "read", fail_inspection)
    with pytest.raises(application.ProjectBuildError, match="inspection failed"):
        project_build.build(root, code=application.Uptimely(root).config.code)
    assert bundle_files(root) == before


def test_project_build_debug_summary(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    root = tmp_path / "project"
    source = copy_project_spec(root)
    definition = spec.load_spec(source)
    profiles = list(definition.profiles.values())
    times = iter([10.0, 11.234])
    monkeypatch.setattr(cli.project.time, "perf_counter", lambda: next(times))

    invoke(monkeypatch, "--project-root", str(root), "--log-level", "debug")

    result = capsys.readouterr()
    bundle = application.load_build_bundle(root)
    assert not result.err
    rows = [
        [cell.strip() for cell in line.split("|")[1:-1]]
        for line in result.out.splitlines()
        if line.startswith("|")
    ]
    assert rows == [
        ["Section", "Detail", "Value"],
        ["Build", "Duration", "1.234 s"],
        ["Build", "Output folder", str(bundle.root)],
        ["Spec", "Spec source", str(source)],
        ["Spec", "Number of functions", str(len(definition.functions))],
        ["Spec", "Number of profiles", str(len(profiles))],
        ["Spec", "Number of features", str(sum(len(profile.features) for profile in profiles))],
        ["Plan", "Number of stages", str(len(bundle.execution_plan.stages))],
        ["Plan", "Number of invocations", str(len(bundle.execution_plan.invocations))],
    ]
    assert result.out.index("Build summary\n+") > result.out.index("Publishing build bundle")
    assert "Compiled plan:" not in result.out
    assert result.out.index("| Plan") > result.out.index("Check spec version is an integer")
    assert result.out.endswith(f"Build files created to {bundle.root}\n")


def test_failed_build_prints_trace_without_summary_and_preserves_logging(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    target = logging.getLogger("uptimely")
    handlers, propagate = target.handlers[:], target.propagate

    def fail_build(*args: object, **kwargs: object) -> None:
        logging.getLogger("uptimely.build").debug("attempting build")
        logging.getLogger("uptimely.build").warning("build warning")
        raise ValueError("injected failure")

    monkeypatch.setattr(application.Uptimely, "build", fail_build)

    with pytest.raises(SystemExit) as error:
        invoke(monkeypatch, "--project-root", str(tmp_path), "--log-level", "debug")

    result = capsys.readouterr()
    assert error.value.code == 1
    assert result.out == (f"{'DEBUG':8} | attempting build\n{'WARNING':8} | build warning\n")
    assert "\nBuild summary" not in result.out
    assert "injected failure" in result.err
    assert "Traceback (most recent call last):" in result.err
    assert "fail_build" in result.err
    assert target.handlers == handlers
    assert target.propagate == propagate


def test_project_build_keeps_warnings_visible(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    root = tmp_path / "project"
    copy_project_spec(root)
    original_compile = project_build.compiler.Compiler.compile

    def compile_with_warning(
        self: project_build.compiler.Compiler,
        spec_definition: spec.Spec,
        features: abc.Collection[str] | None = None,
        *,
        validate_spec: bool = True,
    ) -> plan_module.ExecutionPlan:
        compiler_module.logger.warning("Build warning")
        return original_compile(
            self,
            spec_definition,
            features,
            validate_spec=validate_spec,
        )

    monkeypatch.setattr(project_build.compiler.Compiler, "compile", compile_with_warning)

    invoke(monkeypatch, "--project-root", str(root))

    result = capsys.readouterr()
    assert not result.err
    assert result.out == (
        "INFO     | Start spec validation\n"
        "INFO     | Spec validated\n"
        "INFO     | Inspecting Python function bindings\n"
        "INFO     | Compiling execution plan\n"
        f"{'WARNING':8} | Build warning\n"
        "INFO     | Execution plan compiled\n"
        "INFO     | Collecting function inspection metadata\n"
        "INFO     | Packaging project code\n"
        "INFO     | Validating staged build bundle\n"
        "INFO     | Publishing build bundle\n"
        f"{'INFO':8} | "
        f"Build files created to {root / application.BUILD_OUTPUT_DIR}\n"
    )


def test_project_build_compiles_complete_plan(tmp_path: pathlib.Path) -> None:
    root = tmp_path / "project"
    source = copy_project_spec(root)
    source_spec = spec.load_spec(source)

    bundle = project_build.build(root)

    plan_invocations = bundle.execution_plan.invocations
    sinks = [invocation for invocation in plan_invocations if invocation.semantics.is_sink]
    assert sinks
    produced_features = {
        feature
        for invocation in plan_invocations
        for feature in invocation.semantics.output_features
    }
    dimensions = set(source_spec.identifier_ids)
    for sink in sinks:
        assert set(sink.semantics.input_features) <= produced_features | dimensions
    full_plan = example_support.example_bundle().execution_plan
    assert len(bundle.execution_plan.invocations) == len(full_plan.invocations)
    assert len({invocation.id for invocation in bundle.execution_plan.invocations}) == len(
        bundle.execution_plan.invocations
    )
