"""FastAPI routes for saved runs, previews, and logs."""

import json
import pathlib
import typing
from collections import abc

import fastapi
import fastapi.responses

from uptimely.run import store as run_store


def _read_run(load: abc.Callable[[], str]) -> fastapi.responses.Response:
    """Map run-storage errors to explicit API errors without caching snapshots."""
    try:
        content = load()
    except run_store.RunNotFoundError as error:
        raise fastapi.HTTPException(status_code=404, detail=str(error)) from error
    except run_store.RunChangedError as error:
        raise fastapi.HTTPException(status_code=409, detail=str(error)) from error
    except KeyError as error:
        raise fastapi.HTTPException(status_code=404, detail=str(error)) from error
    except (OSError, UnicodeDecodeError, ValueError) as error:
        raise fastapi.HTTPException(
            status_code=503, detail=f"Saved run could not be read: {error}"
        ) from error
    return fastapi.responses.Response(
        content, media_type="application/json", headers={"Cache-Control": "no-store"}
    )


def create_router(project_root: pathlib.Path) -> fastapi.APIRouter:
    """Create run routes for a project.

    Args:
        project_root: Project directory containing the run artifacts.

    Returns:
        Router bound to the project.
    """
    router = fastapi.APIRouter()
    runs = run_store.RunStore(project_root)

    @router.get("/api/run", include_in_schema=False)
    def run_data() -> fastapi.responses.Response:
        return _read_run(lambda: runs.read_manifest().model_dump_json())

    @router.get("/api/run/preview/{profile_id}", include_in_schema=False)
    def run_preview(profile_id: str, run_id: str | None = None) -> fastapi.responses.Response:
        return _read_run(lambda: runs.read_preview(profile_id, run_id=run_id).model_dump_json())

    @router.get("/api/run/logs", include_in_schema=False)
    def run_logs(
        run_id: str | None = None,
        offset: typing.Annotated[int, fastapi.Query(ge=0)] = 0,
        limit: typing.Annotated[int, fastapi.Query(ge=1, le=1000)] = 1000,
    ) -> fastapi.responses.Response:
        return _read_run(
            lambda: json.dumps(
                [
                    entry.model_dump(mode="json")
                    for entry in runs.read_logs(run_id=run_id, offset=offset, limit=limit)
                ]
            )
        )

    return router
