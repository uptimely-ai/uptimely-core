"""FastAPI server for the packaged Analytics Explorer frontend."""

import logging
import pathlib

import fastapi
import fastapi.responses
import fastapi.staticfiles
import starlette.types
import uvicorn

from uptimely import explorer_frontend
from uptimely.explorer.build import api as build_api
from uptimely.explorer.export import api as export_api
from uptimely.explorer.run import api as run_api
from uptimely.explorer.test import api as test_api

logger = logging.getLogger(__name__)


class _FrontendFiles(fastapi.staticfiles.StaticFiles):
    """Require browsers to revalidate the unversioned frontend assets."""

    async def get_response(
        self, path: str, scope: starlette.types.Scope
    ) -> fastapi.responses.Response:
        response = await super().get_response(path, scope)
        response.headers["Cache-Control"] = "no-cache"
        return response


def create_app(project_root: pathlib.Path) -> fastapi.FastAPI:
    """Create an app serving packaged frontend files and the current data snapshot.

    Args:
        project_root: Project directory containing ``artifacts/build/explorer.json``.

    Returns:
        A FastAPI app serving the packaged frontend and Explorer data API.

    Raises:
        NotADirectoryError: The project root does not exist or is not a directory.
        FileNotFoundError: Packaged frontend assets are unavailable.
    """
    project_root = project_root.resolve()
    if not project_root.is_dir():
        raise NotADirectoryError(f"Project directory does not exist: {project_root}")

    static_root = explorer_frontend.static_root()

    app = fastapi.FastAPI(
        title="Uptimely Explorer API",
        description="Read the project's saved build, test, and run artifacts.",
    )
    app.include_router(build_api.create_router(project_root))
    app.include_router(test_api.create_router(project_root))
    app.include_router(run_api.create_router(project_root))
    app.include_router(export_api.create_router(project_root))
    app.mount("/", _FrontendFiles(directory=str(static_root), html=True), name="explorer")
    return app


def serve_explorer(
    project_root: pathlib.Path,
    host: str = "127.0.0.1",
    port: int = 8001,
    scope: str = "all features",
) -> None:
    """Serve the packaged Explorer frontend for local preview.

    Args:
        project_root: Project directory containing the generated snapshot.
        host: Address to bind; defaults to localhost.
        port: TCP port; defaults to 8001. Zero selects an available port.
        scope: Human-readable scope of the saved execution plan.

    Raises:
        NotADirectoryError: The project root does not exist or is not a directory.
        FileNotFoundError: Packaged frontend assets are unavailable.
        ValueError: The port is outside the valid TCP range.
        OSError: The server cannot bind to the requested address.
    """
    if not 0 <= port <= 65535:
        raise ValueError("Port must be between 0 and 65535.")

    app = create_app(project_root)
    if port:
        logger.info(
            "Serving analytics explorer from %s at http://%s:%d/ (build scope: %s; Ctrl+C to stop)",
            project_root.resolve(),
            host,
            port,
            scope,
        )
    else:
        logger.info(
            "Serving analytics explorer from %s (build scope: %s; Ctrl+C to stop)",
            project_root.resolve(),
            scope,
        )
    try:
        uvicorn.run(app, host=host, port=port)
    except KeyboardInterrupt:
        logger.info("Spec explorer server stopped.")
        return
    logger.info("Spec explorer server stopped.")
