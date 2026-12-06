"""FastAPI routes for the saved Explorer build snapshot."""

import json
import pathlib

import fastapi
import fastapi.responses

from uptimely.build import bundle, errors

from . import presentation

_BUILD_INSTRUCTION = "Run 'uptimely build' to generate a valid Explorer snapshot."


def create_router(project_root: pathlib.Path) -> fastapi.APIRouter:
    """Create build routes for a project.

    Args:
        project_root: Project directory containing the build artifacts.

    Returns:
        Router bound to the project.
    """
    router = fastapi.APIRouter(tags=["Build"])

    @router.get(
        "/api/explorer",
        response_model=presentation.ExplorerPresentationData,
        responses={503: {"description": "The build snapshot is missing, invalid, or unavailable."}},
    )
    def explorer_data() -> fastapi.responses.Response:
        """Read the current Explorer build snapshot."""
        try:
            contents = bundle.BundleStore(project_root).read_explorer_snapshot()
            data: object = json.loads(contents.decode("utf-8"))
        except FileNotFoundError as error:
            raise fastapi.HTTPException(
                status_code=503, detail=f"Explorer data is missing. {_BUILD_INSTRUCTION}"
            ) from error
        except (OSError, errors.BuildLockError, UnicodeDecodeError, json.JSONDecodeError) as error:
            raise fastapi.HTTPException(
                status_code=503,
                detail=f"Explorer data could not be read: {error}. {_BUILD_INSTRUCTION}",
            ) from error

        try:
            content = presentation.serialize_presentation_data(
                presentation.validate_presentation_data(data)
            )
        except (TypeError, ValueError) as error:
            raise fastapi.HTTPException(
                status_code=503,
                detail=f"Explorer data is invalid or unsupported: {error}. {_BUILD_INSTRUCTION}",
            ) from error
        return fastapi.responses.Response(
            content, media_type="application/json", headers={"Cache-Control": "no-store"}
        )

    return router
