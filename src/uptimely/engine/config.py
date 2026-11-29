"""Runtime configuration for project plan execution."""

from __future__ import annotations

import pydantic

DEFAULT_PREVIEW_ROWS = 5


class EngineConfig(pydantic.BaseModel):
    """Runtime configuration for an execution engine."""

    model_config = pydantic.ConfigDict(extra="forbid", frozen=True)

    preview_rows: int = pydantic.Field(default=DEFAULT_PREVIEW_ROWS, gt=0, strict=True)
