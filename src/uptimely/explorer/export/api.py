"""FastAPI route for exporting the Explorer."""

import json
import pathlib
import shutil
import tempfile

import fastapi
import fastapi.responses
import starlette.background

from uptimely.build import errors as build_errors

from . import static

_BUILD_INSTRUCTION = "Run 'uptimely build' to generate a valid build."


def create_router(project_root: pathlib.Path) -> fastapi.APIRouter:
    """Create the export route for a project.

    Args:
        project_root: Project directory containing the Explorer artifacts.

    Returns:
        Router bound to the project.
    """
    router = fastapi.APIRouter(tags=["Export"])

    @router.get(
        "/api/explorer/export",
        response_class=fastapi.responses.FileResponse,
        responses={
            200: {
                "description": "Static Explorer ZIP archive.",
                "content": {"application/zip": {"schema": {"type": "string", "format": "binary"}}},
            },
            500: {"description": "The export could not be written."},
            503: {"description": "The saved artifacts cannot be exported."},
        },
    )
    def export_explorer() -> fastapi.responses.FileResponse:
        """Download a static Explorer export."""
        temporary_root = pathlib.Path(tempfile.mkdtemp(prefix="uptimely-explorer-export-"))
        archive = temporary_root / "uptimely-explorer.zip"
        try:
            static.export_static(project_root, archive)
        except (
            FileNotFoundError,
            UnicodeDecodeError,
            json.JSONDecodeError,
            TypeError,
            ValueError,
            LookupError,
            build_errors.BuildError,
            build_errors.BuildLockError,
        ) as error:
            shutil.rmtree(temporary_root)
            raise fastapi.HTTPException(
                status_code=503,
                detail=f"Explorer export failed: {error}. {_BUILD_INSTRUCTION}",
            ) from error
        except OSError as error:
            shutil.rmtree(temporary_root)
            raise fastapi.HTTPException(
                status_code=500, detail=f"Explorer export failed: {error}"
            ) from error
        return fastapi.responses.FileResponse(
            archive,
            filename=archive.name,
            media_type="application/zip",
            background=starlette.background.BackgroundTask(shutil.rmtree, temporary_root),
        )

    return router
