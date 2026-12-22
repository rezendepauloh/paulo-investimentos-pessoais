# -*- coding: utf-8 -*-
"""
Router de Configurações do Sistema, Credenciais, Sincronizações e Diagnósticos.

Mantém paridade funcional 1:1 com `src/tabs/configuracoes.py`.
"""
from __future__ import annotations

import datetime
import os
import sys
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from src.api.auth import require_auth
from src.api.dependencies import ROOT_DIR, get_use_mock, read_app_version, set_use_mock
from src.database import db_manager
from src.services.analytics import clear_bcb_cache, get_bcb_status
from src.services.cache import clear_all_caches, clear_data_caches, get_cache_stats
from src.services.data_loader import (
    get_all_budget_spreadsheets,
    sync_fundamental_data_from_yfinance,
    sync_google_sheets_to_sqlite,
)
from src.utils.logger import get_logger
from src.utils.security import redact_secrets

logger = get_logger("services", "api_configuracoes")

router = APIRouter(prefix="/api/config", tags=["configuracoes"], dependencies=[Depends(require_auth)])


class ModePayload(BaseModel):
    use_mock: bool


class GeminiKeyPayload(BaseModel):
    api_key: str = Field(..., min_length=10, max_length=256)


def _safe_is_file(path) -> bool:
    try:
        return bool(path.is_file())
    except OSError:
        return False


def _check_vendor_ready() -> bool:
    vendor_dir = ROOT_DIR / "web" / "vendor"
    required = [
        vendor_dir / "plotly" / "plotly.min.js",
        vendor_dir / "tabulator" / "tabulator.min.js",
        vendor_dir / "marked" / "marked.min.js",
        vendor_dir / "dompurify" / "purify.min.js",
        vendor_dir / "fonts" / "fonts.css",
    ]
    return all(_safe_is_file(p) and p.stat().st_size > 0 for p in required)


@router.get("/status")
def api_config_status() -> Dict[str, Any]:
    """Retorna o estado completo da tela Configurações e Diagnósticos do Sistema."""
    db_path = ROOT_DIR / "data" / "investimentos.db"
    creds_env = os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "data/credentials.json")
    creds_path = Path_resolve(creds_env)
    fallback_creds = ROOT_DIR / "credentials.json"
    creds_found = _safe_is_file(creds_path) or _safe_is_file(fallback_creds)
    db_found = _safe_is_file(db_path)

    planilhas_orcamento = get_all_budget_spreadsheets()
    anos_list = list(planilhas_orcamento.keys())
    anos_str = ", ".join(anos_list) if anos_list else "Nenhuma configurada"

    pluggy_configured = bool(
        os.getenv("PLUGGY_CLIENT_ID", "").strip() and os.getenv("PLUGGY_CLIENT_SECRET", "").strip()
    )
    gemini_configured = bool(os.getenv("GEMINI_API_KEY", "").strip())
    last_sync = db_manager.get_last_sync_time()
    vendor_ready = _check_vendor_ready()

    api_port = os.getenv("PORT", "8502")

    diagnostics: List[Dict[str, str]] = [
        {"item": "Versão da Aplicação", "value": f"v{read_app_version()} (FastAPI + PWA)"},
        {"item": "Versão do Python", "value": sys.version.split()[0]},
        {"item": "Fuso Horário Ativo", "value": os.getenv("TZ", "America/Campo_Grande")},
        {"item": "Hora do Servidor", "value": datetime.datetime.now().strftime("%d/%m/%Y %H:%M:%S")},
        {"item": "Banco SQLite Local", "value": "✅ Encontrado" if db_found else "❌ Não encontrado"},
        {"item": "Arquivo de Credenciais Google", "value": "✅ Encontrado" if creds_found else "❌ Não encontrado"},
        {"item": "Planilhas Orçamento (.env)", "value": f"✅ Anos: {anos_str}" if anos_list else "⚠️ Nenhuma configurada"},
        {"item": "Assets Offline PWA (web/vendor)", "value": "✅ Completos (Zero CDN)" if vendor_ready else "⚠️ Incompletos (execute ./00-iniciar.sh --download-libs)"},
        {"item": "Porta Ativa (.env)", "value": str(api_port)},
    ]

    return {
        "use_mock": get_use_mock(),
        "gemini_configured": gemini_configured,
        "pluggy_configured": pluggy_configured,
        "last_sync": last_sync,
        "bcb_status": get_bcb_status(),
        "vendor_ready": vendor_ready,
        "budget_years": anos_list,
        "cache_stats": get_cache_stats(),
        "diagnostics": diagnostics,
    }


def Path_resolve(raw_path: str):
    from pathlib import Path

    p = Path(raw_path)
    return p if p.is_absolute() else (ROOT_DIR / p)


@router.post("/mode")
def api_config_set_mode(payload: ModePayload) -> Dict[str, Any]:
    """Alterna entre Modo Demonstração (Mock) e Dados Reais (Google Sheets / SQLite)."""
    new_mode = set_use_mock(payload.use_mock)
    logger.info(f"Configurações API: Fonte de dados alterada para {'Mock' if new_mode else 'Google Sheets / SQLite'}")
    return {"use_mock": new_mode}


