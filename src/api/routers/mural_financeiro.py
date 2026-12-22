# -*- coding: utf-8 -*-
"""
Router da aba 🏠 Mural Financeiro da Casa.

Expõe a consolidação mensal linha a linha (`monthly_ledger.py`), comparativo
contra o mês anterior, filtros contextuais e o Dossiê Anual consolidado.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

import pandas as pd
from fastapi import APIRouter, Depends, Query

from src.api.auth import require_auth
from src.api.dependencies import df_to_records, load_datasets, sanitize_json_value
from src.services.monthly_ledger import (
    build_annual_dossier,
    build_monthly_ledger,
    compute_previous_month_comparison,
    format_month_label,
    get_available_months,
    get_available_years,
    get_month_filter_options,
)

router = APIRouter(prefix="/api/mural", tags=["mural_financeiro"], dependencies=[Depends(require_auth)])


@router.get("/monthly")
def api_mural_monthly(
    mes_ano: Optional[str] = Query(default=None, description="Mês MM/AAAA."),
    somente_realizados: bool = Query(default=False),
    tipo: str = Query(default="Todos", description="'Todos', 'Receita' ou 'Despesa'."),
    categoria: str = Query(default="Todas"),
    conta: str = Query(default="Todas"),
    busca: str = Query(default=""),
    incluir_proventos: bool = Query(default=False),
    incluir_previsoes: bool = Query(default=True),
    saldo_inicial: float = Query(default=0.0),
    use_mock: Optional[bool] = Query(default=None),
) -> Dict[str, Any]:
    """Retorna lançamentos linha a linha com saldo acumulado e resumo do mês selecionado."""
    datasets = load_datasets(use_mock)
    df_receitas = datasets["df_receitas"]
    df_despesas = datasets["df_despesas"]

    meses = get_available_months(
        df_receitas,
        df_despesas,
        incluir_proventos=incluir_proventos,
        incluir_previsoes=incluir_previsoes,
    )
    anos = get_available_years(
        df_receitas,
        df_despesas,
        incluir_proventos=incluir_proventos,
    )

    if not meses:
        return {
            "effective_use_mock": datasets["effective_use_mock"],
            "empty": True,
            "available_months": [],
            "available_years": [],
            "selected_month": "",
            "selected_month_label": "",
            "filter_options": {"categorias": [], "contas": []},
            "summary": {},
            "comparison": {},
            "rows": [],
        }

    mes_atual = pd.Timestamp.now().strftime("%m/%Y")
    default_mes = mes_atual if mes_atual in meses else meses[0]
    selected_mes = mes_ano if (mes_ano and mes_ano in meses) else default_mes

    filter_opts = get_month_filter_options(
        df_receitas,
        df_despesas,
        selected_mes,
        incluir_proventos=incluir_proventos,
    )

    tipo_arg = "Todos" if tipo in ("Todos", "", None) else tipo
    cats_arg = None if categoria in ("Todas", "", None) else [categoria]
    contas_arg = None if conta in ("Todas", "", None) else [conta]

    df_ledger, summary = build_monthly_ledger(
        df_receitas=df_receitas,
        df_despesas=df_despesas,
        mes_ano=selected_mes,
        incluir_proventos=incluir_proventos,
        somente_realizados=somente_realizados,
        incluir_previsoes=incluir_previsoes,
        saldo_inicial=saldo_inicial,
        tipo_filtro=tipo_arg,
        categorias_filtro=cats_arg,
        contas_filtro=contas_arg,
        busca_texto=busca,
    )

    comparison = compute_previous_month_comparison(
        df_receitas=df_receitas,
        df_despesas=df_despesas,
        mes_ano=selected_mes,
        current_summary=summary,
        incluir_proventos=incluir_proventos,
        somente_realizados=somente_realizados,
    )

    return {
        "effective_use_mock": datasets["effective_use_mock"],
        "empty": False,
        "available_months": [{"value": m, "label": format_month_label(m)} for m in meses],
        "available_years": anos,
        "selected_month": selected_mes,
        "selected_month_label": format_month_label(selected_mes),
        "filter_options": sanitize_json_value(filter_opts),
        "summary": sanitize_json_value(summary),
        "comparison": sanitize_json_value(comparison),
        "rows": df_to_records(df_ledger),
    }


@router.get("/annual-dossier")
def api_mural_annual_dossier(
    ano: Optional[int] = Query(default=None),
    incluir_proventos: bool = Query(default=False),
    somente_realizados: bool = Query(default=False),
    use_mock: Optional[bool] = Query(default=None),
) -> Dict[str, Any]:
    """Retorna o Dossiê Anual consolidado (12 meses) para exibição no modal `<dialog>`."""
    datasets = load_datasets(use_mock)
    df_receitas = datasets["df_receitas"]
    df_despesas = datasets["df_despesas"]

    anos = get_available_years(
        df_receitas,
        df_despesas,
        incluir_proventos=incluir_proventos,
    )
    if not anos:
        return {"empty": True, "available_years": [], "ano": None, "summary": {}, "months": []}

    target_year = ano if (ano in anos) else anos[0]
    dossier = build_annual_dossier(
        df_receitas=df_receitas,
        df_despesas=df_despesas,
        ano=int(target_year),
        incluir_proventos=incluir_proventos,
        somente_realizados=somente_realizados,
    )
    df_meses = dossier.get("df_meses", pd.DataFrame())
    summary_only = {k: v for k, v in dossier.items() if k != "df_meses"}

    return {
        "empty": df_meses.empty if isinstance(df_meses, pd.DataFrame) else True,
        "available_years": anos,
        "ano": int(target_year),
        "summary": sanitize_json_value(summary_only),
        "months": df_to_records(df_meses if isinstance(df_meses, pd.DataFrame) else pd.DataFrame()),
    }
