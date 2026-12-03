"""
The whole app from one process: the API plus the built frontend.

The hosted service runs the frontend as a static site and the API as a
separate service on another address; the self-host compose file puts nginx in
front of both. A small deployment on a platform that runs one container wants
neither: this serves the frontend's build output and the API from the same
address, so there is one service, one URL and no cross-origin configuration.

Run with:  uvicorn talleyrand.site:create_app --factory
FRONTEND_DIST must name the directory holding the frontend build (the one with
index.html), built with VITE_BACKEND_SAME_ORIGIN=true so it calls the API on
its own origin. The repository's root Dockerfile does both.
"""

from pathlib import Path

from starlette.applications import Starlette
from starlette.exceptions import HTTPException
from starlette.middleware import Middleware
from starlette.middleware.gzip import GZipMiddleware
from starlette.responses import Response
from starlette.routing import Mount
from starlette.staticfiles import StaticFiles
from starlette.types import ASGIApp, Receive, Scope, Send

# The frontend calls the API under this prefix (the API's own root_path).
API_PREFIX = "/backend"
# Vite's output directory for content-hashed files: a name there never changes
# meaning, so browsers may keep it forever.
HASHED_ASSETS = "assets"


class FrontendFiles(StaticFiles):
    """
    The frontend build, served as a single-page app.

    Any path that is not a file gets index.html, because routes like
    /research/<id> and /shared/<id> exist only in the browser's router. The
    exception is the hashed assets directory: a missing file there is an old
    build's script, and answering it with HTML would break the page in a way
    that is far harder to read than a 404.
    """

    async def get_response(self, path: str, scope: Scope) -> Response:
        try:
            response = await super().get_response(path, scope)
        except HTTPException as exc:
            if exc.status_code != 404 or Path(path).parts[:1] == (HASHED_ASSETS,):
                raise
            response = await super().get_response("index.html", scope)
            # The entry page names the current build's assets; a cached copy
            # would keep loading an old build after a deploy.
            response.headers["Cache-Control"] = "no-cache"
            return response

        if Path(path).parts[:1] == (HASHED_ASSETS,):
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        elif Path(path).name == "index.html":
            response.headers["Cache-Control"] = "no-cache"
        return response


class Site:
    """Send API paths to the API and everything else to the frontend files."""

    def __init__(self, api: ASGIApp, frontend: ASGIApp) -> None:
        self.api = api
        self.frontend = frontend

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        # Startup and shutdown belong to the API (database, generation jobs),
        # as does every WebSocket: the frontend has none.
        if scope["type"] != "http":
            await self.api(scope, receive, send)
            return
        path: str = scope["path"]
        if path == API_PREFIX or path.startswith(API_PREFIX + "/"):
            await self.api(scope, receive, send)
        else:
            await self.frontend(scope, receive, send)


def create_site(api: ASGIApp, frontend_dist: str | Path) -> Site:
    dist = Path(frontend_dist)
    if not (dist / "index.html").is_file():
        raise RuntimeError(
            f"FRONTEND_DIST={str(frontend_dist)!r} does not hold a frontend build (no index.html). "
            "Build the frontend with `pnpm build` and point FRONTEND_DIST at its dist directory."
        )
    frontend = Starlette(
        routes=[Mount("/", app=FrontendFiles(directory=dist))],
        # Compress the frontend only: the API streams answers and must not be buffered.
        middleware=[Middleware(GZipMiddleware, minimum_size=1024)],
    )
    return Site(api, frontend)


def create_app() -> Site:
    """The deployed app. Imports the API here so tests can build a Site without one."""
    from talleyrand.core.config import settings
    from talleyrand.main import app as api

    return create_site(api, settings.frontend_dist)
