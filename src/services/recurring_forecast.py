# -*- coding: utf-8 -*-
"""
Motor de Previsões Mensais da Casa (Contas Fixas Recorrentes + Parcelas Futuras).
Gera lançamentos previstos para meses onde a fatura/boleto ainda não foi importado,
suprimindo automaticamente cada previsão assim que o lançamento real correspondente
aparece na planilha/SQLite.
"""
from __future__ import annotations

import pandas as pd

from src.services.credit_card_projection import (
    calculate_credit_card_projections,
    extract_installment_info,
)
from src.services.data_loader import clean_currency
from src.utils.formatting import normalize_text

# Taxa mensal padrão de fallback para o INCC (~0,55% a.m. ≈ 6,8% a.a.)
DEFAULT_INCC_MONTHLY_RATE = 0.0055

# Catálogo de contas fixas mensais da casa
HOUSEHOLD_FIXED_BILLS: list[dict] = [
    {
        "id": "condominio_figueiras",
        "nome": "Condomínio Parque das Figueiras I",
        "valor_base": 120.00,
        "categoria": "Moradia",
        "conta": "Boleto / Conta",
        "dia_previsto": 10,
        "match_keywords": ["parque das figueiras", "condominio parque das", "pjbank pagamentos"],
        "reajuste_incc": False,
    },
    {
        "id": "condominio_santa_ines",
        "nome": "Condomínio Reserva Santa Inês",
        "valor_base": 399.00,
        "categoria": "Moradia",
        "conta": "Boleto / Conta",
        "dia_previsto": 10,
        "match_keywords": ["reserva santa ines", "associacao reserva santa ines"],
        "reajuste_incc": False,
    },
    {
        "id": "apto_bueno_parque",
        "nome": "Boleto Apartamento Bueno Parque dos Poderes",
        "valor_base": 2103.83,
        "base_mes_ano": "11/2026",
        "categoria": "Moradia",
        "conta": "Boleto / Conta",
        "dia_previsto": 15,
        "match_keywords": ["bueno parque dos poderes", "apartamento"],
        "reajuste_incc": True,
    },
    {
        "id": "luz_energisa",
        "nome": "Luz (Energisa)",
        "valor_base": 131.54,
        "categoria": "Luz",
        "conta": "Boleto / Conta",
        "dia_previsto": 12,
        "match_keywords": ["energisa", "luz energisa"],
        "reajuste_incc": False,
    },
    {
        "id": "agua_guariroba",
        "nome": "Água (Águas Guariroba)",
        "valor_base": 131.14,
        "categoria": "Água",
        "conta": "Cartão de crédito",
        "dia_previsto": 12,
        "match_keywords": ["aguasguariro", "aguas guariroba"],
        "reajuste_incc": False,
    },
    {
        "id": "claro_flex",
        "nome": "CLARO FLEX",
        "valor_base": 29.99,
        "categoria": "Telefonia",
        "conta": "Cartão de crédito",
        "dia_previsto": 10,
        "match_keywords": ["claro flex"],
        "reajuste_incc": False,
    },
    {
        "id": "dentista_kamila",
        "nome": "Dentista da Kamila (Odonto Smart)",
        "valor_base": 250.00,
        "categoria": "Médicos e terapeutas",
        "conta": "99 Pay",
        "dia_previsto": 15,
        "match_keywords": ["odonto smart", "dentista da kamila"],
        "reajuste_incc": False,
    },
    {
        "id": "seguro_kwid",
        "nome": "Seguro Kwid (ARP Protect)",
        "valor_base": 235.05,
        "categoria": "Transporte",
        "conta": "Boleto / Conta",
        "dia_previsto": 15,
        "match_keywords": ["seguro kwid", "arp protect"],
        "reajuste_incc": False,
    },
]


def _parse_mes_ano(mes_ano: str) -> tuple[int, int]:
    """Converte 'MM/YYYY' em (ano, mes)."""
    m_str, y_str = str(mes_ano).strip().split("/", 1)
    return int(y_str), int(m_str)


def _months_diff(target_mes_ano: str, base_mes_ano: str) -> int:
    """Diferença em meses: target - base."""
    ty, tm = _parse_mes_ano(target_mes_ano)
    by, bm = _parse_mes_ano(base_mes_ano)
    return (ty - by) * 12 + (tm - bm)


def _matches_keywords(desc_norm: str, keywords: list[str]) -> bool:
    """Verifica se a descrição normalizada corresponde a alguma palavra-chave da conta fixa."""
    if not desc_norm:
        return False
    for kw in keywords:
        if normalize_text(kw) in desc_norm:
            return True
    return False


