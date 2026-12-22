# -*- coding: utf-8 -*-
"""
Router da aba 📈 Desempenho Histórico & Benchmarks (TWR vs CDI, IPCA, Ibovespa e S&P 500).
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

import pandas as pd
from fastapi import APIRouter, Depends, Query

from src.api.auth import require_auth
from src.api.dependencies import load_datasets, sanitize_json_value
from src.services.analytics import (
    clear_bcb_cache,
    get_bcb_status,
    get_historical_performance,
)
from src.services.async_tasks import get_task_result, set_task_result, start_background_task
from src.utils.logger import get_logger
from src.utils.security import redact_secrets

logger = get_logger("services", "api_desempenho")

router = APIRouter(prefix="/api/desempenho", tags=["desempenho"], dependencies=[Depends(require_auth)])

SERIES_MAP = [
    {"key": "carteira", "col": "Retorno Carteira Acumulado (%)", "label": "Sua Carteira", "color": "#00E676", "width": 4, "is_carteira": True},
    {"key": "cdi", "col": "CDI Acumulado (%)", "label": "CDI", "color": "#FFC107", "width": 2},
    {"key": "ipca", "col": "IPCA Acumulado (%)", "label": "IPCA (Inflação)", "color": "#FF5252", "width": 2},
    {"key": "ipca_6", "col": "IPCA + 6% Acumulado (%)", "label": "IPCA + 6%", "color": "#E91E63", "width": 2},
    {"key": "ibov", "col": "Ibovespa Acumulado (%)", "label": "Ibovespa", "color": "#00E5FF", "width": 2},
    {"key": "sp500", "col": "S&P 500 Acumulado (%)", "label": "S&P 500", "color": "#E040FB", "width": 2},
]


def _rebase_geometric(series: pd.Series) -> pd.Series:
    if series.empty:
        return series
    base_val = float(series.iloc[0])
    denom = 1.0 + (base_val / 100.0)
    if abs(denom) > 1e-6:
        return (((1.0 + (series / 100.0)) / denom) - 1.0) * 100.0
    return series - base_val


@router.get("/series")
def api_desempenho_series(
    periodo: str = Query(default="all", description="'all', '12m', '6m' ou '1m'."),
    use_mock: Optional[bool] = Query(default=None),
) -> Dict[str, Any]:
    """Retorna série temporal TWR rebased e métricas de poder de compra (Equação de Fisher)."""
    datasets = load_datasets(use_mock)
    df_orders = datasets["df_orders"]

    if df_orders.empty:
        return {
            "effective_use_mock": datasets["effective_use_mock"],
            "empty": True,
            "bcb_status": get_bcb_status(),
            "dates": [],
            "series": [],
            "summary": [],
            "real_return": {},
        }

    df_perf = get_task_result("calculo_performance")
    if df_perf is None or not isinstance(df_perf, pd.DataFrame) or df_perf.empty or use_mock is not None:
        try:
            df_perf = get_historical_performance(df_orders)
            if use_mock is None and not df_perf.empty:
                set_task_result("calculo_performance", df_perf)
        except Exception as exc:
            logger.error(f"API Desempenho: erro ao calcular TWR: {redact_secrets(exc)}")
            df_perf = pd.DataFrame()

    if df_perf.empty:
        return {
            "effective_use_mock": datasets["effective_use_mock"],
            "empty": True,
            "bcb_status": get_bcb_status(),
            "dates": [],
            "series": [],
            "summary": [],
            "real_return": {},
        }

    df_chart = df_perf.copy()
    max_date = df_chart.index.max()
    if periodo == "12m":
        df_chart = df_chart[df_chart.index >= max_date - pd.Timedelta(days=365)]
    elif periodo == "6m":
        df_chart = df_chart[df_chart.index >= max_date - pd.Timedelta(days=180)]
    elif periodo == "1m":
        df_chart = df_chart[df_chart.index >= max_date - pd.Timedelta(days=30)]

    if df_chart.empty:
        df_chart = df_perf.copy()

    dates = [pd.Timestamp(dt).strftime("%Y-%m-%d") for dt in df_chart.index]
    series_out: List[Dict[str, Any]] = []
    summary_out: List[Dict[str, Any]] = []
    last_values: Dict[str, float] = {}

    for meta in SERIES_MAP:
        col = meta["col"]
        if col not in df_chart.columns:
            continue
        rebased = _rebase_geometric(df_chart[col].astype(float))
        vals = [sanitize_json_value(round(float(v), 4)) for v in rebased.tolist()]
        last_val = float(rebased.iloc[-1])
        last_values[meta["key"]] = last_val
        series_out.append(
            {
                "key": meta["key"],
                "label": meta["label"],
                "color": meta["color"],
                "width": meta["width"],
                "is_carteira": bool(meta.get("is_carteira", False)),
                "values": vals,
            }
        )
        summary_out.append(
            {
                "key": meta["key"],
                "label": meta["label"],
                "return_pct": round(last_val, 2),
                "is_carteira": bool(meta.get("is_carteira", False)),
            }
        )

    real_return: Dict[str, Any] = {}
    if "carteira" in last_values and "ipca" in last_values:
        ret_c = last_values["carteira"]
        ipca_v = last_values["ipca"]
        ganho_real = ((1.0 + ret_c / 100.0) / (1.0 + ipca_v / 100.0) - 1.0) * 100.0
        pct_cdi = None
        if "cdi" in last_values and abs(last_values["cdi"]) > 1e-6:
            pct_cdi = round((ret_c / last_values["cdi"]) * 100.0, 1)
        real_return = {
            "retorno_carteira": round(ret_c, 2),
            "ganho_real": round(ganho_real, 2),
            "ipca_acumulado": round(ipca_v, 2),
            "pct_cdi": pct_cdi,
        }

    return {
        "effective_use_mock": datasets["effective_use_mock"],
        "empty": False,
        "periodo": periodo,
        "bcb_status": get_bcb_status(),
        "dates": dates,
        "series": series_out,
        "summary": summary_out,
        "real_return": real_return,
    }


@router.post("/refresh-bcb")
def api_desempenho_refresh_bcb() -> Dict[str, Any]:
    """Limpa cache do BCB e dispara recálculo da curva TWR em segundo plano (SSE)."""
    clear_bcb_cache()
    datasets = load_datasets()
    df_orders = datasets["df_orders"]
    started = False
    if not df_orders.empty:
        started = start_background_task(
            "calculo_performance",
            get_historical_performance,
            args=(df_orders,),
            task_label="Recálculo TWR & Séries BCB (CDI/IPCA)",
        )
    return {
        "ok": True,
        "started": started,
        "bcb_status": get_bcb_status(),
        "message": "Cache BCB limpo e recálculo de rentabilidade iniciado em segundo plano!",
    }
