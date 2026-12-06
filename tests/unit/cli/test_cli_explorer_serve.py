"""Tests for the packaged Explorer frontend and artifact APIs."""

import asyncio
import datetime
import io
import json
import logging
import pathlib
import urllib.parse
import zipfile

import polars as pl
import pytest
from starlette.types import ASGIApp, Message, Scope
from support import examples as example_support

from uptimely import application, engine, spec
from uptimely import plan as execution_plan
from uptimely.cli import explorer
from uptimely.codebase.python import inspection as python_inspection
from uptimely.explorer import server as explorer_server
from uptimely.run import store as run_store
from uptimely.test import models as test_models
from uptimely.test import store as test_store


def _build_project(project_root: pathlib.Path, name: str = "Example project") -> None:
    source = project_root / "spec.json"
    spec.write_document(spec.Spec(name=name), source)
    application.build(project_root, json_spec=source)


def _get(app: ASGIApp, path: str) -> tuple[int, bytes, dict[str, str]]:
    async def request() -> tuple[int, bytes, dict[str, str]]:
        messages: list[Message] = []
        request_sent = False

        async def receive() -> Message:
            nonlocal request_sent
            if request_sent:
                return {"type": "http.disconnect"}
            request_sent = True
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(message: Message) -> None:
            messages.append(message)

        url = urllib.parse.urlsplit(path)
        scope: Scope = {
            "type": "http",
            "asgi": {"version": "3.0", "spec_version": "2.4"},
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "path": url.path,
            "raw_path": url.path.encode(),
            "query_string": url.query.encode(),
            "root_path": "",
            "headers": [],
            "client": ("127.0.0.1", 1234),
            "server": ("127.0.0.1", 8001),
        }
        await app(scope, receive, send)
        start = next(message for message in messages if message["type"] == "http.response.start")
        status = start["status"]
        headers = {key.decode().lower(): value.decode() for key, value in start.get("headers", [])}
        body = b"".join(
            message.get("body", b"")
            for message in messages
            if message["type"] == "http.response.body"
        )
        return status, body, headers

    return asyncio.run(request())


