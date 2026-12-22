# -*- coding: utf-8 -*-
"""
Router da aba 🔍 Análise Fundamentalista & Demonstrativos (Ações BR/EUA e FIIs).
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query

from src.api.auth import require_auth
from src.api.dependencies import df_to_records, load_datasets, load_holdings, sanitize_json_value
from src.database import db_manager
from src.services.analytics import is_valid_yfinance_ticker
from src.services.data_loader import TERMOS_CONTABEIS
from src.services.fundamental_analysis import (
    calculate_fundamental_ratios,
    generate_fundamental_diagnosis,
)
from src.utils.security import validate_ticker_symbol

router = APIRouter(prefix="/api/fundamentalista", tags=["fundamentalista"], dependencies=[Depends(require_auth)])


def _format_period_label(col_date: Any, periodo_key: str) -> str:
    try:
        yr, mo, _ = str(col_date).split("-")
        return yr if periodo_key == "anual" else f"{mo}/{yr[2:]}"
    except Exception:
        return str(col_date)


def _serialize_statement(df_stmt: pd.DataFrame, periodo_key: str) -> Dict[str, Any]:
    if df_stmt is None or df_stmt.empty:
        return {"periods": [], "rows": []}
    periods_raw = list(df_stmt.columns)
    periods_lbl = [_format_period_label(c, periodo_key) for c in periods_raw]
    rows: List[Dict[str, Any]] = []
    for account_name, row_series in df_stmt.iterrows():
        raw_name = str(account_name)
        pt_name = TERMOS_CONTABEIS.get(raw_name, raw_name)
        entry: Dict[str, Any] = {"conta": pt_name, "conta_orig": raw_name}
        for raw_col, lbl in zip(periods_raw, periods_lbl):
            entry[lbl] = sanitize_json_value(row_series[raw_col])
        rows.append(entry)
    return {"periods": periods_lbl, "rows": rows}


@router.get("/tickers")
def api_fundamentalista_tickers(use_mock: Optional[bool] = Query(default=None)) -> Dict[str, Any]:
    """Lista ativos elegíveis da carteira para análise fundamentalista ou de proventos (FIIs)."""
    datasets = load_datasets(use_mock)
    df_holdings = load_holdings(datasets["df_orders"])

    if df_holdings.empty:
        return {"effective_use_mock": datasets["effective_use_mock"], "tickers": []}

    items: List[Dict[str, Any]] = []
    for ticker in sorted(df_holdings["ticker"].dropna().astype(str).unique().tolist()):
        row = df_holdings[df_holdings["ticker"] == ticker].iloc[0]
        tipo = str(row.get("tipo", "Ações"))
        if not is_valid_yfinance_ticker(ticker, tipo):
            continue
        is_fii = (tipo == "FIIs") or ("FII" in ticker.upper())
        items.append(
            {
                "ticker": ticker,
                "tipo": tipo,
                "moeda": str(row.get("moeda", "BRL")),
                "quantidade": sanitize_json_value(row.get("quantidade", 0)),
                "is_fii": is_fii,
            }
        )

    return {"effective_use_mock": datasets["effective_use_mock"], "tickers": items}


@router.get("/asset/{ticker}")
def api_fundamentalista_asset(
    ticker: str,
    periodo: str = Query(default="anual", description="'anual' ou 'trimestral'."),
    use_mock: Optional[bool] = Query(default=None),
) -> Dict[str, Any]:
    """Retorna diagnóstico contábil, matriz histórica de indicadores e demonstrativos (ou proventos para FIIs)."""
    try:
        clean_ticker = validate_ticker_symbol(ticker)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    periodo_key = "trimestral" if str(periodo).strip().lower().startswith("trim") else "anual"
    datasets = load_datasets(use_mock)
    df_holdings = load_holdings(datasets["df_orders"])
    df_dividendos = datasets["df_dividendos"]

    tipo = "Ações"
    moeda = "BRL"
    quantidade = 0.0
    if not df_holdings.empty:
        match = df_holdings[df_holdings["ticker"].astype(str).str.upper() == clean_ticker]
        if not match.empty:
            tipo = str(match.iloc[0].get("tipo", "Ações"))
            moeda = str(match.iloc[0].get("moeda", "BRL"))
            quantidade = float(match.iloc[0].get("quantidade", 0.0))

    is_fii = (tipo == "FIIs") or ("FII" in clean_ticker.upper())

    if is_fii:
        prov_rows = []
        total_prov = 0.0
        if not df_dividendos.empty:
            col_ativo = "Ativo" if "Ativo" in df_dividendos.columns else "Nome"
            if col_ativo in df_dividendos.columns:
                df_p = df_dividendos[df_dividendos[col_ativo].astype(str).str.upper() == clean_ticker].copy()
                if not df_p.empty:
                    total_prov = float(df_p["Valor"].sum()) if "Valor" in df_p.columns else 0.0
                    if "Recebido em" in df_p.columns:
                        df_p = df_p.sort_values("Recebido em", ascending=False)
                    prov_rows = df_to_records(df_p[["Recebido em", "Valor"]] if {"Recebido em", "Valor"}.issubset(df_p.columns) else df_p)

        return {
            "effective_use_mock": datasets["effective_use_mock"],
            "ticker": clean_ticker,
            "tipo": tipo,
            "moeda": moeda,
            "is_fii": True,
            "quantidade": quantidade,
            "total_proventos": round(total_prov, 2),
            "proventos_history": prov_rows,
        }

    df_b = db_manager.get_fundamental_data(clean_ticker, "balanco", periodo_key)
    df_d = db_manager.get_fundamental_data(clean_ticker, "dre", periodo_key)
    df_f = db_manager.get_fundamental_data(clean_ticker, "fluxo", periodo_key)

    has_data = not (df_b.empty and df_d.empty and df_f.empty)
    diagnostics: List[Dict[str, Any]] = []
    ratios_payload: Dict[str, Any] = {"periods": [], "metrics": {}}

    if not df_b.empty or not df_d.empty:
        df_ratios = calculate_fundamental_ratios(df_b, df_d, df_f)
        diagnostics = generate_fundamental_diagnosis(df_ratios, df_d)
        if not df_ratios.empty:
            periods_raw = list(df_ratios.columns)
            periods_lbl = [_format_period_label(c, periodo_key) for c in periods_raw]
            metrics_dict: Dict[str, List[Any]] = {}
            for metric_name, row_series in df_ratios.iterrows():
                metrics_dict[str(metric_name)] = [sanitize_json_value(row_series[c]) for c in periods_raw]
            ratios_payload = {"periods": periods_lbl, "metrics": metrics_dict}

    return {
        "effective_use_mock": datasets["effective_use_mock"],
        "ticker": clean_ticker,
        "tipo": tipo,
        "moeda": moeda,
        "periodo": periodo_key,
        "is_fii": False,
        "has_data": has_data,
        "diagnostics": sanitize_json_value(diagnostics),
        "ratios": ratios_payload,
        "statements": {
            "balanco": _serialize_statement(df_b, periodo_key),
            "dre": _serialize_statement(df_d, periodo_key),
            "fluxo": _serialize_statement(df_f, periodo_key),
        },
    }
