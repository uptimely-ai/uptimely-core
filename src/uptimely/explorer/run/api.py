"""FastAPI routes for saved runs, previews, and logs."""

import json
import pathlib
import typing
from collections import abc

import fastapi
import fastapi.responses

from uptimely.run import models as run_models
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
    router = fastapi.APIRouter(tags=["Run"])
    runs = run_store.RunStore(project_root)

    @router.get(
        "/api/run",
        response_model=run_models.RunManifest,
        responses={
            404: {"description": "No saved run is available."},
            503: {"description": "The saved run could not be read."},
        },
    )
    def run_data() -> fastapi.responses.Response:
        """Read the latest saved run manifest."""
        return _read_run(lambda: runs.read_manifest().model_dump_json())

    @router.get(
        "/api/run/preview/{profile_id}",
        response_model=run_models.ProfilePreview,
        responses={
            404: {"description": "The run or profile preview was not found."},
            409: {"description": "The requested run is no longer the latest run."},
            503: {"description": "The saved preview could not be read."},
        },
    )
    def run_preview(
        profile_id: str,
        run_id: typing.Annotated[
            str | None, fastapi.Query(description="Run ID from the latest manifest.")
        ] = None,
    ) -> fastapi.responses.Response:
        """Read a saved profile preview."""
        return _read_run(lambda: runs.read_preview(profile_id, run_id=run_id).model_dump_json())

    @router.get(
        "/api/run/logs",
        response_model=list[run_models.LogEntry],
        responses={
            404: {"description": "No saved run is available."},
            409: {"description": "The requested run is no longer the latest run."},
            503: {"description": "The saved logs could not be read."},
        },
    )
    def run_logs(
        run_id: typing.Annotated[
            str | None, fastapi.Query(description="Run ID from the latest manifest.")
        ] = None,
        offset: typing.Annotated[
            int, fastapi.Query(ge=0, description="Number of log entries to skip.")
        ] = 0,
        limit: typing.Annotated[
            int, fastapi.Query(ge=1, le=1000, description="Maximum number of entries to return.")
        ] = 1000,
    ) -> fastapi.responses.Response:
        """Read a page of saved run logs."""
        return _read_run(
            lambda: json.dumps(
                [
                    entry.model_dump(mode="json")
                    for entry in runs.read_logs(run_id=run_id, offset=offset, limit=limit)
                ]
            )
        )

    return router
