"""FastAPI routes for saved test reports and cases."""

import datetime
import pathlib

import fastapi
import fastapi.responses

from uptimely.test import store as test_store


def create_router(project_root: pathlib.Path) -> fastapi.APIRouter:
    """Create test routes for a project.

    Args:
        project_root: Project directory containing the test artifacts.

    Returns:
        Router bound to the project.
    """
    router = fastapi.APIRouter()

    @router.get("/api/test", include_in_schema=False)
    def test_data() -> fastapi.responses.Response:
        try:
            report = test_store.TestStore(project_root).read_report()
        except FileNotFoundError as error:
            raise fastapi.HTTPException(
                status_code=404, detail="No saved test report. Run 'uptimely test' first."
            ) from error
        except (OSError, UnicodeDecodeError, ValueError, TypeError) as error:
            raise fastapi.HTTPException(
                status_code=503, detail=f"Saved test report could not be read: {error}"
            ) from error
        return fastapi.responses.Response(
            test_store.TestStore.report_json(report),
            media_type="application/json",
            headers={"Cache-Control": "no-store"},
        )

    @router.get("/api/test/cases/{profile}", include_in_schema=False)
    def test_cases(profile: str, started_at: datetime.datetime) -> fastapi.responses.Response:
        tests = test_store.TestStore(project_root)
        try:
            report = tests.read_report()
            if report.started_at != started_at or report.version < 4:
                raise fastapi.HTTPException(status_code=409, detail="The latest test changed.")
            cases = tests.read_cases(report, profile)
            if tests.read_report().started_at != started_at:
                raise fastapi.HTTPException(status_code=409, detail="The latest test changed.")
        except KeyError as error:
            raise fastapi.HTTPException(status_code=404, detail=str(error)) from error
        except (OSError, UnicodeDecodeError, ValueError, TypeError) as error:
            raise fastapi.HTTPException(
                status_code=503, detail=f"Saved test cases could not be read: {error}"
            ) from error
        return fastapi.responses.Response(
            test_store.CASE_ARTIFACTS.dump_json(cases, by_alias=True),
            media_type="application/json",
            headers={"Cache-Control": "no-store"},
        )

    return router
