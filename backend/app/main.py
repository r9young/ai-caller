"""Creates the FastAPI app and wires modules together."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes_calls import router as calls_router
from app.api.routes_followups import router as followups_router
from app.api.routes_listings import router as listings_router
from app.api.routes_operator import router as operator_router
from app.api.routes_session import router as session_router
from app.api.routes_sessions import router as sessions_router
from app.api.test_console import router as test_console_router
from app.api.websocket import router as ws_router
from app.config import Settings, get_settings


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    app = FastAPI(title="AI Caller Backend", version="0.1.0")
    app.state.settings = settings

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(test_console_router)
    app.include_router(listings_router)
    app.include_router(calls_router)
    app.include_router(operator_router)
    app.include_router(sessions_router)
    app.include_router(followups_router)
    app.include_router(session_router)
    app.include_router(ws_router)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    s = get_settings()
    uvicorn.run("app.main:app", host=s.host, port=s.port, reload=s.server_reload)
