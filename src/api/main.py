# -*- coding: utf-8 -*-
"""
Aplicação principal FastAPI — Paulo Investimentos Pessoais (API REST/SSE + PWA Offline).

Serve a API em `/api/*` e a interface web SPA/PWA 100% offline em `/`.
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any, Dict

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from src.api.auth import (
    clear_session_cookies,
    ensure_csrf_cookie,
    get_auth_service,
    get_security_headers,
    is_request_authenticated,
    set_session_cookies,
)
from src.api.dependencies import WEB_DIR, read_app_version
from src.api.routers.cartao_credito import router as cartao_router
from src.api.routers.configuracoes import router as configuracoes_router
from src.api.routers.consultoria_ia import router as consultoria_ia_router
from src.api.routers.desempenho import router as desempenho_router
from src.api.routers.editor_planilhas import router as editor_planilhas_router
from src.api.routers.extratos import router as extratos_router
from src.api.routers.fundamentalista import router as fundamentalista_router
from src.api.routers.importar_gastos import router as importar_gastos_router
from src.api.routers.mural_financeiro import router as mural_router
from src.api.routers.tasks import router as tasks_router
from src.api.routers.visao_geral import router as visao_geral_router
from src.database import db_manager
from src.utils.logger import get_logger
from src.utils.security import (
    is_auth_required,
    validate_host_header,
    validate_runtime_security_config,
)

load_dotenv()

logger = get_logger("app", "api_main")


class LoginPayload(BaseModel):
    password: str


def create_app(init_database: bool = True) -> FastAPI:
    """Factory da aplicação FastAPI (permite testes isolados sem efeitos colaterais globais)."""

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if init_database:
            try:
                db_manager.init_db()
            except Exception as exc:
                logger.error(f"Erro ao inicializar SQLite no startup FastAPI: {exc}")
        logger.info(f"🚀 API FastAPI Paulo Investimentos v{read_app_version()} inicializada.")
        yield

    application = FastAPI(
        title="Paulo - Finanças & Investimentos",
        version=read_app_version(),
        docs_url="/api/docs",
        redoc_url=None,
        lifespan=lifespan,
    )

    # Compressão GZip global para JSON, HTML, CSS e JS (exclui automaticamente SSE e binários já comprimidos)
    application.add_middleware(GZipMiddleware, minimum_size=500, compresslevel=6)

    @application.middleware("http")
    async def security_middleware(request: Request, call_next):
        host_header = request.headers.get("host", "")
        if host_header and not validate_host_header(host_header):
            logger.warning(f"Host Header não autorizado bloqueado pela API: {host_header}")
            resp = JSONResponse(
                status_code=403,
                content={"detail": "403 Forbidden: Host não autorizado."},
            )
            for h_name, h_val in get_security_headers().items():
                resp.headers.setdefault(h_name, h_val)
            return resp

        response = await call_next(request)
        for h_name, h_val in get_security_headers().items():
            response.headers.setdefault(h_name, h_val)
        return response

    # ------------------------------------------------------------------
    # Endpoints de Saúde e Autenticação Fail-Closed
    # ------------------------------------------------------------------
    @application.get("/api/health")
    def api_health() -> Dict[str, Any]:
        return {
            "status": "ok",
            "version": read_app_version(),
            "auth_required": is_auth_required(),
            "engine": "fastapi",
        }

    @application.get("/api/auth/status")
    def api_auth_status(request: Request, response: Response) -> Dict[str, Any]:
        auth_req = is_auth_required()
        config_ok, config_err = validate_runtime_security_config()
        authenticated = is_request_authenticated(request)
        csrf_token = ""
        if authenticated and config_ok:
            csrf_token = ensure_csrf_cookie(response, request)

        return {
            "auth_required": auth_req,
            "authenticated": authenticated,
            "config_ok": config_ok,
            "config_error": config_err if not config_ok else "",
            "version": read_app_version(),
            "csrf_token": csrf_token,
        }

    @application.post("/api/auth/login")
    def api_auth_login(payload: LoginPayload, request: Request, response: Response) -> Dict[str, Any]:
        if not is_auth_required():
            csrf_token = ensure_csrf_cookie(response, request)
            return {"authenticated": True, "auth_required": False, "csrf_token": csrf_token}

        config_ok, config_err = validate_runtime_security_config()
        if not config_ok:
            logger.critical(f"Login bloqueado (Fail-Closed): {config_err}")
            raise HTTPException(status_code=503, detail=config_err)

        client_ip = request.client.host if request.client else "webui"
        auth_svc = get_auth_service()
        status_code, msg = auth_svc.verify_credentials(payload.password, client_key=client_ip)
        if status_code != 200:
            logger.warning(f"Tentativa de login API rejeitada ({status_code}) para {client_ip}.")
            raise HTTPException(status_code=status_code, detail=msg)

        session_token = auth_svc.create_session_token(ttl_seconds=28800)
        csrf_token = set_session_cookies(response, request, session_token)
        logger.info(f"Autenticação API/PWA realizada com sucesso para {client_ip}.")
        return {
            "authenticated": True,
            "auth_required": True,
            "csrf_token": csrf_token,
            "message": msg,
        }

    @application.post("/api/auth/logout")
    def api_auth_logout(response: Response) -> Dict[str, Any]:
        clear_session_cookies(response)
        logger.info("Sessão encerrada pelo usuário.")
        return {"authenticated": False, "message": "Sessão encerrada com sucesso."}

    # ------------------------------------------------------------------
    # Routers Modulares da API
    # ------------------------------------------------------------------
    application.include_router(tasks_router)
    application.include_router(configuracoes_router)
    application.include_router(visao_geral_router)
    application.include_router(mural_router)
    application.include_router(cartao_router)
    application.include_router(extratos_router)
    application.include_router(desempenho_router)
    application.include_router(fundamentalista_router)
    application.include_router(consultoria_ia_router)
    application.include_router(importar_gastos_router)
    application.include_router(editor_planilhas_router)

    # ------------------------------------------------------------------
    # Assets Estáticos e Shell PWA Offline (Zero CDN)
    # ------------------------------------------------------------------
    css_dir = WEB_DIR / "css"
    js_dir = WEB_DIR / "js"
    vendor_dir = WEB_DIR / "vendor"

    if css_dir.is_dir():
        application.mount("/css", StaticFiles(directory=str(css_dir)), name="css")
    if js_dir.is_dir():
        application.mount("/js", StaticFiles(directory=str(js_dir)), name="js")
    if vendor_dir.is_dir():
        application.mount("/vendor", StaticFiles(directory=str(vendor_dir)), name="vendor")

    @application.get("/manifest.webmanifest", include_in_schema=False)
    def serve_manifest():
        path = WEB_DIR / "manifest.webmanifest"
        if not path.is_file():
            raise HTTPException(status_code=404, detail="manifest.webmanifest não encontrado.")
        return FileResponse(path, media_type="application/manifest+json")

    @application.get("/icon.svg", include_in_schema=False)
    def serve_icon():
        path = WEB_DIR / "icon.svg"
        if not path.is_file():
            raise HTTPException(status_code=404, detail="icon.svg não encontrado.")
        return FileResponse(path, media_type="image/svg+xml")

    @application.get("/sw.js", include_in_schema=False)
    def serve_sw():
        path = WEB_DIR / "sw.js"
        if not path.is_file():
            raise HTTPException(status_code=404, detail="sw.js não encontrado.")
        return FileResponse(
            path,
            media_type="application/javascript",
            headers={"Cache-Control": "no-cache, no-store, must-revalidate"},
        )

    @application.get("/", include_in_schema=False)
    def serve_index():
        path = WEB_DIR / "index.html"
        if not path.is_file():
            raise HTTPException(status_code=404, detail="Interface web ainda não disponível.")
        return FileResponse(
            path,
            media_type="text/html; charset=utf-8",
            headers={"Cache-Control": "no-cache"},
        )

    return application


app = create_app()
