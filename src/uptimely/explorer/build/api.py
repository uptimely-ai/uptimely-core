"""FastAPI routes for individual saved build sections."""

import pathlib

import fastapi
import fastapi.responses

from uptimely.build import bundle, errors

from . import data

_BUILD_INSTRUCTION = "Run 'uptimely build' to generate a valid build."


def create_router(project_root: pathlib.Path) -> fastapi.APIRouter:
    """Create build routes for a project."""
    router = fastapi.APIRouter(tags=["Build"])

    def read(section: data.Section) -> fastapi.responses.JSONResponse:
        try:
            with bundle.BundleStore(project_root).read_artifacts() as artifacts:
                content = data.read_section(artifacts, section)
            return fastapi.responses.JSONResponse(content, headers={"Cache-Control": "no-store"})
        except (
            errors.BuildError,
            errors.BuildLockError,
            OSError,
            UnicodeDecodeError,
            ValueError,
            TypeError,
            LookupError,
        ) as error:
            raise fastapi.HTTPException(
                status_code=503,
                detail=f"Build {section} is unavailable: {error}. {_BUILD_INSTRUCTION}",
            ) from error

    @router.get(
        "/api/build",
        response_model=data.BuildData,
        responses={503: {"description": "The saved build is unavailable or invalid."}},
    )
    def build() -> fastapi.responses.JSONResponse:
        """Read the current build overview."""
        return read("build")

    @router.get(
        "/api/build/spec",
        response_model=data.SpecData,
        responses={503: {"description": "The saved Spec is unavailable or invalid."}},
    )
    def spec() -> fastapi.responses.JSONResponse:
        """Read Spec catalogs and feature lineage."""
        return read("spec")

    @router.get(
        "/api/build/plan",
        response_model=data.PlanData,
        responses={503: {"description": "The saved plan is unavailable or invalid."}},
    )
    def plan() -> fastapi.responses.JSONResponse:
        """Read the execution plan, stages, and lineage."""
        return read("plan")

    @router.get(
        "/api/build/code",
        response_model=data.CodeData,
        responses={503: {"description": "The saved inspection is unavailable or invalid."}},
    )
    def code() -> fastapi.responses.JSONResponse:
        """Read saved function inspection metadata."""
        return read("code")

    @router.get(
        "/api/build/runtime",
        response_model=data.RuntimeData,
        responses={503: {"description": "The saved runtime definition is unavailable."}},
    )
    def runtime() -> fastapi.responses.JSONResponse:
        """Read the bundled runtime definition."""
        return read("runtime")

    return router
