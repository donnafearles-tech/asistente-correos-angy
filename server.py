from contextlib import AsyncExitStack, asynccontextmanager
import hmac
import json
import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from google.adk.a2a.utils.agent_to_a2a import to_a2a
from google.adk.cli.fast_api import get_fast_api_app

from .a2a_agent import a2a_agent, build_agent_card, build_agent_card_dict

AGENTS_DIR = str(Path(__file__).resolve().parent.parent)
PUBLIC_A2A_CARD_PATHS = frozenset({
    "/.well-known/agent-card.json",
    "/.well-known/agent.json",
    "/a2a/.well-known/agent-card.json",
    "/a2a/.well-known/agent.json",
})


def validate_a2a_bearer(
    auth_header: str | None,
    expected_token: str | None,
) -> tuple[bool, int, str]:
    """Valida el header Authorization Bearer contra el token esperado (fail-closed)."""
    token_esperado = (expected_token or "").strip()
    if not token_esperado:
        return False, 503, "A2A_AUTH_TOKEN no está configurado en el servidor."

    if not auth_header:
        return False, 401, "Falta el header Authorization."

    parts = auth_header.strip().split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
        return False, 401, "Formato de Authorization inválido. Usa 'Bearer <token>'."

    provided_token = parts[1].strip()
    if not hmac.compare_digest(provided_token, token_esperado):
        return False, 401, "Bearer token inválido."

    return True, 200, ""


class A2AAuthAndPathMiddleware:
    """
    Middleware ASGI que protege exclusivamente las rutas `/a2a` con Bearer token
    y normaliza `POST /a2a` -> `/a2a/` para evitar redirecciones 307 en JSON-RPC.
    Deja intactas todas las rutas de `adk web` y `/.well-known/agent-card.json`.
    """

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        method = (scope.get("method") or "GET").upper()
        is_a2a_path = path == "/a2a" or path.startswith("/a2a/")

        if not is_a2a_path or path in PUBLIC_A2A_CARD_PATHS or method == "OPTIONS":
            await self.app(scope, receive, send)
            return

        auth_header: str | None = None
        for key, value in scope.get("headers", []):
            if key.lower() == b"authorization":
                auth_header = value.decode("latin-1")
                break

        expected_token = os.environ.get("A2A_AUTH_TOKEN", "")
        ok, status_code, error_msg = validate_a2a_bearer(auth_header, expected_token)
        if not ok:
            body = json.dumps({"error": error_msg}, ensure_ascii=False).encode("utf-8")
            headers = [
                (b"content-type", b"application/json; charset=utf-8"),
                (b"content-length", str(len(body)).encode("ascii")),
            ]
            if status_code == 401:
                headers.append((b"www-authenticate", b"Bearer"))
            await send({
                "type": "http.response.start",
                "status": status_code,
                "headers": headers,
            })
            await send({
                "type": "http.response.body",
                "body": body,
            })
            return

        if path == "/a2a":
            scope = dict(scope)
            scope["path"] = "/a2a/"
            if "raw_path" in scope:
                scope["raw_path"] = b"/a2a/"

        await self.app(scope, receive, send)


def create_app() -> FastAPI:
    """Construye la aplicación FastAPI unificada con `adk web` y el servidor A2A."""
    app = get_fast_api_app(
        agents_dir=AGENTS_DIR,
        web=True,
        allow_origins=["*"],
    )

    agent_card = build_agent_card()
    agent_card_payload = build_agent_card_dict()
    a2a_app = to_a2a(a2a_agent, agent_card=agent_card)

    base_lifespan = getattr(getattr(app, "router", None), "lifespan_context", None)
    a2a_lifespan = getattr(getattr(a2a_app, "router", None), "lifespan_context", None)

    @asynccontextmanager
    async def combined_lifespan(main_app: FastAPI):
        async with AsyncExitStack() as stack:
            if base_lifespan is not None:
                await stack.enter_async_context(base_lifespan(main_app))
            if a2a_lifespan is not None:
                await stack.enter_async_context(a2a_lifespan(a2a_app))
            yield

    app.router.lifespan_context = combined_lifespan

    @app.get("/.well-known/agent-card.json", include_in_schema=False)
    @app.get("/.well-known/agent.json", include_in_schema=False)
    async def get_public_agent_card() -> JSONResponse:
        return JSONResponse(content=agent_card_payload)

    app.mount("/a2a", a2a_app)
    app.add_middleware(A2AAuthAndPathMiddleware)
    return app


app = create_app()
