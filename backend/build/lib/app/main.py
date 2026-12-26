from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import sessionmaker

from app.middleware import SameOriginMiddleware
from app.routers import auth, databases, deploy_keys, health, projects
from app.settings import Settings, get_settings


def create_app(settings: Settings | None = None, engine: Engine | None = None) -> FastAPI:
    app_settings = settings or get_settings()
    app_engine = engine or create_engine(app_settings.sqlalchemy_url, pool_pre_ping=True)
    session_factory = sessionmaker(bind=app_engine, expire_on_commit=False)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        yield
        app.state.engine.dispose()

    app = FastAPI(
        title="OManager API",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
    )
    app.state.settings = app_settings
    app.state.engine = app_engine
    app.state.session_factory = session_factory

    @app.exception_handler(RequestValidationError)
    async def validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
        errors = [{"loc": error["loc"], "msg": error["msg"], "type": error["type"]} for error in exc.errors()]
        return JSONResponse(status_code=422, content={"detail": errors})

    app.add_middleware(
        SameOriginMiddleware,
        allowed_origin=app_settings.normalized_public_origin,
    )
    app.include_router(auth.router)
    app.include_router(health.router)
    app.include_router(projects.router)
    app.include_router(databases.router)
    app.include_router(deploy_keys.router)
    return app


app = create_app()
