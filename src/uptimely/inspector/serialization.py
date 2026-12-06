"""JSON serialization and file I/O for inspection models."""

from __future__ import annotations

import pathlib

from . import models


def export_json(inspection: models.Inspection, path: str | pathlib.Path) -> pathlib.Path:
    """Serialize inspection results to a JSON file."""
    target = pathlib.Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(inspection.model_dump_json(indent=2), encoding="utf-8")
    return target


def from_json(path: str | pathlib.Path) -> models.Inspection:
    """Deserialize inspection results from a JSON file."""
    return models.Inspection.model_validate_json(pathlib.Path(path).read_text(encoding="utf-8"))