def estimate_incc_adjusted_value(
    df_despesas: pd.DataFrame | None,
    keywords: list[str],
    valor_base: float,
    base_mes_ano: str,
    target_mes_ano: str,
    fallback_monthly_rate: float = DEFAULT_INCC_MONTHLY_RATE,
) -> float:
    """
    Estima o valor corrigido de uma parcela indexada ao INCC (ex: boleto do apartamento).
    1. Se houver histórico real de pagamentos anteriores em df_despesas, parte do último
       valor real pago e usa a taxa média mensal observada (limitada a [0%, 2.5%] a.m.).
    2. Caso contrário, parte de valor_base em base_mes_ano com fallback_monthly_rate (~0,55% a.m.).
    """
    anchor_val = float(valor_base)
    anchor_mes = base_mes_ano
    monthly_rate = float(fallback_monthly_rate)

    if df_despesas is not None and not df_despesas.empty and "Nome" in df_despesas.columns and "Gasto em" in df_despesas.columns:
        df_tmp = df_despesas.copy()
        df_tmp["_dt"] = pd.to_datetime(df_tmp["Gasto em"], errors="coerce")
        df_tmp["_norm"] = df_tmp["Nome"].astype(str).apply(normalize_text)
        df_match = df_tmp[df_tmp["_dt"].notna() & df_tmp["_norm"].apply(lambda s: _matches_keywords(s, keywords))].copy()

        if not df_match.empty:
            df_match["_val"] = df_match["Valor"].apply(clean_currency).astype(float)
            df_match["_ym"] = df_match["_dt"].dt.strftime("%m/%Y")
            # Considera apenas pagamentos estritamente anteriores ao mês alvo
            df_match["_diff"] = df_match["_ym"].apply(lambda m: _months_diff(target_mes_ano, m))
            df_prev = df_match[df_match["_diff"] > 0].sort_values("_dt")

            if not df_prev.empty:
                last_row = df_prev.iloc[-1]
                if float(last_row["_val"]) > 0:
                    anchor_val = float(last_row["_val"])
                    anchor_mes = str(last_row["_ym"])

                # Se houver 2+ meses distintos no histórico, estima a taxa mensal média real
                if len(df_prev) >= 2:
                    first_row = df_prev.iloc[0]
                    span_months = _months_diff(str(last_row["_ym"]), str(first_row["_ym"]))
                    first_val = float(first_row["_val"])
                    if span_months > 0 and first_val > 0 and anchor_val > 0:
                        observed_rate = (anchor_val / first_val) ** (1.0 / span_months) - 1.0
                        # Clampa entre 0% e 2.5% a.m. para evitar distorções de multas/juros pontuais
                        if 0.0 <= observed_rate <= 0.025:
                            monthly_rate = observed_rate

    diff_m = _months_diff(target_mes_ano, anchor_mes)
    if diff_m <= 0:
        return round(anchor_val, 2)

    projected = anchor_val * ((1.0 + monthly_rate) ** diff_m)
    return round(projected, 2)


def get_forecast_months(
    df_despesas: pd.DataFrame | None,
    horizon_months: int = 3,
    reference_date: pd.Timestamp | None = None,
) -> list[str]:
    """
    Retorna meses futuros para projeção (próximos N meses a partir da data de referência
    + meses com parcelas futuras projetadas do cartão de crédito).
    """
    ref = (reference_date if reference_date is not None else pd.Timestamp.now()).normalize()
    base_first = pd.Timestamp(ref.year, ref.month, 1)
    months: set[str] = set()

    for offset in range(0, horizon_months + 1):
        dt = base_first + pd.DateOffset(months=offset)
        months.add(dt.strftime("%m/%Y"))

    if df_despesas is not None and not df_despesas.empty:
        proj = calculate_credit_card_projections(df_despesas, reference_date=ref)
        df_fut = proj.get("detalhes_futuros", pd.DataFrame())
        if not df_fut.empty and "mes_ano" in df_fut.columns:
            months.update(df_fut["mes_ano"].dropna().astype(str).tolist())

    return sorted(months, key=lambda x: pd.to_datetime(x, format="%m/%Y"), reverse=True)


