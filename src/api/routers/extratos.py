# -*- coding: utf-8 -*-
"""
Router da aba 📑 Extratos e Lançamentos.

Fornece os 4 extratos (Receitas, Despesas, Dividendos e Ordens de Compra/Venda)
com opções de filtro e totalização para renderização instantânea no Tabulator.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

import pandas as pd
from fastapi import APIRouter, Depends, Query

from src.api.auth import require_auth
from src.api.dependencies import df_to_records, load_datasets

router = APIRouter(prefix="/api/extratos", tags=["extratos"], dependencies=[Depends(require_auth)])

CATEGORIAS_PROVENTOS = {
    "Dividendo BR",
    "Dividendo EUA",
    "Rendimento FII",
    "Aluguel Ações BR",
    "Aluguel Ações EUA",
    "Juros sobre Capital Próprio",
    "Rendimento Renda Fixa",
    "Frações",
}


def _calc_dias_ate(date_val: Any, verb_past: str, verb_today: str) -> str:
    if pd.isna(date_val):
        return ""
    today = pd.Timestamp.now().normalize()
    dt = pd.to_datetime(date_val, errors="coerce")
    if pd.isna(dt):
        return ""
    dt = dt.normalize()
    if dt < today:
        return verb_past
    if dt == today:
        return verb_today
    return f"Faltam {(dt - today).days} dias"


def _sorted_months_from_col(df: pd.DataFrame, col: str) -> List[str]:
    if df.empty or col not in df.columns:
        return []
    dt_s = pd.to_datetime(df[col], errors="coerce").dropna()
    return sorted(dt_s.dt.strftime("%m/%Y").unique().tolist(), key=lambda x: pd.to_datetime(x, format="%m/%Y"), reverse=True)


@router.get("/data")
def api_extratos_data(
    subtab: str = Query(default="receitas", description="'receitas', 'despesas', 'dividendos' ou 'ordens'."),
    busca: str = Query(default=""),
    categoria: str = Query(default="Todas"),
    mes_ano: str = Query(default="Todos"),
    fixo: str = Query(default="Todos"),
    essencial: str = Query(default="Todos"),
    ativo: str = Query(default="Todos"),
    operacao: str = Query(default="Todas"),
    use_mock: Optional[bool] = Query(default=None),
) -> Dict[str, Any]:
    """Retorna linhas filtradas, opções de filtro e totalizadores para a subaba de Extratos."""
    datasets = load_datasets(use_mock)
    df_receitas = datasets["df_receitas"]
    df_despesas = datasets["df_despesas"]
    df_dividendos = datasets["df_dividendos"]
    df_orders = datasets["df_orders"]

    termo = (busca or "").strip().lower()
    sub = subtab if subtab in ("receitas", "despesas", "dividendos", "ordens") else "receitas"

    if sub == "receitas":
        df_base = (
            df_receitas[~df_receitas["Categoria"].isin(CATEGORIAS_PROVENTOS)].copy()
            if not df_receitas.empty and "Categoria" in df_receitas.columns
            else df_receitas.copy()
        )
        filters = {
            "categorias": sorted(df_base["Categoria"].dropna().astype(str).unique().tolist()) if not df_base.empty and "Categoria" in df_base.columns else [],
            "meses": _sorted_months_from_col(df_base, "Recebido em"),
        }
        df_f = df_base.copy()
        if not df_f.empty:
            if termo and "Nome" in df_f.columns:
                df_f = df_f[df_f["Nome"].astype(str).str.lower().str.contains(termo, regex=False)]
            if categoria != "Todas" and "Categoria" in df_f.columns:
                df_f = df_f[df_f["Categoria"] == categoria]
            if mes_ano != "Todos" and "Recebido em" in df_f.columns:
                df_f = df_f[pd.to_datetime(df_f["Recebido em"], errors="coerce").dt.strftime("%m/%Y") == mes_ano]
            if "Recebido em" in df_f.columns:
                df_f["Dias até"] = df_f["Recebido em"].apply(lambda d: _calc_dias_ate(d, "Já creditado", "Credita hoje!"))
        total_val = float(df_f["Valor"].sum()) if not df_f.empty and "Valor" in df_f.columns else 0.0
        return {
            "effective_use_mock": datasets["effective_use_mock"],
            "subtab": sub,
            "filters": filters,
            "total_count": int(len(df_f)),
            "total_value": round(total_val, 2),
            "rows": df_to_records(df_f),
        }

    if sub == "despesas":
        df_base = df_despesas.copy()
        filters = {
            "categorias": sorted(df_base["Categoria"].dropna().astype(str).unique().tolist()) if not df_base.empty and "Categoria" in df_base.columns else [],
            "fixos": sorted(df_base["Fixo vs. Variável"].dropna().astype(str).unique().tolist()) if not df_base.empty and "Fixo vs. Variável" in df_base.columns else [],
            "essenciais": sorted(df_base["Essencial vs. Não Essencial"].dropna().astype(str).unique().tolist()) if not df_base.empty and "Essencial vs. Não Essencial" in df_base.columns else [],
            "meses": _sorted_months_from_col(df_base, "Gasto em"),
        }
        df_f = df_base.copy()
        if not df_f.empty:
            if termo and "Nome" in df_f.columns:
                df_f = df_f[df_f["Nome"].astype(str).str.lower().str.contains(termo, regex=False)]
            if categoria != "Todas" and "Categoria" in df_f.columns:
                df_f = df_f[df_f["Categoria"] == categoria]
            if fixo != "Todos" and "Fixo vs. Variável" in df_f.columns:
                df_f = df_f[df_f["Fixo vs. Variável"] == fixo]
            if essencial != "Todos" and "Essencial vs. Não Essencial" in df_f.columns:
                df_f = df_f[df_f["Essencial vs. Não Essencial"] == essencial]
            if mes_ano != "Todos" and "Gasto em" in df_f.columns:
                df_f = df_f[pd.to_datetime(df_f["Gasto em"], errors="coerce").dt.strftime("%m/%Y") == mes_ano]
            if "Gasto em" in df_f.columns:
                df_f["Dias até"] = df_f["Gasto em"].apply(lambda d: _calc_dias_ate(d, "Já debitado", "Debita hoje!"))
        total_val = float(df_f["Valor"].sum()) if not df_f.empty and "Valor" in df_f.columns else 0.0
        return {
            "effective_use_mock": datasets["effective_use_mock"],
            "subtab": sub,
            "filters": filters,
            "total_count": int(len(df_f)),
            "total_value": round(total_val, 2),
            "rows": df_to_records(df_f),
        }

    if sub == "dividendos":
        df_base = (
            df_dividendos.copy()
            if not df_dividendos.empty
            else (
                df_receitas[df_receitas["Categoria"].isin(CATEGORIAS_PROVENTOS)].copy()
                if not df_receitas.empty and "Categoria" in df_receitas.columns
                else pd.DataFrame()
            )
        )
        col_ativo = "Ativo" if "Ativo" in df_base.columns else "Nome"
        filters = {
            "ativos": sorted(df_base[col_ativo].dropna().astype(str).unique().tolist()) if not df_base.empty and col_ativo in df_base.columns else [],
            "categorias": sorted(df_base["Categoria"].dropna().astype(str).unique().tolist()) if not df_base.empty and "Categoria" in df_base.columns else [],
            "meses": _sorted_months_from_col(df_base, "Recebido em"),
        }
        df_f = df_base.copy()
        if not df_f.empty:
            if termo and col_ativo in df_f.columns:
                df_f = df_f[df_f[col_ativo].astype(str).str.lower().str.contains(termo, regex=False)]
            if ativo != "Todos" and col_ativo in df_f.columns:
                df_f = df_f[df_f[col_ativo].astype(str) == ativo]
            if categoria != "Todas" and "Categoria" in df_f.columns:
                df_f = df_f[df_f["Categoria"] == categoria]
            if mes_ano != "Todos" and "Recebido em" in df_f.columns:
                df_f = df_f[pd.to_datetime(df_f["Recebido em"], errors="coerce").dt.strftime("%m/%Y") == mes_ano]
        total_val = float(df_f["Valor"].sum()) if not df_f.empty and "Valor" in df_f.columns else 0.0
        return {
            "effective_use_mock": datasets["effective_use_mock"],
            "subtab": sub,
            "filters": filters,
            "total_count": int(len(df_f)),
            "total_value": round(total_val, 2),
            "rows": df_to_records(df_f),
        }

    # sub == "ordens"
    df_base = df_orders.copy()
    col_dt = "data envio" if "data envio" in df_base.columns else ("Data envio" if "Data envio" in df_base.columns else "")
    col_papel = "Papel" if "Papel" in df_base.columns else ("papel" if "papel" in df_base.columns else "")
    col_op = "Compra/Venda" if "Compra/Venda" in df_base.columns else ("compra_venda" if "compra_venda" in df_base.columns else "")
    col_tot = "Total líquido" if "Total líquido" in df_base.columns else ("total_liquido" if "total_liquido" in df_base.columns else "")

    filters = {
        "ativos": sorted(df_base[col_papel].dropna().astype(str).unique().tolist()) if not df_base.empty and col_papel else [],
        "operacoes": sorted(df_base[col_op].dropna().astype(str).unique().tolist()) if not df_base.empty and col_op else [],
        "meses": _sorted_months_from_col(df_base, col_dt) if col_dt else [],
    }
    df_f = df_base.copy()
    if not df_f.empty:
        if termo and col_papel:
            df_f = df_f[df_f[col_papel].astype(str).str.lower().str.contains(termo, regex=False)]
        if ativo != "Todos" and col_papel:
            df_f = df_f[df_f[col_papel].astype(str) == ativo]
        if operacao != "Todas" and col_op:
            df_f = df_f[df_f[col_op].astype(str) == operacao]
        if mes_ano != "Todos" and col_dt:
            df_f = df_f[pd.to_datetime(df_f[col_dt], errors="coerce").dt.strftime("%m/%Y") == mes_ano]
    total_val = float(df_f[col_tot].sum()) if not df_f.empty and col_tot else 0.0
    return {
        "effective_use_mock": datasets["effective_use_mock"],
        "subtab": sub,
        "filters": filters,
        "total_count": int(len(df_f)),
        "total_value": round(total_val, 2),
        "rows": df_to_records(df_f),
    }
