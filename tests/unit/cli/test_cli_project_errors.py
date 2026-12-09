import pathlib
import sys

import pytest

from uptimely import application
from uptimely.cli import cli


def invoke(monkeypatch: pytest.MonkeyPatch, *arguments: str) -> None:
    monkeypatch.setattr(sys, "argv", ["uptimely", "build", *arguments])
    cli.main()


def test_project_build_missing_source(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as error:
        invoke(monkeypatch, "--project-root", str(tmp_path))
    assert error.value.code == 1
    assert "Project build source loading failed: No spec source found" in capsys.readouterr().err
    assert not (tmp_path / application.ARTIFACTS_DIR).exists()


def test_project_build_help(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(sys, "argv", ["uptimely", "build", "--help"])
    with pytest.raises(SystemExit) as error:
        cli.main()
    assert error.value.code == 0
    result = capsys.readouterr()
    assert "--json-spec" in result.out
    assert "--yaml-spec" in result.out
    assert "--project-root" in result.out
    assert "--features" not in result.out
    assert "--log-level" in result.out
    assert not result.err


@pytest.mark.parametrize(
    "arguments",
    [
        [
            "build",
            "--json-spec",
            "source.json",
            "--yaml-spec",
            "source.yaml",
        ],
        ["build", "--output", "custom"],
        ["build", "--features", "pump_health_score"],
        ["build", "--verbose"],
        ["build", "--verbose"],
        ["feature-graph", "--verbose"],
    ],
)
def test_project_requires_valid_arguments(
    monkeypatch: pytest.MonkeyPatch, arguments: list[str]
) -> None:
    monkeypatch.setattr(sys, "argv", ["uptimely", *arguments])
    with pytest.raises(SystemExit) as error:
        cli.main()
    assert error.value.code == 2