def _saved_run(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> engine.Engine:
    source = tmp_path / "spec.json"
    spec.write_document(spec.Spec(), source)
    bundle = application.build(tmp_path, json_spec=source)
    runtime = engine.Engine(bundle, engine.EngineConfig())

    def execute(**kwargs: object) -> engine.ExecutionResult:
        logging.getLogger("uptimely.engine").warning("saved message")
        return engine.ExecutionResult(
            datasets={"sample": pl.DataFrame({"value": [1, 2, 3]})},
            calculated_outputs={},
            invocation_statuses={},
            durations={},
            failures={},
            plan_version=execution_plan.PLAN_VERSION,
        )

    monkeypatch.setattr(runtime, "_execute", execute)
    runtime.run(preview_rows=2)
    return runtime


@pytest.mark.parametrize("path", ["/", "/css/spec.css", "/js/catalogs/catalog_renderer.js"])
def test_frontend_assets_require_cache_revalidation(tmp_path: pathlib.Path, path: str) -> None:
    app = explorer_server.create_app(tmp_path)
    status, body, headers = _get(app, path)
    assert status == 200
    assert body
    assert headers["cache-control"] == "no-cache"
    assert "etag" in headers


def test_api_documentation_describes_explorer_endpoints(tmp_path: pathlib.Path) -> None:
    app = explorer_server.create_app(tmp_path)
    for path in ("/docs", "/redoc"):
        status, body, _ = _get(app, path)
        assert status == 200
        assert b"/openapi.json" in body

    status, body, _ = _get(app, "/openapi.json")
    assert status == 200
    schema = json.loads(body)
    assert schema["info"]["title"] == "Uptimely Explorer API"
    assert set(schema["paths"]) == {
        "/api/build",
        "/api/build/spec",
        "/api/build/plan",
        "/api/build/code",
        "/api/build/runtime",
        "/api/explorer/export",
        "/api/test",
        "/api/test/cases/{profile}",
        "/api/run",
        "/api/run/preview/{profile_id}",
        "/api/run/logs",
    }
    for path, model in (
        ("/api/build", "BuildData"),
        ("/api/build/spec", "SpecData"),
        ("/api/build/plan", "PlanData"),
        ("/api/build/code", "CodeData"),
        ("/api/build/runtime", "RuntimeData"),
    ):
        responses = schema["paths"][path]["get"]["responses"]
        assert responses["200"]["content"]["application/json"]["schema"]["$ref"].endswith(model)
        assert "503" in responses
    assert (
        schema["paths"]["/api/run/logs"]["get"]["responses"]["200"]["content"]["application/json"][
            "schema"
        ]["type"]
        == "array"
    )
    export = schema["paths"]["/api/explorer/export"]["get"]["responses"]["200"]["content"]
    assert export == {"application/zip": {"schema": {"type": "string", "format": "binary"}}}
    case_parameters = schema["paths"]["/api/test/cases/{profile}"]["get"]["parameters"]
    assert any(item["name"] == "started_at" and item["required"] for item in case_parameters)


def test_run_api_reads_fresh_metadata_previews_and_logs(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = explorer_server.create_app(tmp_path)
    assert _get(app, "/api/run")[0] == 404
    runtime = _saved_run(tmp_path, monkeypatch)

    status, body, headers = _get(app, "/api/run")
    assert status == 200
    assert headers["cache-control"] == "no-store"
    manifest = json.loads(body)
    run_id = manifest["run_id"]
    assert manifest["status"] == "succeeded"
    assert "format_version" not in manifest

    status, body, headers = _get(app, f"/api/run/preview/sample?run_id={run_id}")
    assert status == 200
    assert headers["cache-control"] == "no-store"
    assert json.loads(body)["rows"] == [[1], [2]]
    status, body, _ = _get(app, f"/api/run/logs?run_id={run_id}&offset=0&limit=1")
    assert status == 200
    assert json.loads(body)[0]["message"] == "saved message"
    assert _get(app, "/api/run/preview/missing")[0] == 404
    for query in ("offset=-1", "limit=0", "limit=1001", "limit=invalid"):
        assert _get(app, f"/api/run/logs?{query}")[0] == 422

    runtime.run()
    assert json.loads(_get(app, "/api/run")[1])["run_id"] != run_id
    assert _get(app, f"/api/run/preview/sample?run_id={run_id}")[0] == 409
    assert _get(app, f"/api/run/logs?run_id={run_id}")[0] == 409


@pytest.mark.parametrize("old_version", [1, 2, 3])
def test_test_api_reads_latest_valid_report_without_caching(
    tmp_path: pathlib.Path, old_version: int
) -> None:
    app = explorer_server.create_app(tmp_path)
    assert _get(app, "/api/test")[0] == 404
    report = test_models.TestReport(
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
    report_path = tmp_path / "artifacts" / "test" / "test.json"
    tests = test_store.TestStore(tmp_path)
    tests.save_cases(report)
    tests.save_report(report)

    status, body, headers = _get(app, "/api/test")

    assert status == 200
    assert headers["cache-control"] == "no-store"
    case = json.loads(body)["cases"][0]
    assert "data" not in case
    status, body, _ = _get(app, "/api/test/cases/pump?started_at=2026-11-24T00%3A00%3A00Z")
    assert status == 200
    details = json.loads(body)["calculate"]["cases"]["basic"]
    assert details["expected"]["return"] == [{"x": 2}]
    assert details["actual"] == [{"x": 3}]
    assert details["call"] == {
        "function": "example:calculate",
        "arguments": {"dataset": "$dataset", "limit": 7},
        "dataframe_inputs": {"/dataset": "dataset"},
    }
    assert _get(app, "/api/test/cases/pump?started_at=2026-11-23T00%3A00%3A00Z")[0] == 409
    assert _get(app, "/api/test/cases/other?started_at=2026-11-24T00%3A00%3A00Z")[0] == 404
    (tmp_path / "artifacts" / "test" / "cases" / "pump.json").unlink()
    assert _get(app, "/api/test/cases/pump?started_at=2026-11-24T00%3A00%3A00Z")[0] == 503

    report_path.write_text(
        json.dumps(
            {
                "version": old_version,
                "started_at": "2026-11-24T00:00:00Z",
                "status": "passed",
                "cases": [
                    {
                        "profile": "pump",
                        "operator": "calculate",
                        "case": "basic",
                        "status": "passed",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    status, body, _ = _get(app, "/api/test")
    assert status == 200
    assert json.loads(body)["cases"][0]["data"] is None
    assert json.loads(body)["cases"][0]["call"] is None


@pytest.mark.parametrize("damage", ["missing", "corrupt"])
def test_test_api_reports_incomplete_reports(tmp_path: pathlib.Path, damage: str) -> None:
    report_path = tmp_path / "artifacts" / "test" / "test.json"
    report_path.parent.mkdir(parents=True)
    if damage == "corrupt":
        report_path.write_text("{", encoding="utf-8")

    status, body, _ = _get(explorer_server.create_app(tmp_path), "/api/test")

    assert status == (404 if damage == "missing" else 503)
    assert json.loads(body)["detail"]


@pytest.mark.parametrize("artifact", ["run.json", "preview/sample.json", "log.jsonl"])
@pytest.mark.parametrize("damage", ["missing", "corrupt"])
def test_run_api_reports_invalid_or_missing_artifacts(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, artifact: str, damage: str
) -> None:
    _saved_run(tmp_path, monkeypatch)
    saved = run_store.RunStore(tmp_path)
    path = saved.root / artifact
    if damage == "missing":
        path.unlink()
    else:
        path.write_text("{", encoding="utf-8")
    endpoint = {
        "run.json": "/api/run",
        "preview/sample.json": "/api/run/preview/sample",
        "log.jsonl": "/api/run/logs",
    }[artifact]

    status, body, _ = _get(explorer_server.create_app(tmp_path), endpoint)

    assert status == (404 if artifact == "run.json" and damage == "missing" else 503)
    assert json.loads(body)["detail"]


def test_app_serves_packaged_frontend_and_build_sections(tmp_path: pathlib.Path) -> None:
    _build_project(tmp_path)
    app = explorer_server.create_app(tmp_path)

    status, body, _ = _get(app, "/")
    assert status == 200
    assert b"Analytics Explorer" in body
    assert _get(app, "/css/explorer.css")[0] == 200
    for path in (
        "/js/application/bootstrap.js",
        "/js/application/view_controller.js",
        "/js/catalogs/catalog_renderer.js",
        "/js/lineage/feature_lineage.js",
        "/js/animation/playback_controller.js",
        "/js/rendering/shared_markup.js",
        "/js/navigation/sidebar_controls.js",
        "/js/theme/tailwind_theme.js",
    ):
        assert _get(app, path)[0] == 200

    for path in (
        "/api/build",
        "/api/build/spec",
        "/api/build/plan",
        "/api/build/code",
        "/api/build/runtime",
    ):
        status, body, headers = _get(app, path)
        assert status == 200
        assert headers["cache-control"] == "no-store"
        assert isinstance(json.loads(body), dict)
    overview = json.loads(_get(app, "/api/build")[1])
    assert set(overview) == {"project", "build", "scope"}
    assert overview["project"]["name"] == "Example project"


def test_apps_keep_project_artifacts_separate(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = tmp_path / "first"
    second = tmp_path / "second"
    first.mkdir()
    second.mkdir()
    _saved_run(first, monkeypatch)
    test_store.TestStore(first).save_report(
        test_models.TestReport(
            started_at=datetime.datetime(2026, 11, 24, tzinfo=datetime.UTC),
            status="passed",
        )
    )
    _build_project(second, "Second project")

    first_app = explorer_server.create_app(first)
    second_app = explorer_server.create_app(second)

    assert _get(first_app, "/api/run")[0] == 200
    assert _get(second_app, "/api/run")[0] == 404
    assert _get(first_app, "/api/test")[0] == 200
    assert _get(second_app, "/api/test")[0] == 404
    assert json.loads(_get(first_app, "/api/build")[1])["project"]["name"] != "Second project"
    assert json.loads(_get(second_app, "/api/build")[1])["project"]["name"] == "Second project"
    status, body, _ = _get(second_app, "/api/explorer/export")
    assert status == 200
    with zipfile.ZipFile(io.BytesIO(body)) as archive:
        assert json.loads(archive.read("data/build.json"))["project"]["name"] == "Second project"


def test_api_reads_sections_after_project_rebuild(tmp_path: pathlib.Path) -> None:
    project_root = tmp_path / "project"
    spec_path = project_root / "spec.json"
    definition = spec.Spec(name="Before rebuild")
    spec.write_document(definition, spec_path)
    application.build(project_root, json_spec=spec_path)
    app = explorer_server.create_app(project_root)

    assert json.loads(_get(app, "/api/build")[1])["project"]["name"] == "Before rebuild"

    definition.name = "After rebuild"
    spec.write_document(definition, spec_path)
    application.build(project_root, json_spec=spec_path)

    assert json.loads(_get(app, "/api/build")[1])["project"]["name"] == "After rebuild"
    assert json.loads(_get(app, "/api/build/spec")[1])["catalogs"]["configuration"]["name"] == (
        "After rebuild"
    )


def test_build_sections_read_only_the_artifacts_they_need(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    example_project_factory: example_support.ProjectFactory,
) -> None:
    root = example_project_factory(tmp_path / "project")
    app = explorer_server.create_app(root)

    def fail_inspection(*args: object, **kwargs: object) -> None:
        pytest.fail("Reading a saved build must not inspect project code")

    monkeypatch.setattr(python_inspection.CallableInspection, "read", fail_inspection)
    assert _get(app, "/api/build/code")[0] == 200
    runtime = json.loads(_get(app, "/api/build/runtime")[1])
    assert runtime["language"] == "python"
    assert runtime["requirements_path"] == "runtime/pyproject.toml"
    assert "[project]" in runtime["requirements"]

    (root / application.BUILD_EXECUTION_PLAN_FILE).write_text("{", encoding="utf-8")
    assert _get(app, "/api/build/plan")[0] == 503
    for path in ("/api/build", "/api/build/spec", "/api/build/code", "/api/build/runtime"):
        assert _get(app, path)[0] == 200

    (root / application.BUILD_INSPECTION_FILE).write_text("{", encoding="utf-8")
    assert _get(app, "/api/build/code")[0] == 503
    assert _get(app, "/api/build/spec")[0] == 200
    assert _get(app, "/api/build/runtime")[0] == 200

    (root / application.BUILD_OUTPUT_DIR / runtime["requirements_path"]).unlink()
    assert _get(app, "/api/build/runtime")[0] == 503
    assert _get(app, "/api/build/spec")[0] == 200


@pytest.mark.parametrize("kind", ["missing", "corrupt", "unsupported"])
def test_build_api_reports_rebuild_instructions(tmp_path: pathlib.Path, kind: str) -> None:
    manifest_path = tmp_path / application.BUILD_MANIFEST_FILE
    if kind != "missing":
        _build_project(tmp_path)
        content = "not json" if kind == "corrupt" else json.dumps({"build_version": 99})
        manifest_path.write_text(content, encoding="utf-8")

    status, body, _ = _get(explorer_server.create_app(tmp_path), "/api/build")

    assert status == 503
    assert "uptimely build" in json.loads(body)["detail"]


def test_export_route_returns_static_zip_with_relative_data_url(
    tmp_path: pathlib.Path,
) -> None:
    _build_project(tmp_path)

    status, body, headers = _get(explorer_server.create_app(tmp_path), "/api/explorer/export")

    assert status == 200
    assert headers["content-type"] == "application/zip"
    with zipfile.ZipFile(io.BytesIO(body)) as archive:
        assert json.loads(archive.read("data/build.json"))["project"]["name"] == "Example project"
        assert '"./data/spec.json"' in archive.read("config.js").decode("utf-8")


@pytest.mark.parametrize("kind", ["missing", "file"])
def test_create_app_rejects_missing_project_root(tmp_path: pathlib.Path, kind: str) -> None:
    project_root = tmp_path / "project"
    if kind == "file":
        project_root.write_text("not a directory", encoding="utf-8")

    with pytest.raises(NotADirectoryError):
        explorer_server.create_app(project_root)


def test_serve_explorer_uses_uvicorn_without_a_build_lock(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    root = tmp_path / "project"
    root.mkdir()
    _build_project(root)
    calls: list[tuple[str, int]] = []
    cwd = pathlib.Path.cwd()

    def run(app: ASGIApp, host: str, port: int) -> None:
        calls.append((host, port))
        assert _get(app, "/")[0] == 200
        assert _get(app, "/api/build")[0] == 200
        with application.build_lock(root, exclusive=True, wait=False):
            pass
        raise KeyboardInterrupt

    monkeypatch.setattr(explorer_server.uvicorn, "run", run)
    caplog.set_level(logging.INFO, logger="uptimely.explorer.server")

    explorer.serve_explorer(root, port=0, scope="selected features: pressure")

    assert pathlib.Path.cwd() == cwd
    assert calls == [("127.0.0.1", 0)]
    assert "http://127.0.0.1:0/" not in caplog.text
    assert "build scope: selected features: pressure" in caplog.text
    assert "Spec explorer server stopped." in caplog.text


def test_serve_explorer_propagates_server_errors(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    tmp_path.mkdir(exist_ok=True)

    def fail(*args: object, **kwargs: object) -> None:
        raise OSError("address already in use")

    monkeypatch.setattr(explorer_server.uvicorn, "run", fail)

    with pytest.raises(OSError, match="address already in use"):
        explorer.serve_explorer(tmp_path, port=8001)
