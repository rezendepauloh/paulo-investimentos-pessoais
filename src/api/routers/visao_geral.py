# -*- coding: utf-8 -*-
"""
Router da aba 📊 Visão Geral e Orçamento.

Expõe métricas patrimoniais, diagnóstico de saúde financeira, alocação hierárquica,
fluxo de caixa realizado, custo de vida e evolução mensal em JSON otimizado para PWA Offline.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

import pandas as pd
from fastapi import APIRouter, Depends, Query

from src.api.auth import require_auth
from src.api.dependencies import df_to_records, load_datasets, load_holdings, sanitize_json_value
from src.database import db_manager
from src.services.async_tasks import get_task_result
from src.services.portfolio_health import (
    calculate_portfolio_health_indicators,
    generate_portfolio_health_diagnosis,
)

router = APIRouter(prefix="/api/visao-geral", tags=["visao_geral"], dependencies=[Depends(require_auth)])

MONTHS_PT = {
    1: "Janeiro",
    2: "Fevereiro",
    3: "Março",
    4: "Abril",
    5: "Maio",
    6: "Junho",
    7: "Julho",
    8: "Agosto",
    9: "Setembro",
    10: "Outubro",
    11: "Novembro",
    12: "Dezembro",
}


def _filter_realized(df_budget: pd.DataFrame, col_dias: str = "Dias até") -> pd.DataFrame:
    if df_budget is None or df_budget.empty or col_dias not in df_budget.columns:
        return df_budget if df_budget is not None else pd.DataFrame()

    def _is_realized(val: Any) -> bool:
        v_str = str(val).strip().upper()
        if "FALTAM" in v_str:
            return False
        try:
            if float(v_str.replace(",", ".")) > 0:
                return False
        except ValueError:
            pass
        return True

    return df_budget[df_budget[col_dias].apply(_is_realized)].copy()


def _group_sum(df: pd.DataFrame, group_col: str, val_col: str, default_label: str = "Outros") -> List[Dict[str, Any]]:
    if df is None or df.empty or val_col not in df.columns:
        return []
    tmp = df.copy()
    if group_col not in tmp.columns:
        tmp[group_col] = default_label
    tmp[group_col] = tmp[group_col].fillna(default_label).astype(str).str.strip().replace("", default_label)
    grouped = tmp.groupby(group_col, as_index=False)[val_col].sum().sort_values(val_col, ascending=False)
    return [
        {"label": str(r[group_col]), "value": round(float(r[val_col]), 2)}
        for _, r in grouped.iterrows()
        if float(r[val_col]) > 0
    ]


@router.get("/summary")
def api_visao_geral_summary(
    mes_ano: str = Query(default="auto", description="Competência MM/AAAA ou 'auto'."),
    classes: Optional[str] = Query(default=None, description="Classes de ativos separadas por vírgula."),
    essencial: str = Query(default="all", description="'all', 'essencial' ou 'nao_essencial'."),
    use_mock: Optional[bool] = Query(default=None),
) -> Dict[str, Any]:
    """Retorna o pacote completo da aba Visão Geral (KPIs, Saúde Patrimonial, Alocação e Fluxo de Caixa)."""
    datasets = load_datasets(use_mock)
    df_receitas = datasets["df_receitas"]
    df_despesas = datasets["df_despesas"]
    df_dividendos = datasets["df_dividendos"]
    df_orders = datasets["df_orders"]

    df_holdings = load_holdings(df_orders)

    # Opções disponíveis para filtros da sidebar
    available_classes = (
        sorted(df_holdings["tipo"].dropna().astype(str).unique().tolist())
        if not df_holdings.empty and "tipo" in df_holdings.columns
        else []
    )

    all_months = set()
    for df_ref, col_dt in ((df_receitas, "Recebido em"), (df_despesas, "Gasto em"), (df_dividendos, "Recebido em")):
        if not df_ref.empty and col_dt in df_ref.columns:
            dt_s = pd.to_datetime(df_ref[col_dt], errors="coerce").dropna()
            all_months.update(dt_s.dt.strftime("%m/%Y").tolist())
    available_months = sorted(all_months, key=lambda x: pd.to_datetime(x, format="%m/%Y"), reverse=True)

    # Filtro de classes de ativos
    selected_classes = available_classes
    if classes is not None and classes.strip():
        requested = [c.strip() for c in classes.split(",") if c.strip()]
        selected_classes = [c for c in requested if c in available_classes]

    if selected_classes and not df_holdings.empty and "tipo" in df_holdings.columns:
        df_holdings_f = df_holdings[df_holdings["tipo"].isin(selected_classes)].copy()
    else:
        df_holdings_f = df_holdings.copy()

    # Lançamentos realizados
    df_rec_real = _filter_realized(df_receitas, "Dias até")
    df_desp_real = _filter_realized(df_despesas, "Dias até")

    # Filtro de essencialidade nas despesas
    if not df_desp_real.empty and "Essencial vs. Não Essencial" in df_desp_real.columns:
        col_ess = df_desp_real["Essencial vs. Não Essencial"].fillna("").astype(str).str.lower()
        if essencial == "essencial":
            df_desp_real = df_desp_real[col_ess.str.contains("essencial") & ~col_ess.str.contains("não")].copy()
        elif essencial == "nao_essencial":
            df_desp_real = df_desp_real[col_ess.str.contains("não")].copy()

    # KPIs Patrimoniais
    total_market_val = float(df_holdings_f["valor_atual"].sum()) if not df_holdings_f.empty else 0.0
    total_invested = (
        float(df_holdings_f["total_investido"].sum())
        if not df_holdings_f.empty and "total_investido" in df_holdings_f.columns
        else 0.0
    )
    total_profit = total_market_val - total_invested
    total_return_pct = (total_profit / total_invested) * 100.0 if total_invested > 0 else 0.0

    # Competência alvo (Mês/Ano)
    target_year = pd.Timestamp.now().year
    target_month = pd.Timestamp.now().month
    if mes_ano and mes_ano != "auto" and "/" in mes_ano:
        try:
            m_part, y_part = mes_ano.split("/", 1)
            target_month, target_year = int(m_part), int(y_part)
        except ValueError:
            pass
    else:
        all_dates = []
        if not df_rec_real.empty and "Recebido em" in df_rec_real.columns:
            all_dates.extend(df_rec_real["Recebido em"].dropna().tolist())
        if not df_desp_real.empty and "Gasto em" in df_desp_real.columns:
            all_dates.extend(df_desp_real["Gasto em"].dropna().tolist())
        if all_dates:
            latest_dt = pd.to_datetime(all_dates, errors="coerce").max()
            if pd.notna(latest_dt):
                target_year, target_month = int(latest_dt.year), int(latest_dt.month)

    df_rec_mes = (
        df_rec_real[
            (pd.to_datetime(df_rec_real["Recebido em"], errors="coerce").dt.year == target_year)
            & (pd.to_datetime(df_rec_real["Recebido em"], errors="coerce").dt.month == target_month)
        ]
        if not df_rec_real.empty and "Recebido em" in df_rec_real.columns
        else pd.DataFrame()
    )
    df_desp_mes = (
        df_desp_real[
            (pd.to_datetime(df_desp_real["Gasto em"], errors="coerce").dt.year == target_year)
            & (pd.to_datetime(df_desp_real["Gasto em"], errors="coerce").dt.month == target_month)
        ]
        if not df_desp_real.empty and "Gasto em" in df_desp_real.columns
        else pd.DataFrame()
    )

    total_rec_mes = float(df_rec_mes["Valor"].sum()) if not df_rec_mes.empty else 0.0
    total_desp_mes = float(df_desp_mes["Valor"].sum()) if not df_desp_mes.empty else 0.0
    total_proventos = float(df_dividendos["Valor"].sum()) if not df_dividendos.empty else 0.0
    saving_rate = total_rec_mes - total_desp_mes
    saving_pct = (saving_rate / total_rec_mes * 100.0) if total_rec_mes > 0 else 0.0
    mes_card_label = f"Poupança ({MONTHS_PT.get(target_month, '')}/{target_year})"

    # Diagnóstico de Saúde Patrimonial
    df_perf_cached = get_task_result("calculo_performance")
    health_ind = calculate_portfolio_health_indicators(
        df_holdings=df_holdings_f,
        df_despesas=df_desp_real,
        df_receitas=df_rec_real,
        df_perf=df_perf_cached if isinstance(df_perf_cached, pd.DataFrame) else None,
    )
    diagnosticos_patr = generate_portfolio_health_diagnosis(health_ind)

    # Alocação de Recursos
    holdings_records = []
    if not df_holdings_f.empty:
        tmp_h = df_holdings_f.copy()
        tmp_h["setor_economico"] = tmp_h.get("setor_economico", pd.Series(dtype=str)).fillna("Outros").replace("", "Outros")
        tmp_h["ticker"] = tmp_h["ticker"].fillna("Outros").replace("", "Outros")
        holdings_records = df_to_records(tmp_h)

    # Fluxo de Caixa & Proventos
    total_rec_real = float(df_rec_real["Valor"].sum()) if not df_rec_real.empty else 0.0
    total_desp_real = float(df_desp_real["Valor"].sum()) if not df_desp_real.empty else 0.0

    top_divs = _group_sum(df_dividendos, "Ativo" if "Ativo" in df_dividendos.columns else "Nome", "Valor")[:12]

    # Sunburst Despesas (Conta -> Categoria)
    desp_sunburst = []
    if not df_desp_real.empty and "Valor" in df_desp_real.columns:
        tmp_ds = df_desp_real.copy()
        tmp_ds["Conta debitada"] = tmp_ds.get("Conta debitada", "Outros").fillna("Outros").astype(str).replace("", "Outros")
        tmp_ds["Categoria"] = tmp_ds.get("Categoria", "Outros").fillna("Outros").astype(str).replace("", "Outros")
        grp_ds = tmp_ds.groupby(["Conta debitada", "Categoria"], as_index=False)["Valor"].sum()
        desp_sunburst = [
            {"conta": str(r["Conta debitada"]), "categoria": str(r["Categoria"]), "valor": round(float(r["Valor"]), 2)}
            for _, r in grp_ds.iterrows()
            if float(r["Valor"]) > 0
        ]

    # Sunburst Custo de Vida (Fixo vs Variável -> Essencial -> Categoria)
    cv_sunburst = []
    if not df_desp_real.empty and "Valor" in df_desp_real.columns:
        tmp_cv = df_desp_real.copy()
        tmp_cv["Fixo vs. Variável"] = tmp_cv.get("Fixo vs. Variável", "Variável").fillna("Variável").astype(str).replace("", "Variável")
        tmp_cv["Essencial vs. Não Essencial"] = tmp_cv.get("Essencial vs. Não Essencial", "Essencial").fillna("Essencial").astype(str).replace("", "Essencial")
        tmp_cv["Categoria"] = tmp_cv.get("Categoria", "Outros").fillna("Outros").astype(str).replace("", "Outros")
        grp_cv = tmp_cv.groupby(["Fixo vs. Variável", "Essencial vs. Não Essencial", "Categoria"], as_index=False)["Valor"].sum()
        cv_sunburst = [
            {
                "fixo": str(r["Fixo vs. Variável"]),
                "essencial": str(r["Essencial vs. Não Essencial"]),
                "categoria": str(r["Categoria"]),
                "valor": round(float(r["Valor"]), 2),
            }
            for _, r in grp_cv.iterrows()
            if float(r["Valor"]) > 0
        ]

    # Evolução Mensal de Receitas, Despesas e Dividendos
    monthly_map: Dict[str, Dict[str, Any]] = {}

    def _accumulate_monthly(df_src: pd.DataFrame, date_col: str, field: str) -> None:
        if df_src is None or df_src.empty or date_col not in df_src.columns or "Valor" not in df_src.columns:
            return
        tmp = df_src.copy()
        tmp["_dt"] = pd.to_datetime(tmp[date_col], errors="coerce")
        tmp = tmp.dropna(subset=["_dt"])
        if tmp.empty:
            return
        tmp["_ym"] = tmp["_dt"].dt.strftime("%Y-%m")
        tmp["_my"] = tmp["_dt"].dt.strftime("%m/%Y")
        for (ym, my), grp in tmp.groupby(["_ym", "_my"]):
            bucket = monthly_map.setdefault(
                str(ym),
                {"ano_mes": str(ym), "mes_ano": str(my), "receitas": 0.0, "despesas": 0.0, "dividendos": 0.0},
            )
            bucket[field] = round(bucket[field] + float(grp["Valor"].sum()), 2)

    _accumulate_monthly(df_rec_real, "Recebido em", "receitas")
    _accumulate_monthly(df_desp_real, "Gasto em", "despesas")
    _accumulate_monthly(df_dividendos, "Recebido em", "dividendos")
    monthly_evolution = [monthly_map[k] for k in sorted(monthly_map.keys())]

    return {
        "effective_use_mock": datasets["effective_use_mock"],
        "fallback_triggered": datasets["fallback_triggered"],
        "last_sync": db_manager.get_last_sync_time(),
        "empty_holdings": df_holdings.empty,
        "filters": {
            "available_months": available_months,
            "available_classes": available_classes,
            "selected_month": mes_ano,
            "selected_classes": selected_classes,
            "essencial": essencial,
        },
        "kpis": {
            "patrimonio_atual": round(total_market_val, 2),
            "capital_investido": round(total_invested, 2),
            "lucro_prejuizo": round(total_profit, 2),
            "retorno_pct": round(total_return_pct, 2),
            "poupanca_mes": round(saving_rate, 2),
            "poupanca_pct": round(saving_pct, 1),
            "poupanca_label": mes_card_label,
            "total_receitas_mes": round(total_rec_mes, 2),
            "total_despesas_mes": round(total_desp_mes, 2),
            "total_proventos": round(total_proventos, 2),
            "ativos_count": int(len(df_holdings_f)),
        },
        "health_diagnostics": sanitize_json_value(diagnosticos_patr),
        "allocation": {
            "holdings": holdings_records,
            "by_type": _group_sum(df_holdings_f, "tipo", "valor_atual"),
            "by_sector": _group_sum(df_holdings_f, "setor_economico", "valor_atual"),
            "by_asset": _group_sum(df_holdings_f, "ticker", "valor_atual"),
        },
        "cashflow": {
            "totals": [
                {"label": "Receitas Realizadas", "value": round(total_rec_real, 2)},
                {"label": "Despesas Realizadas", "value": round(total_desp_real, 2)},
                {"label": "Dividendos Recebidos", "value": round(total_proventos, 2)},
            ],
            "top_dividends": top_divs,
            "receitas_by_cat": _group_sum(df_rec_real, "Categoria", "Valor"),
            "despesas_by_cat": _group_sum(df_desp_real, "Categoria", "Valor"),
            "despesas_by_account": _group_sum(df_desp_real, "Conta debitada", "Valor"),
            "despesas_sunburst": desp_sunburst,
            "custo_vida": {
                "fixo_vs_variavel": _group_sum(df_desp_real, "Fixo vs. Variável", "Valor", "Variável"),
                "essencial_vs_nao": _group_sum(df_desp_real, "Essencial vs. Não Essencial", "Valor", "Essencial"),
                "sunburst": cv_sunburst,
            },
            "monthly_evolution": monthly_evolution,
        },
    }