@router.post("/gemini-key")
def api_config_set_gemini_key(payload: GeminiKeyPayload) -> Dict[str, Any]:
    """Atualiza a chave GEMINI_API_KEY na sessão atual do processo sem expô-la em logs ou resposta."""
    cleaned = payload.api_key.strip()
    if len(cleaned) < 10:
        raise HTTPException(status_code=400, detail="Chave Gemini API inválida.")
    os.environ["GEMINI_API_KEY"] = cleaned
    logger.info("Configurações API: Chave Gemini API atualizada na sessão pelo usuário.")
    return {"gemini_configured": True, "message": "Chave Gemini API atualizada na sessão!"}


@router.post("/sync-sheets")
def api_config_sync_sheets() -> Dict[str, Any]:
    """Executa sincronização direta do Google Sheets para o SQLite local e invalida caches de dados."""
    try:
        sync_google_sheets_to_sqlite()
        clear_data_caches()
        updated_sync = db_manager.get_last_sync_time()
        logger.info("Configurações API: Sincronização Google Sheets concluída com sucesso.")
        return {
            "ok": True,
            "last_sync": updated_sync,
            "message": f"Sincronizado às {updated_sync}!" if updated_sync else "Sincronização concluída!",
        }
    except Exception as exc:
        safe_err = redact_secrets(exc)
        logger.error(f"Configurações API: Erro na sincronização Google Sheets: {safe_err}")
        raise HTTPException(status_code=500, detail=f"Erro na sincronização: {safe_err}")


@router.post("/sync-fundamentalista")
def api_config_sync_fundamentalista() -> Dict[str, Any]:
    """Atualiza demonstrativos e indicadores fundamentalistas via Yahoo Finance."""
    try:
        updated = bool(sync_fundamental_data_from_yfinance())
        if updated:
            logger.info("Configurações API: Dados fundamentalistas atualizados com sucesso.")
            return {"ok": True, "updated": True, "message": "Dados fundamentalistas atualizados!"}
        return {"ok": True, "updated": False, "message": "Nenhum ticker elegível ou banco vazio."}
    except Exception as exc:
        safe_err = redact_secrets(exc)
        logger.error(f"Configurações API: Erro ao atualizar demonstrativos fundamentalistas: {safe_err}")
        raise HTTPException(status_code=500, detail=f"Erro ao atualizar demonstrativos: {safe_err}")


@router.post("/clear-cache")
def api_config_clear_cache() -> Dict[str, Any]:
    """Limpa todos os caches em memória (dados, recursos e séries macroeconômicas BCB)."""
    clear_all_caches()
    clear_bcb_cache()
    logger.info("Configurações API: Todos os caches em memória foram limpos.")
    return {"ok": True, "message": "Cache em memória limpo com sucesso!"}


@router.get("/logs")
def api_config_logs(
    category: str = "all",
    level: str = "ALL",
    search: str = "",
    limit: int = 300,
) -> Dict[str, Any]:
    """Retorna logs filtrados de logs/**/*.log com redação automática de segredos."""
    from pathlib import Path
    import re
    from typing import List

    logs_dir = Path(__file__).resolve().parents[3] / "logs"
    if not logs_dir.exists():
        return {"entries": [], "categories": [], "counts": {"ERROR": 0, "WARNING": 0, "INFO": 0, "DEBUG": 0}}

    safe_limit = max(10, min(int(limit or 300), 1000))
    cat_filter = (category or "all").strip().lower()
    lvl_filter = (level or "ALL").strip().upper()
    search_low = (search or "").strip().lower()

    categories_set = set()
    entries: List[Dict[str, str]] = []
    counts = {"ERROR": 0, "WARNING": 0, "INFO": 0, "DEBUG": 0}
    lvl_re = re.compile(r"\[(ERROR|CRITICAL|WARNING|WARN|INFO|DEBUG)\]", re.IGNORECASE)

    for log_file in sorted(logs_dir.rglob("*.log")):
        try:
            rel = log_file.resolve().relative_to(logs_dir.resolve())
        except Exception:
            continue
        file_cat = rel.parts[0].lower() if len(rel.parts) > 1 else "geral"
        categories_set.add(file_cat)
        if cat_filter not in ("", "all") and file_cat != cat_filter:
            continue
        try:
            lines = log_file.read_text(encoding="utf-8", errors="replace").splitlines()
        except Exception:
            continue
        for raw_line in lines[-safe_limit:]:
            if not raw_line.strip():
                continue
            safe_line = redact_secrets(raw_line)
            m = lvl_re.search(safe_line)
            detected = m.group(1).upper() if m else "INFO"
            if detected == "CRITICAL":
                detected = "ERROR"
            elif detected == "WARN":
                detected = "WARNING"
            counts[detected] = counts.get(detected, 0) + 1
            if lvl_filter not in ("", "ALL") and detected != lvl_filter:
                continue
            if search_low and search_low not in safe_line.lower():
                continue
            entries.append(
                {
                    "category": file_cat,
                    "file": str(rel).replace("\\", "/"),
                    "level": detected,
                    "message": safe_line,
                }
            )

    entries = entries[-safe_limit:]
    return {
        "entries": entries,
        "categories": sorted(categories_set),
        "counts": counts,
        "total": len(entries),
    }
