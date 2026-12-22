# -*- coding: utf-8 -*-
"""
Router da aba 🤖 Consultoria Estratégica com Inteligência Artificial (Google Gemini).
"""
from __future__ import annotations

import datetime
import os
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Query

from src.api.auth import require_auth
from src.api.dependencies import load_datasets, load_holdings
from src.services.ai_allocator import generate_allocation_tips
from src.utils.logger import get_logger
from src.utils.security import redact_secrets

logger = get_logger("services", "api_consultoria_ia")

router = APIRouter(prefix="/api/consultoria-ia", tags=["consultoria_ia"], dependencies=[Depends(require_auth)])


@router.get("/status")
def api_consultoria_status(use_mock: Optional[bool] = Query(default=None)) -> Dict[str, Any]:
    """Retorna disponibilidade da chave Gemini e resumo da base que será analisada."""
    datasets = load_datasets(use_mock)
    df_holdings = load_holdings(datasets["df_orders"])
    return {
        "effective_use_mock": datasets["effective_use_mock"],
        "gemini_configured": bool(os.getenv("GEMINI_API_KEY", "").strip()),
        "holdings_count": int(len(df_holdings)),
        "orders_count": int(len(datasets["df_orders"])),
    }


@router.post("/analyze")
def api_consultoria_analyze(use_mock: Optional[bool] = Query(default=None)) -> Dict[str, Any]:
    """Gera parecer estratégico de alocação de carteira em Markdown via Google Gemini."""
    datasets = load_datasets(use_mock)
    df_holdings = load_holdings(datasets["df_orders"])
    try:
        report_md = generate_allocation_tips(
            df_holdings=df_holdings,
            df_receitas=datasets["df_receitas"],
            df_despesas=datasets["df_despesas"],
            df_dividendos=datasets["df_dividendos"],
            df_orders=datasets["df_orders"],
        )
        return {
            "ok": True,
            "markdown": redact_secrets(report_md),
            "generated_at": datetime.datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
        }
    except Exception as exc:
        safe_err = redact_secrets(exc)
        logger.error(f"API Consultoria IA: erro na geração de parecer: {safe_err}")
        return {
            "ok": False,
            "markdown": f"⚠️ **Erro ao gerar análise da IA:** {safe_err}",
            "generated_at": datetime.datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
        }