def build_forecast_expenses_for_month(
    df_despesas: pd.DataFrame | None,
    mes_ano: str,
    incluir_fixas: bool = True,
    incluir_parcelados: bool = True,
    reference_date: pd.Timestamp | None = None,
) -> pd.DataFrame:
    """
    Gera DataFrame de despesas previstas (no mesmo schema de df_despesas) para `mes_ano`,
    suprimindo automaticamente qualquer conta fixa ou parcela que já esteja lançada
    em `df_despesas` naquele mês.
    """
    try:
        ano, mes = _parse_mes_ano(mes_ano)
    except (ValueError, TypeError):
        return pd.DataFrame()

    # Coleta descrições reais já existentes no mês para evitar duplicação
    real_descs_norm: list[str] = []
    real_base_names_norm: set[str] = set()

    if df_despesas is not None and not df_despesas.empty and "Gasto em" in df_despesas.columns:
        dt_d = pd.to_datetime(df_despesas["Gasto em"], errors="coerce")
        df_mes_real = df_despesas[dt_d.dt.strftime("%m/%Y") == mes_ano]
        if not df_mes_real.empty and "Nome" in df_mes_real.columns:
            for raw_name in df_mes_real["Nome"].dropna().astype(str):
                norm_full = normalize_text(raw_name)
                real_descs_norm.append(norm_full)
                _, _, base_n = extract_installment_info(raw_name)
                if base_n:
                    real_base_names_norm.add(normalize_text(base_n))

    rows: list[dict] = []

    # 1. Contas fixas mensais da casa
    if incluir_fixas:
        for bill in HOUSEHOLD_FIXED_BILLS:
            already_imported = any(
                _matches_keywords(desc_n, bill["match_keywords"]) for desc_n in real_descs_norm
            )
            if already_imported:
                continue

            if bill.get("reajuste_incc"):
                valor_prev = estimate_incc_adjusted_value(
                    df_despesas=df_despesas,
                    keywords=bill["match_keywords"],
                    valor_base=bill["valor_base"],
                    base_mes_ano=bill.get("base_mes_ano", "11/2026"),
                    target_mes_ano=mes_ano,
                )
            else:
                valor_prev = float(bill["valor_base"])

            dia = min(int(bill.get("dia_previsto", 10)), 28)
            dt_prev = pd.Timestamp(ano, mes, dia)
            rows.append(
                {
                    "Nome": bill["nome"],
                    "Valor": valor_prev,
                    "Categoria": bill["categoria"],
                    "Conta debitada": bill["conta"],
                    "Gasto em": dt_prev,
                    "Dias até": "Faltam (Previsão)",
                    "Tipo de Cobrança": "À Vista",
                    "Fixo vs. Variável": "Fixo",
                    "Essencial vs. Não Essencial": "Essencial",
                }
            )

    # 2. Parcelas futuras do Cartão de Crédito (usando o motor de projeção existente)
    all_fixed_keywords = [kw for bill in HOUSEHOLD_FIXED_BILLS for kw in bill["match_keywords"]]

    if incluir_parcelados and df_despesas is not None and not df_despesas.empty:
        proj = calculate_credit_card_projections(df_despesas, reference_date=reference_date)
        df_fut = proj.get("detalhes_futuros", pd.DataFrame())
        if not df_fut.empty and "mes_ano" in df_fut.columns:
            df_fut_mes = df_fut[df_fut["mes_ano"] == mes_ano]
            for _, frow in df_fut_mes.iterrows():
                nome_base = str(frow.get("nome_base", "")).strip()
                norm_base = normalize_text(nome_base)
                # Suprime se já foi importado no mês ou se já é coberto por uma conta fixa (ex: Apartamento X/32 vs Boleto Bueno)
                if norm_base and (
                    norm_base in real_base_names_norm
                    or any(norm_base in d for d in real_descs_norm)
                    or _matches_keywords(norm_base, all_fixed_keywords)
                ):
                    continue

                parcela_lbl = str(frow.get("parcela", "")).strip()
                nome_exib = f"{nome_base} {parcela_lbl}".strip()
                dt_est = pd.to_datetime(frow.get("data_estimada"), errors="coerce")
                if pd.isna(dt_est):
                    dt_est = pd.Timestamp(ano, mes, 10)

                rows.append(
                    {
                        "Nome": nome_exib,
                        "Valor": float(frow.get("valor", 0.0)),
                        "Categoria": str(frow.get("categoria", "Compras") or "Compras"),
                        "Conta debitada": "Cartão de crédito",
                        "Gasto em": dt_est,
                        "Dias até": "Faltam (Previsão)",
                        "Tipo de Cobrança": "Parcelado",
                        "Fixo vs. Variável": "Variável",
                        "Essencial vs. Não Essencial": "Não essencial",
                    }
                )

    if not rows:
        return pd.DataFrame()

    return pd.DataFrame(rows)
