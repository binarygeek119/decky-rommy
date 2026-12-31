from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from .api.routes import router as api_router
from .config import load_settings
from .downloads.manager import DownloadManager
from .featured_cache import FeaturedCache
from .bios_manager import BiosManager
from .saves_manager import SavesManager
from .ra_client import RetroAchievementsClient
from .romm_client import RommClient
from .systems.batocera_map import BatoceraMap
import os


def _config_mtime() -> float:
    for p in (os.environ.get("ROMMY_CONFIG"), "config.yaml", "config.yml"):
        if not p:
            continue
        try:
            if os.path.exists(p):
                return os.path.getmtime(p)
        except Exception:
            pass
    return 0.0


def create_app() -> FastAPI:
    settings = load_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        romm = RommClient(
            base_url=settings.romm.base_url,
            api_key=settings.romm.api_key,
            username=settings.romm.username,
            password=settings.romm.password,
            timeout=settings.romm.timeout_seconds,
        )
        bmap = BatoceraMap.load_default()
        manager = DownloadManager(settings=settings, romm=romm, bmap=bmap)
        featured_cache = FeaturedCache(settings=settings, romm=romm)
        ra = RetroAchievementsClient(
            username=settings.retroachievements.username,
            api_key=settings.retroachievements.api_key,
            base_url=settings.retroachievements.base_url,
        )
        bios = BiosManager(settings=settings)
        saves = SavesManager(settings=settings, romm=romm)
        app.state.settings = settings
        app.state.romm = romm
        app.state.batocera_map = bmap
        app.state.download_manager = manager
        app.state.featured_cache = featured_cache
        app.state.ra_client = ra
        app.state.bios_manager = bios
        app.state.saves_manager = saves
        app.state._config_mtime = _config_mtime()
        await manager.start()
        await featured_cache.init_db()
        try:
            yield
        finally:
            await manager.stop()
            await romm.close()

    app = FastAPI(title="Rommy", version="0.1.0", lifespan=lifespan)

    @app.middleware("http")
    async def reload_config_middleware(request, call_next):
        try:
            mtime = _config_mtime()
            if mtime and mtime != getattr(app.state, "_config_mtime", 0.0):
                new_settings = load_settings()
                old_romm = getattr(app.state, "romm", None)
                app.state.settings = new_settings
                app.state.romm = RommClient(
                    base_url=new_settings.romm.base_url,
                    api_key=new_settings.romm.api_key,
                    username=new_settings.romm.username,
                    password=new_settings.romm.password,
                    timeout=new_settings.romm.timeout_seconds,
                )
                app.state.featured_cache.settings = new_settings
                app.state.featured_cache.romm = app.state.romm
                app.state.download_manager.settings = new_settings
                app.state.download_manager.romm = app.state.romm
                app.state.ra_client = RetroAchievementsClient(
                    username=new_settings.retroachievements.username,
                    api_key=new_settings.retroachievements.api_key,
                    base_url=new_settings.retroachievements.base_url,
                )
                app.state.bios_manager = BiosManager(settings=new_settings)
                app.state.saves_manager = SavesManager(settings=new_settings, romm=app.state.romm)
                app.state._config_mtime = mtime
                if old_romm:
                    try:
                        await old_romm.close()
                    except Exception:
                        pass
        except Exception:
            pass
        return await call_next(request)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # API (frontend uses /api, plugins use /api/v1)
    app.include_router(api_router, prefix="/api")
    app.include_router(api_router, prefix="/api/v1")

    # Serve frontend build if present
    frontend_dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
    icons_dir = Path(__file__).resolve().parents[2] / "icons"
    if frontend_dist.exists():
        @app.get("/{full_path:path}")
        async def spa_fallback(full_path: str):
            # don't shadow api
            if full_path == "api" or full_path.startswith("api/"):
                return HTMLResponse("Not found", status_code=404)
            # serve icons
            if full_path.startswith("icons/"):
                icon_candidate = (icons_dir / full_path.removeprefix("icons/")).resolve()
                if icon_candidate.is_file() and str(icon_candidate).startswith(str(icons_dir.resolve())):
                    return FileResponse(str(icon_candidate))
            # serve real static files from dist (assets, favicon, etc.)
            candidate = (frontend_dist / full_path).resolve()
            if full_path and candidate.is_file() and str(candidate).startswith(str(frontend_dist.resolve())):
                return FileResponse(str(candidate))
            index = frontend_dist / "index.html"
            if index.exists():
                return FileResponse(str(index))
            return HTMLResponse(PLACEHOLDER_HTML)

    else:

        @app.get("/")
        async def root():
            return HTMLResponse(PLACEHOLDER_HTML)

    return app


PLACEHOLDER_HTML = """<!doctype html>
<html lang=\"en\">
<head>
  <meta charset=\"utf-8\" />
  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\" />
  <title>Rommy</title>
  <style>
    body { margin:0; font-family: Arial, sans-serif; background:#1b2838; color:#c7d5e0; display:grid; place-items:center; min-height:100vh; }
    .card { background:#16202d; border:1px solid #2a475e; padding:32px; max-width:720px; border-radius:6px; box-shadow:0 8px 30px rgba(0,0,0,.35); }
    h1 { margin:0 0 8px; color:#fff; font-weight:600; letter-spacing:0.5px; }
    p { line-height:1.6; }
    code { background:#171a21; padding:2px 6px; border-radius:4px; color:#66c0f4; }
    a { color:#66c0f4; }
  </style>
</head>
<body>
  <div class=\"card\">
    <h1>Rommy</h1>
    <p>Backend is running. The Steam-themed frontend has not been built yet.</p>
    <p>API: <code>/api/health</code> · <code>/api/platforms</code> · <code>/api/roms</code> · <code>/api/v1/...</code></p>
    <p>Next: build the frontend into <code>frontend/dist</code> and Rommy will serve it automatically.</p>
  </div>
</body>
</html>"""


app = create_app()
