"""Run against built wheels in a clean virtualenv, without pytest's conftest."""

import asyncio
import importlib.metadata
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest

import installed_analytics
from starlette.types import ASGIApp, Message, Scope

import uptimely
from uptimely.explorer import server as explorer_server

REPOSITORY_ROOT = pathlib.Path(__file__).resolve().parents[2]


def _get(app: ASGIApp, path: str) -> tuple[int, bytes]:
    async def request() -> tuple[int, bytes]:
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

        scope: Scope = {
            "type": "http",
            "asgi": {"version": "3.0", "spec_version": "2.4"},
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "path": path,
            "raw_path": path.encode(),
            "query_string": b"",
            "root_path": "",
            "headers": [],
            "client": ("127.0.0.1", 1234),
            "server": ("127.0.0.1", 8001),
        }
        await app(scope, receive, send)
        start = next(message for message in messages if message["type"] == "http.response.start")
        body = b"".join(
            message.get("body", b"")
            for message in messages
            if message["type"] == "http.response.body"
        )
        return start["status"], body

    return asyncio.run(request())


class InstalledImportsTest(unittest.TestCase):
    """Exercise real console scripts and fresh processes outside the checkout."""

    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="uptimely-installed-test-")
        self.addCleanup(temporary.cleanup)
        self.root = pathlib.Path(temporary.name)
        self.environment = os.environ.copy()
        self.environment.pop("PYTHONPATH", None)
        self.environment.pop("PYTHONHOME", None)
        self.environment["PYTHONNOUSERSITE"] = "1"
        executable = pathlib.Path(sys.executable).with_name("uptimely")
        self.assertTrue(executable.is_file(), f"Missing installed console script: {executable}")
        self.executable = executable

    def command(
        self, *arguments: str, succeeds: bool = True, cwd: pathlib.Path | None = None
    ) -> subprocess.CompletedProcess[str]:
        result = subprocess.run(
            [str(self.executable), *arguments],
            cwd=cwd or self.root,
            env=self.environment,
            capture_output=True,
            text=True,
            timeout=90,
            check=False,
        )
        if succeeds:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertFalse(result.stderr, result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0, result.stdout)
            self.assertIn("ERROR    |", result.stderr)
        return result

    def test_environment_is_not_editable_or_using_the_checkout(self) -> None:
        for module in (uptimely, installed_analytics):
            with self.subTest(module=module.__name__):
                self.assertIsNotNone(module.__file__)
                location = pathlib.Path(module.__file__).resolve()
                self.assertTrue(location.is_relative_to(sys.prefix), str(location))
                self.assertFalse(location.is_relative_to(REPOSITORY_ROOT), str(location))
        for entry in sys.path:
            if entry.endswith(".__path_hook__"):
                continue
            self.assertFalse(pathlib.Path(entry).resolve().is_relative_to(REPOSITORY_ROOT), entry)
        distribution = importlib.metadata.distribution("uptimely-core")
        direct_url = json.loads(distribution.read_text("direct_url.json") or "{}")
        self.assertFalse(direct_url.get("dir_info", {}).get("editable", False))
        packaged_files = [str(path) for path in distribution.files or []]
        self.assertFalse(any(path.startswith("example/") for path in packaged_files))
        distribution_directory = pathlib.Path(
            os.environ.get("UPTIMELY_DIST_DIR", REPOSITORY_ROOT / "dist")
        )
        source_distribution = distribution_directory / (
            f"uptimely_core-{importlib.metadata.version('uptimely-core')}.tar.gz"
        )
        with tarfile.open(source_distribution) as archive:
            self.assertFalse(any("/example/" in name for name in archive.getnames()))

    def test_standalone_example_builds_and_runs(self) -> None:
        source = pathlib.Path(os.environ["UPTIMELY_EXAMPLE_DIR"])
        project = self.root / "pump-analytics"
        shutil.copytree(source, project)
        result = self.command("build", "--project-root", str(project), cwd=project)
        self.assertIn("Build files created", result.stdout)
        build = project / "artifacts" / "build"
        manifest = json.loads((build / "build.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["artifacts"]["inspection"], "inspection.json")
        frontend = pathlib.Path(uptimely.__file__).parent / "explorer_frontend" / "static"
        self.assertTrue(frontend.resolve().is_relative_to(pathlib.Path(sys.prefix).resolve()))
        self.assertTrue((frontend / "index.html").is_file())
        self.assertTrue((frontend / "css" / "explorer.css").is_file())
        self.assertTrue((frontend / "js" / "lineage" / "feature_lineage.js").is_file())
        self.assertTrue((frontend / "css" / "lineage.css").is_file())
        app = explorer_server.create_app(project)
        for path in ("/", "/css/explorer.css", "/js/lineage/feature_lineage.js"):
            status, body = _get(app, path)
            self.assertEqual(status, 200, path)
            self.assertTrue(body, path)
        exported = self.root / "explorer-export"
        self.command("export", str(project), "--output", str(exported))
        self.assertEqual(
            (exported / "index.html").read_bytes(), (frontend / "index.html").read_bytes()
        )
        self.assertTrue((exported / "js" / "lineage" / "feature_lineage.js").is_file())
        self.assertEqual(
            json.loads((exported / "data" / "build.json").read_text(encoding="utf-8"))["build"][
                "build_version"
            ],
            manifest["build_version"],
        )
        plan = json.loads((build / "plan.json").read_text(encoding="utf-8"))
        self.assertTrue(plan["invocations"])
        deployment = self.root / "deployed-pump-analytics"
        shutil.copytree(build, deployment / "artifacts" / "build")
        shutil.copytree(project / "data" / "input", deployment / "data" / "input")
        shutil.copyfile(project / "uptimely.toml", deployment / "uptimely.toml")
        result = self.command("run", str(deployment), "--preview", "2", cwd=deployment)
        self.assertIn("Engine processed", result.stdout)
        self.assertIn("Profile:", result.stdout)
        workflow_output = deployment / "data" / "output" / "pump_external_workflow_results.csv"
        self.assertIn("CWP-101,0.75", workflow_output.read_text(encoding="utf-8"))

    def test_installed_project_builds_and_executes_in_separate_processes(self) -> None:
        project = self.root / "project"
        spec_path = REPOSITORY_ROOT / "tests" / "fixtures" / "installed_project" / "spec/spec.json"
        self.command("build", str(project), "--json-spec", str(spec_path))
        build = project / "artifacts" / "build"
        plan = json.loads((build / "plan.json").read_text(encoding="utf-8"))
        self.assertEqual(
            {invocation["entrypoint"] for invocation in plan["invocations"]},
            {
                "installed_analytics.functions:Readers.values",
            },
        )
        config = project / "uptimely.toml"
        config.write_text("", encoding="utf-8")
        result = self.command("run", "--project-root", str(project), "--preview", "2")
        self.assertIn("Engine processed 1 profiles in ", result.stdout)
        self.assertIn("Profile: values", result.stdout)
        result = subprocess.run(
            [
                sys.executable,
                "-I",
                "-c",
                "import json, pathlib, sys\n"
                "from uptimely import application, engine\n"
                "original_path = sys.path.copy()\n"
                "bundle = application.load_build_bundle(pathlib.Path(sys.argv[1]))\n"
                "result = engine.Engine(bundle, engine.EngineConfig()).run()\n"
                "assert not result.failures, result.failures\n"
                "assert set(result.invocation_statuses.values()) == {'succeeded'}\n"
                "assert sys.path == original_path\n"
                "print(json.dumps(result.datasets['values'].to_dict(as_series=False)))\n",
                str(project),
            ],
            cwd=self.root,
            env=self.environment,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {"row": [1, 2], "value": [2, 3]})

        json_project = self.root / "json-project"
        self.command("build", str(json_project), "--json-spec", str(build / "spec.json"))
        result = self.command("run", str(json_project), "--config", str(config), "--preview", "2")
        self.assertIn("Profile: values", result.stdout)

    def test_missing_runtime_dependency_is_deferred_but_not_hidden(self) -> None:
        project = self.root / "project"
        spec_path = REPOSITORY_ROOT / "tests" / "fixtures" / "installed_project" / "spec/spec.json"
        self.command("build", str(project), "--json-spec", str(spec_path))
        build = project / "artifacts" / "build"
        source = json.loads((build / "spec.json").read_text(encoding="utf-8"))
        function = next(iter(source["functions"].values()))
        function["entrypoint"] = "installed_analytics.unavailable:read"
        function["validate_signature"] = False
        source_path = self.root / "deferred.json"
        source_path.write_text(json.dumps(source), encoding="utf-8")
        self.command("build", str(project), "--json-spec", str(source_path))
        config = self.root / "config.toml"
        config.write_text("", encoding="utf-8")
        result = self.command("run", str(project), "--config", str(config), succeeds=False)
        self.assertIn("uptimely_missing_runtime_dependency", result.stderr)
        self.assertIn("installed_analytics.unavailable:read", result.stderr)
        self.assertNotIn("Engine processed", result.stdout)

        function["validate_signature"] = True
        source_path.write_text(json.dumps(source), encoding="utf-8")
        result = self.command(
            "build", str(project), "--json-spec", str(source_path), succeeds=False
        )
        self.assertIn("uptimely_missing_runtime_dependency", result.stderr)
        self.assertIn("installed_analytics.unavailable:read", result.stderr)


if __name__ == "__main__":
    unittest.main()
