# -*- coding: utf-8 -*-
"""
Estado de runtime, carga de datasets e serialização segura para os routers FastAPI.
"""
from __future__ import annotations

import datetime
import math
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from src.services.analytics import calculate_portfolio_holdings
from src.services.data_loader import get_budget_data, get_orders_data
from src.utils.logger import get_logger
from src.utils.security import redact_secrets

logger = get_logger("services", "api_dependencies")

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
WEB_DIR = ROOT_DIR / "web"
VERSION_FILE = ROOT_DIR / "VERSION"

_STATE_LOCK = threading.RLock()
_RUNTIME_STATE: Dict[str, Any] = {
    "use_mock": False,
}


def read_app_version() -> str:
    """Lê a versão atual da aplicação a partir do arquivo VERSION na raiz."""
    if VERSION_FILE.is_file():
        return VERSION_FILE.read_text(encoding="utf-8").strip() or "dev"
    return "dev"


def get_use_mock() -> bool:
    """Retorna se o painel está operando em Modo Demonstração (dados simulados)."""
    with _STATE_LOCK:
        return bool(_RUNTIME_STATE.get("use_mock", False))


def set_use_mock(enabled: bool) -> bool:
    """Alterna entre Modo Demonstração (True) e Dados Reais Google Sheets/SQLite (False)."""
    with _STATE_LOCK:
        _RUNTIME_STATE["use_mock"] = bool(enabled)
        return _RUNTIME_STATE["use_mock"]


def resolve_use_mock(override: Optional[bool] = None) -> bool:
    """Resolve o modo efetivo de dados respeitando sobrescrita por query parameter."""
    if override is not None:
        return bool(override)
    return get_use_mock()


def load_datasets(use_mock_override: Optional[bool] = None) -> Dict[str, Any]:
    """
    Carrega os datasets principais (receitas, despesas, dividendos, ordens) com fallback
    automático para modo demonstração caso as planilhas reais estejam vazias ou inacessíveis.
    """
    requested_mock = resolve_use_mock(use_mock_override)
    fallback_triggered = False
    effective_mock = requested_mock

    if requested_mock:
        df_receitas, df_despesas, df_dividendos = get_budget_data(use_mock=True)
        df_orders = get_orders_data(use_mock=True)
    else:
        try:
            df_receitas, df_despesas, df_dividendos = get_budget_data(use_mock=False)
            df_orders = get_orders_data(use_mock=False)
            if df_receitas.empty and df_despesas.empty and df_orders.empty:
                logger.info("API: Nenhuma planilha carregada; usando modo demonstração como fallback.")
                df_receitas, df_despesas, df_dividendos = get_budget_data(use_mock=True)
                df_orders = get_orders_data(use_mock=True)
                effective_mock = True
                fallback_triggered = True
        except Exception as exc:
            logger.warning(f"API: Erro ao conectar planilhas reais ({redact_secrets(exc)}); fallback para mock.")
            df_receitas, df_despesas, df_dividendos = get_budget_data(use_mock=True)
            df_orders = get_orders_data(use_mock=True)
            effective_mock = True
            fallback_triggered = True

    return {
        "df_receitas": df_receitas if df_receitas is not None else pd.DataFrame(),
        "df_despesas": df_despesas if df_despesas is not None else pd.DataFrame(),
        "df_dividendos": df_dividendos if df_dividendos is not None else pd.DataFrame(),
        "df_orders": df_orders if df_orders is not None else pd.DataFrame(),
        "effective_use_mock": effective_mock,
        "fallback_triggered": fallback_triggered,
    }


def load_holdings(df_orders: pd.DataFrame) -> pd.DataFrame:
    """Calcula posições consolidadas da carteira a partir do histórico de ordens."""
    if df_orders is None or df_orders.empty:
        return pd.DataFrame()
    try:
        return calculate_portfolio_holdings(df_orders)
    except Exception as exc:
        logger.error(f"API: Erro ao calcular holdings da carteira: {redact_secrets(exc)}")
        return pd.DataFrame()


def sanitize_json_value(val: Any) -> Any:
    """Converte tipos pandas/numpy/datetime/NaN para tipos nativos JSON-safe."""
    if val is None:
        return None
    if isinstance(val, (bool, np.bool_)):
        return bool(val)
    if isinstance(val, (int, np.integer)):
        return int(val)
    if isinstance(val, (float, np.floating)):
        fval = float(val)
        return None if (math.isnan(fval) or math.isinf(fval)) else round(fval, 6)
    if isinstance(val, pd.Timestamp):
        if pd.isna(val):
            return None
        return val.strftime("%Y-%m-%d")
    if isinstance(val, (datetime.datetime, datetime.date)):
        return val.strftime("%Y-%m-%d")
    try:
        if pd.isna(val):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(val, dict):
        return {str(k): sanitize_json_value(v) for k, v in val.items()}
    if isinstance(val, (list, tuple)):
        return [sanitize_json_value(v) for v in val]
    return val


def df_to_records(df: Optional[pd.DataFrame]) -> List[Dict[str, Any]]:
    """Converte um DataFrame em lista de dicionários 100% serializáveis em JSON."""
    if df is None or df.empty:
        return []
    records = df.to_dict(orient="records")
    return [{str(k): sanitize_json_value(v) for k, v in row.items()} for row in records]
