# -*- coding: utf-8 -*-
"""
Autenticação WebUI/API Fail-Closed e proteção CSRF para FastAPI.

Integra-se diretamente ao módulo `src/utils/security.py` (PBKDF2, HMAC-SHA256,
rate limiting anti-brute-force, validação de Host Header e bloqueio Fail-Closed).
"""
from __future__ import annotations

import hmac
import secrets
from typing import Dict

from fastapi import HTTPException, Request, Response

from src.utils.security import (
    AuthService,
    is_auth_required,
    validate_runtime_security_config,
)

SESSION_COOKIE_NAME = "paulo_inv_session"
CSRF_COOKIE_NAME = "paulo_inv_csrf"
CSRF_HEADER_NAME = "x-csrf-token"
SESSION_TTL_SECONDS = 60 * 60 * 8  # 8 horas (paridade com o painel legado)

_AUTH_SERVICE = AuthService()
_MUTATING_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def get_auth_service() -> AuthService:
    """Retorna a instância compartilhada de AuthService (mantém rate limiting entre requisições)."""
    return _AUTH_SERVICE


def reset_auth_service() -> None:
    """Reinicia o AuthService (útil em testes automatizados isolados)."""
    global _AUTH_SERVICE
    _AUTH_SERVICE = AuthService()


def _is_secure_request(request: Request) -> bool:
    forwarded_proto = (request.headers.get("x-forwarded-proto") or "").split(",")[0].strip().lower()
    if forwarded_proto:
        return forwarded_proto == "https"
    return request.url.scheme == "https"


def set_session_cookies(response: Response, request: Request, session_token: str) -> str:
    """Define os cookies de sessão (HttpOnly) e CSRF (Double-Submit) na resposta."""
    secure_flag = _is_secure_request(request)
    csrf_token = secrets.token_hex(24)

    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=session_token,
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        secure=secure_flag,
        samesite="lax",
        path="/",
    )
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=csrf_token,
        max_age=SESSION_TTL_SECONDS,
        httponly=False,
        secure=secure_flag,
        samesite="lax",
        path="/",
    )
    return csrf_token


def ensure_csrf_cookie(response: Response, request: Request) -> str:
    """Garante a presença de um token CSRF válido nos cookies da sessão atual."""
    existing = request.cookies.get(CSRF_COOKIE_NAME, "").strip()
    if existing and len(existing) >= 32:
        return existing
    csrf_token = secrets.token_hex(24)
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=csrf_token,
        max_age=SESSION_TTL_SECONDS,
        httponly=False,
        secure=_is_secure_request(request),
        samesite="lax",
        path="/",
    )
    return csrf_token


def clear_session_cookies(response: Response) -> None:
    """Remove os cookies de sessão e CSRF ao encerrar a sessão."""
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/", samesite="lax")
    response.delete_cookie(key=CSRF_COOKIE_NAME, path="/", samesite="lax")


def _extract_bearer_token(request: Request) -> str:
    auth_header = request.headers.get("authorization") or ""
    if auth_header.startswith("Bearer "):
        return auth_header[7:].strip()
    return ""


def is_request_authenticated(request: Request) -> bool:
    """Verifica se a requisição possui sessão válida via cookie HttpOnly ou Bearer token."""
    if not is_auth_required():
        return True

    ok_cfg, _ = validate_runtime_security_config()
    if not ok_cfg:
        return False

    svc = get_auth_service()
    cookie_token = request.cookies.get(SESSION_COOKIE_NAME, "")
    if cookie_token and svc.validate_session_token(cookie_token):
        return True

    bearer = _extract_bearer_token(request)
    if bearer and svc.validate_session_token(bearer):
        return True

    return False


def require_auth(request: Request) -> None:
    """
    Dependência FastAPI para rotas protegidas:
    1. Bloqueio Fail-Closed (HTTP 503) se autenticação obrigatória estiver mal configurada.
    2. Validação de sessão via cookie HttpOnly ou Authorization Bearer (HTTP 401).
    3. Proteção Double-Submit CSRF em métodos mutáveis quando autenticado via cookie (HTTP 403).
    """
    if is_auth_required():
        ok_cfg, err_cfg = validate_runtime_security_config()
        if not ok_cfg:
            raise HTTPException(status_code=503, detail=err_cfg)

        svc = get_auth_service()
        cookie_token = request.cookies.get(SESSION_COOKIE_NAME, "")
        bearer_token = _extract_bearer_token(request)

        authed_by_cookie = bool(cookie_token and svc.validate_session_token(cookie_token))
        authed_by_bearer = bool(bearer_token and svc.validate_session_token(bearer_token))

        if not (authed_by_cookie or authed_by_bearer):
            raise HTTPException(status_code=401, detail="Autenticação obrigatória ausente ou expirada.")

        if authed_by_cookie and not authed_by_bearer and request.method.upper() in _MUTATING_METHODS:
            cookie_csrf = request.cookies.get(CSRF_COOKIE_NAME, "")
            header_csrf = request.headers.get(CSRF_HEADER_NAME, "")
            if not cookie_csrf or not header_csrf or not hmac.compare_digest(cookie_csrf, header_csrf):
                raise HTTPException(status_code=403, detail="Token CSRF inválido ou ausente.")


def get_security_headers() -> Dict[str, str]:
    """Retorna headers defensivos HTTP (CSP estrita 100% self-hosted, sem CDNs externos)."""
    return {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "strict-origin-when-cross-origin",
        "Permissions-Policy": "geolocation=(), microphone=(), payment=()",
        "Content-Security-Policy": (
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: blob:; "
            "font-src 'self' data:; "
            "connect-src 'self'; "
            "worker-src 'self'; "
            "manifest-src 'self'; "
            "object-src 'none'; "
            "base-uri 'self'; "
            "frame-ancestors 'none'; "
            "form-action 'self'"
        ),
    }
