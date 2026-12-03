import uvicorn
from ag_ui_strands import add_strands_fastapi_endpoint
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend import store
from backend.agent import build_agui_agent
from backend.api import router
from backend.settings import Settings, get_settings


def create_app(settings: Settings) -> FastAPI:
    store.init_db(settings.app_db)
    app = FastAPI(title="Self-service dashboard")
    app.state.settings = settings
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router)
    add_strands_fastapi_endpoint(app, build_agui_agent(settings), "/agent")
    return app


def create_app_from_env() -> FastAPI:
    return create_app(get_settings())


def run() -> None:
    uvicorn.run("backend.main:create_app_from_env", factory=True, host="127.0.0.1", port=8000)
