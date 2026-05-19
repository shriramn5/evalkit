import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .adapters.storage import SQLiteStorageAdapter, StorageAdapter
from .adapters.storage.postgres_adapter import PostgresStorageAdapter
from .api import admin as admin_api
from .api import analyze as analyze_api
from .api import checks as checks_api
from .api import datasets as datasets_api
from .api import eval_playbook as eval_playbook_api  # 004 Phase F
from .api import eval_sets as eval_sets_api
from .api import insights as insights_api  # 005 Phase H
from .api import evals as evals_api
from .api import sessions as sessions_api
from .api.auth import log_auth_status, require_basic_auth
from .api.config_route import router as config_router
from .api.health import router as health_router
from .config import get_config
from .config.config_loader import ConfigError, load_config, set_config_for_testing

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("evalkit")


_storage: StorageAdapter | None = None


def get_storage() -> StorageAdapter:
    assert _storage is not None, "Storage adapter not initialized"
    return _storage


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _storage
    try:
        cfg = load_config()
    except ConfigError as e:
        log.error("Configuration failure: %s", e)
        raise
    set_config_for_testing(cfg)
    log_auth_status(cfg)

    if cfg.storage.provider == "sqlite":
        _storage = SQLiteStorageAdapter(cfg.storage.sqlite.path)
    else:
        _storage = PostgresStorageAdapter(cfg.storage.postgres.dsn)
    await _storage.initialize()
    log.info("Storage provider: %s", cfg.storage.provider)
    try:
        yield
    finally:
        if _storage is not None:
            await _storage.close()


def create_app() -> FastAPI:
    app = FastAPI(title="EvalKit", version="1.0.0", lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
        allow_credentials=True,
    )

    # Health + runtime config are open / open-minus-auth-sensitivity.
    app.include_router(health_router, prefix="/api")
    app.include_router(config_router, prefix="/api")

    # All other routers require basic auth.
    protected_deps = [Depends(require_basic_auth)]
    app.include_router(sessions_api.router, prefix="/api", dependencies=protected_deps)
    app.include_router(evals_api.router, prefix="/api", dependencies=protected_deps)
    app.include_router(eval_sets_api.router, prefix="/api", dependencies=protected_deps)
    app.include_router(analyze_api.router, prefix="/api", dependencies=protected_deps)
    app.include_router(checks_api.router, prefix="/api", dependencies=protected_deps)
    app.include_router(datasets_api.router, prefix="/api", dependencies=protected_deps)
    app.include_router(eval_playbook_api.router, prefix="/api", dependencies=protected_deps)
    app.include_router(insights_api.router, prefix="/api", dependencies=protected_deps)
    app.include_router(admin_api.router, prefix="/api", dependencies=protected_deps)

    # In production, serve the built frontend from /app/static if present.
    static_dir = Path("/app/static")
    if static_dir.exists():
        app.mount("/", StaticFiles(directory=str(static_dir), html=True), name="static")

    return app


app = create_app()


# Convenience for dependency injection in routers that need storage.
sessions_api.get_storage = get_storage  # type: ignore[assignment]
evals_api.get_storage = get_storage  # type: ignore[assignment]
eval_sets_api.get_storage = get_storage  # type: ignore[assignment]
analyze_api.get_storage = get_storage  # type: ignore[assignment]
checks_api.get_storage = get_storage  # type: ignore[assignment]
datasets_api.get_storage = get_storage  # type: ignore[assignment]
eval_playbook_api.get_storage = get_storage  # type: ignore[assignment]
insights_api.get_storage = get_storage  # type: ignore[assignment]
