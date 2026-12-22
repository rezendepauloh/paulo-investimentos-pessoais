# -*- coding: utf-8 -*-
"""
Router da aba 💳 Cartão & Parcelas.

Expõe projeção futura de parcelas, curva de decaimento/alívio orçamentário,
diagnóstico contábil de solvência, compras ativas, finalizações por mês e histórico quitado.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

import pandas as pd
from fastapi import APIRouter, Depends, Query

from src.api.auth import require_auth
from src.api.dependencies import df_to_records, load_datasets, sanitize_json_value
from src.services.credit_card_projection import (
    calculate_credit_card_health_indicators,
    calculate_credit_card_projections,
    generate_credit_card_diagnosis,
)

router = APIRouter(prefix="/api/cartao", tags=["cartao_credito"], dependencies=[Depends(require_auth)])


@router.get("/overview")
def api_cartao_overview(
    categoria: str = Query(default="Todas as Categorias"),
    busca: str = Query(default=""),
    use_mock: Optional[bool] = Query(default=None),
) -> Dict[str, Any]:
    """Retorna projeções, indicadores contábeis de solvência e tabelas filtráveis de parcelas."""
    datasets = load_datasets(use_mock)
    df_despesas = datasets["df_despesas"]
    df_receitas = datasets["df_receitas"]

    projections = calculate_credit_card_projections(df_despesas)
    df_ativas = projections["compras_ativas"].copy()
    df_quitadas = projections["compras_quitadas"].copy()
    df_detalhes = projections["detalhes_futuros"].copy()
    resumo = projections["resumo"]

    if df_ativas.empty and df_quitadas.empty:
        return {
            "effective_use_mock": datasets["effective_use_mock"],
            "empty": True,
            "filters": {"categorias": [], "meses_termino": [], "meses_cronograma": []},
            "kpis": {},
            "diagnostics": [],
            "indicators": {},
            "projecao_mensal": [],
            "compras_ativas": [],
            "compras_quitadas": [],
            "detalhes_futuros": [],
        }

    # Opções globais de filtro (antes da filtragem)
    cat_set = set()
    for df_c in (df_ativas, df_quitadas, df_detalhes):
        if not df_c.empty and "categoria" in df_c.columns:
            cat_set.update(df_c["categoria"].dropna().astype(str).unique().tolist())
    categorias = sorted(cat_set)

    # Aplica filtros de categoria e busca
    if categoria and categoria != "Todas as Categorias":
        if not df_ativas.empty:
            df_ativas = df_ativas[df_ativas["categoria"] == categoria]
        if not df_quitadas.empty:
            df_quitadas = df_quitadas[df_quitadas["categoria"] == categoria]
        if not df_detalhes.empty:
            df_detalhes = df_detalhes[df_detalhes["categoria"] == categoria]

    termo = (busca or "").strip().lower()
    if termo:
        if not df_ativas.empty:
            df_ativas = df_ativas[
                df_ativas["nome_base"].astype(str).str.lower().str.contains(termo, regex=False)
                | df_ativas["ultima_descricao"].astype(str).str.lower().str.contains(termo, regex=False)
            ]
        if not df_quitadas.empty:
            df_quitadas = df_quitadas[
                df_quitadas["nome_base"].astype(str).str.lower().str.contains(termo, regex=False)
                | df_quitadas["ultima_descricao"].astype(str).str.lower().str.contains(termo, regex=False)
            ]
        if not df_detalhes.empty:
            df_detalhes = df_detalhes[
                df_detalhes["nome_base"].astype(str).str.lower().str.contains(termo, regex=False)
            ]

    # Recalcula projeção mensal filtrada
    if not df_detalhes.empty:
        df_proj_mensal = (
            df_detalhes.groupby(["ano_mes", "mes_ano"])
            .agg(
                total_mes=("valor", "sum"),
                qtd_parcelas=("valor", "count"),
                compras_encerrando=("e_ultima_parcela", lambda x: int(sum(x))),
            )
            .reset_index()
            .sort_values("ano_mes")
        )
    else:
        df_proj_mensal = pd.DataFrame(columns=["ano_mes", "mes_ano", "total_mes", "qtd_parcelas", "compras_encerrando"])

    tot_comprometido = float(df_ativas["valor_restante"].sum()) if not df_ativas.empty else 0.0
    qtd_ativas = int(len(df_ativas))
    media_mensal = float(df_proj_mensal["total_mes"].mean()) if not df_proj_mensal.empty else 0.0
    mes_destaque = resumo.get("mes_destaque_encerramento", resumo.get("proximo_mes", ""))
    encerrando_destaque = (
        int(len(df_ativas[df_ativas["mes_termino"] == mes_destaque]))
        if not df_ativas.empty and mes_destaque
        else 0
    )

    # Indicadores contábeis & Diagnóstico de Solvência
    indicators = calculate_credit_card_health_indicators(df_despesas, projections, df_receitas)
    diagnostics = generate_credit_card_diagnosis(indicators)

    # Categorias agregadas sobre compras ativas
    by_category = []
    if not df_ativas.empty and "categoria" in df_ativas.columns:
        grp_cat = df_ativas.groupby("categoria", as_index=False)["valor_restante"].sum().sort_values("valor_restante", ascending=False)
        by_category = [
            {"label": str(r["categoria"]), "value": round(float(r["valor_restante"]), 2)}
            for _, r in grp_cat.iterrows()
            if float(r["valor_restante"]) > 0
        ]

    meses_termino = (
        sorted(
            df_ativas["mes_termino"].dropna().astype(str).unique().tolist(),
            key=lambda x: pd.to_datetime(x, format="%m/%Y", errors="coerce"),
        )
        if not df_ativas.empty and "mes_termino" in df_ativas.columns
        else []
    )
    meses_cronograma = df_proj_mensal["mes_ano"].tolist() if not df_proj_mensal.empty else []

    return {
        "effective_use_mock": datasets["effective_use_mock"],
        "empty": False,
        "filters": {
            "categorias": categorias,
            "meses_termino": meses_termino,
            "meses_cronograma": meses_cronograma,
        },
        "kpis": {
            "total_comprometido": round(tot_comprometido, 2),
            "media_mensal": round(media_mensal, 2),
            "qtd_ativas": qtd_ativas,
            "mes_destaque": str(mes_destaque or ""),
            "qtd_encerrando_destaque": encerrando_destaque,
        },
        "diagnostics": sanitize_json_value(diagnostics),
        "indicators": sanitize_json_value(indicators),
        "by_category": by_category,
        "projecao_mensal": df_to_records(df_proj_mensal),
        "compras_ativas": df_to_records(df_ativas),
        "compras_quitadas": df_to_records(df_quitadas),
        "detalhes_futuros": df_to_records(df_detalhes),
    }
