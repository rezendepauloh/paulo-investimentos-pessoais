# -*- coding: utf-8 -*-
"""
Serviço de consolidação do extrato mensal da casa (Mural Financeiro).
Unifica receitas e despesas de um mês específico em ordem cronológica,
calculando o saldo acumulado linha a linha, comparativo com o mês anterior
e indicadores de saúde financeira do mês.
"""
from __future__ import annotations

import pandas as pd

from src.services.data_loader import CATEGORIAS_PROVENTOS, clean_currency

MESES_PT_BR = {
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

LEDGER_COLUMNS = [
    "data",
    "data_fmt",
    "data_iso",
    "descricao",
    "tipo",
    "categoria",
    "valor_absoluto",
    "valor_assinado",
    "saldo",
    "conta",
    "fixo_variavel",
    "essencial",
    "realizado",
]


def _parse_dates_safe(series: pd.Series) -> pd.Series:
    """Converte uma série de datas de forma robusta (aceita datetime, ISO ou DD/MM/YYYY)."""
    if series is None or series.empty:
        return pd.Series(dtype="datetime64[ns]")
    if pd.api.types.is_datetime64_any_dtype(series):
        return series

    def _parse_one(val):
        if pd.isna(val) or str(val).strip() == "":
            return pd.NaT
        s = str(val).strip()
        if "-" in s and len(s.split("-")[0]) == 4:
            return pd.to_datetime(s, errors="coerce")
        return pd.to_datetime(s, dayfirst=True, errors="coerce")

    return series.apply(_parse_one)


def _filter_receitas_base(df_receitas: pd.DataFrame | None, incluir_proventos: bool = False) -> pd.DataFrame:
    """Retorna cópia de receitas, excluindo proventos/dividendos quando incluir_proventos=False."""
    if df_receitas is None or df_receitas.empty:
        return pd.DataFrame()
    df = df_receitas.copy()
    if not incluir_proventos and "Categoria" in df.columns:
        df = df[~df["Categoria"].isin(CATEGORIAS_PROVENTOS)]
    return df


def _is_realized_entry(dt_val, dias_ate_val=None, reference_date: pd.Timestamp | None = None) -> bool:
    """
    Determina se um lançamento já foi realizado (pago/recebido) ou se é previsto/agendado.
    Prioriza a coluna 'Dias até' quando preenchida e usa a data como fallback.
    """
    if dias_ate_val is not None and not pd.isna(dias_ate_val):
        v_str = str(dias_ate_val).strip().upper()
        if v_str:
            if "FALTAM" in v_str:
                return False
            if "JÁ" in v_str or "HOJE" in v_str:
                return True
            try:
                return float(v_str.replace(",", ".")) <= 0
            except ValueError:
                pass

    if pd.isna(dt_val):
        return True
    ref = (reference_date if reference_date is not None else pd.Timestamp.now()).normalize()
    return pd.Timestamp(dt_val).normalize() <= ref


def format_month_label(mes_ano: str) -> str:
    """Formata 'MM/YYYY' para rótulo amigável PT-BR (ex: '05/2026' -> 'Maio / 2026')."""
    if not mes_ano or "/" not in str(mes_ano):
        return str(mes_ano)
    try:
        m_str, y_str = str(mes_ano).strip().split("/", 1)
        mes_num = int(m_str)
        ano_num = int(y_str)
        nome_mes = MESES_PT_BR.get(mes_num, f"{mes_num:02d}")
        return f"{nome_mes} / {ano_num}"
    except (ValueError, TypeError):
        return str(mes_ano)


def get_previous_month(mes_ano: str) -> str:
    """Retorna o mês imediatamente anterior no formato 'MM/YYYY' (ex: '01/2026' -> '12/2025')."""
    if not mes_ano or "/" not in str(mes_ano):
        return ""
    try:
        m_str, y_str = str(mes_ano).strip().split("/", 1)
        mes_num = int(m_str)
        ano_num = int(y_str)
        if mes_num == 1:
            return f"12/{ano_num - 1}"
        return f"{mes_num - 1:02d}/{ano_num}"
    except (ValueError, TypeError):
        return ""


def get_available_months(
    df_receitas: pd.DataFrame | None,
    df_despesas: pd.DataFrame | None,
    incluir_proventos: bool = False,
    incluir_previsoes: bool = False,
) -> list[str]:
    """
    Retorna lista ordenada decrescente (mais recente primeiro) dos meses disponíveis
    no formato 'MM/YYYY' considerando receitas, despesas e (opcionalmente) meses previstos.
    """
    months: set[str] = set()

    df_rec = _filter_receitas_base(df_receitas, incluir_proventos=incluir_proventos)
    if not df_rec.empty and "Recebido em" in df_rec.columns:
        dt_r = _parse_dates_safe(df_rec["Recebido em"]).dropna()
        months.update(dt_r.dt.strftime("%m/%Y").tolist())

    if df_despesas is not None and not df_despesas.empty and "Gasto em" in df_despesas.columns:
        dt_d = _parse_dates_safe(df_despesas["Gasto em"]).dropna()
        months.update(dt_d.dt.strftime("%m/%Y").tolist())

    if incluir_previsoes:
        from src.services.recurring_forecast import get_forecast_months

        months.update(get_forecast_months(df_despesas))

    return sorted(months, key=lambda x: pd.to_datetime(x, format="%m/%Y"), reverse=True)


def get_month_filter_options(
    df_receitas: pd.DataFrame | None,
    df_despesas: pd.DataFrame | None,
    mes_ano: str,
    incluir_proventos: bool = False,
) -> dict[str, list[str]]:
    """Retorna categorias e contas disponíveis para um mês específico (para popular filtros da sidebar)."""
    categorias: set[str] = set()
    contas: set[str] = set()

    df_rec = _filter_receitas_base(df_receitas, incluir_proventos=incluir_proventos)
    if not df_rec.empty and "Recebido em" in df_rec.columns:
        dt_r = _parse_dates_safe(df_rec["Recebido em"])
        sub_r = df_rec[dt_r.dt.strftime("%m/%Y") == mes_ano]
        if "Categoria" in sub_r.columns:
            categorias.update(str(c).strip() for c in sub_r["Categoria"].dropna() if str(c).strip())
        if "Conta creditada" in sub_r.columns:
            contas.update(str(c).strip() for c in sub_r["Conta creditada"].dropna() if str(c).strip())

    if df_despesas is not None and not df_despesas.empty and "Gasto em" in df_despesas.columns:
        dt_d = _parse_dates_safe(df_despesas["Gasto em"])
        sub_d = df_despesas[dt_d.dt.strftime("%m/%Y") == mes_ano]
        if "Categoria" in sub_d.columns:
            categorias.update(str(c).strip() for c in sub_d["Categoria"].dropna() if str(c).strip())
        if "Conta debitada" in sub_d.columns:
            contas.update(str(c).strip() for c in sub_d["Conta debitada"].dropna() if str(c).strip())

    return {
        "categorias": sorted(categorias),
        "contas": sorted(contas),
    }


def build_monthly_ledger(
    df_receitas: pd.DataFrame | None,
    df_despesas: pd.DataFrame | None,
    mes_ano: str,
    incluir_proventos: bool = False,
    somente_realizados: bool = False,
    incluir_previsoes: bool = False,
    saldo_inicial: float = 0.0,
    tipo_filtro: str = "Todos",
    categorias_filtro: list[str] | None = None,
    contas_filtro: list[str] | None = None,
    essencial_filtro: str = "Todos",
    fixo_filtro: str = "Todos",
    busca_texto: str = "",
    reference_date: pd.Timestamp | None = None,
) -> tuple[pd.DataFrame, dict]:
    """
    Constrói o extrato consolidado (Mural Financeiro) para um mês ('MM/YYYY')
    com suporte a filtros completos, escopo realizado/previsto, previsões automáticas
    (contas fixas + parcelados) e saldo inicial.
    """
    records: list[dict] = []
    saldo_inicial_val = float(saldo_inicial or 0.0)

    # Anexa despesas previstas (contas fixas + parcelados ainda não importados no mês)
    df_despesas_eff = df_despesas
    if incluir_previsoes and not somente_realizados:
        from src.services.recurring_forecast import build_forecast_expenses_for_month

        df_prev = build_forecast_expenses_for_month(
            df_despesas=df_despesas,
            mes_ano=mes_ano,
            incluir_fixas=True,
            incluir_parcelados=True,
            reference_date=reference_date,
        )
        if not df_prev.empty:
            if df_despesas is not None and not df_despesas.empty:
                df_despesas_eff = pd.concat([df_despesas, df_prev], ignore_index=True)
            else:
                df_despesas_eff = df_prev

    # 1. Receitas do mês
    df_rec = _filter_receitas_base(df_receitas, incluir_proventos=incluir_proventos)
    if not df_rec.empty and "Recebido em" in df_rec.columns:
        dt_rec = _parse_dates_safe(df_rec["Recebido em"])
        mask_rec = dt_rec.dt.strftime("%m/%Y") == mes_ano
        for idx, row in df_rec[mask_rec].iterrows():
            dt_val = dt_rec.loc[idx]
            realizado = _is_realized_entry(dt_val, row.get("Dias até"), reference_date=reference_date)
            if somente_realizados and not realizado:
                continue
            val = float(clean_currency(row.get("Valor", 0.0)))
            categoria = str(row.get("Categoria", "") or "").strip() or "Sem categoria"
            descricao = str(row.get("Nome", "") or "").strip() or "Receita sem descrição"
            conta = str(row.get("Conta creditada", "") or "").strip()
            records.append(
                {
                    "data": dt_val,
                    "data_fmt": dt_val.strftime("%d/%m") if pd.notna(dt_val) else "--/--",
                    "data_iso": dt_val.strftime("%Y-%m-%d") if pd.notna(dt_val) else "9999-99-99",
                    "descricao": descricao,
                    "tipo": "Receita",
                    "categoria": categoria,
                    "valor_absoluto": abs(val),
                    "valor_assinado": val,
                    "conta": conta,
                    "fixo_variavel": "",
                    "essencial": "",
                    "realizado": realizado,
                    "_tipo_ordem": 0,
                }
            )

    # 2. Despesas do mês
    if df_despesas_eff is not None and not df_despesas_eff.empty and "Gasto em" in df_despesas_eff.columns:
        dt_desp = _parse_dates_safe(df_despesas_eff["Gasto em"])
        mask_desp = dt_desp.dt.strftime("%m/%Y") == mes_ano
        for idx, row in df_despesas_eff[mask_desp].iterrows():
            dt_val = dt_desp.loc[idx]
            realizado = _is_realized_entry(dt_val, row.get("Dias até"), reference_date=reference_date)
            if somente_realizados and not realizado:
                continue
            val = float(clean_currency(row.get("Valor", 0.0)))
            categoria = str(row.get("Categoria", "") or "").strip() or "Sem categoria"
            descricao = str(row.get("Nome", "") or "").strip() or "Despesa sem descrição"
            conta = str(row.get("Conta debitada", "") or "").strip()
            fixo_var = str(row.get("Fixo vs. Variável", "") or "").strip()
            essencial = str(row.get("Essencial vs. Não Essencial", "") or "").strip()
            records.append(
                {
                    "data": dt_val,
                    "data_fmt": dt_val.strftime("%d/%m") if pd.notna(dt_val) else "--/--",
                    "data_iso": dt_val.strftime("%Y-%m-%d") if pd.notna(dt_val) else "9999-99-99",
                    "descricao": descricao,
                    "tipo": "Despesa",
                    "categoria": categoria,
                    "valor_absoluto": abs(val),
                    "valor_assinado": -val,
                    "conta": conta,
                    "fixo_variavel": fixo_var,
                    "essencial": essencial,
                    "realizado": realizado,
                    "_tipo_ordem": 1,
                }
            )

    def _empty_summary() -> dict:
        return {
            "total_receitas": 0.0,
            "total_despesas": 0.0,
            "saldo_inicial": saldo_inicial_val,
            "saldo_mes": 0.0,
            "saldo_final": saldo_inicial_val,
            "percentual_gasto": 0.0,
            "taxa_poupanca": 0.0,
            "qtd_receitas": 0,
            "qtd_despesas": 0,
            "qtd_total": 0,
            "status_label": "Sem lançamentos",
            "status_tone": "neutral",
        }

    if not records:
        return pd.DataFrame(columns=LEDGER_COLUMNS), _empty_summary()

    df_ledger = pd.DataFrame(records)

    # 3. Aplicação dos filtros interativos
    if tipo_filtro == "Somente Receitas":
        df_ledger = df_ledger[df_ledger["tipo"] == "Receita"]
    elif tipo_filtro == "Somente Despesas":
        df_ledger = df_ledger[df_ledger["tipo"] == "Despesa"]

    if categorias_filtro:
        df_ledger = df_ledger[df_ledger["categoria"].isin(categorias_filtro)]

    if contas_filtro:
        df_ledger = df_ledger[df_ledger["conta"].isin(contas_filtro)]

    if essencial_filtro == "Apenas Essenciais":
        ess_low = df_ledger["essencial"].str.lower()
        is_rec = df_ledger["tipo"] == "Receita"
        is_ess = ess_low.str.contains("essencial") & ~ess_low.str.contains("não|nao")
        df_ledger = df_ledger[is_rec | is_ess]
    elif essencial_filtro == "Apenas Não Essenciais":
        ess_low = df_ledger["essencial"].str.lower()
        is_rec = df_ledger["tipo"] == "Receita"
        is_nao_ess = ess_low.str.contains("não|nao")
        df_ledger = df_ledger[is_rec | is_nao_ess]

    if fixo_filtro == "Apenas Fixos":
        fix_low = df_ledger["fixo_variavel"].str.lower()
        is_rec = df_ledger["tipo"] == "Receita"
        df_ledger = df_ledger[is_rec | (fix_low == "fixo")]
    elif fixo_filtro == "Apenas Variáveis":
        fix_low = df_ledger["fixo_variavel"].str.lower()
        is_rec = df_ledger["tipo"] == "Receita"
        df_ledger = df_ledger[is_rec | fix_low.str.contains("vari")]

    busca_limpa = (busca_texto or "").strip().lower()
    if busca_limpa:
        mask_busca = (
            df_ledger["descricao"].str.lower().str.contains(busca_limpa, regex=False)
            | df_ledger["categoria"].str.lower().str.contains(busca_limpa, regex=False)
            | df_ledger["conta"].str.lower().str.contains(busca_limpa, regex=False)
        )
        df_ledger = df_ledger[mask_busca]

    if df_ledger.empty:
        return pd.DataFrame(columns=LEDGER_COLUMNS), _empty_summary()

    # 4. Ordenação cronológica: data crescente -> receitas antes de despesas no mesmo dia -> maior valor primeiro
    df_ledger = (
        df_ledger.sort_values(
            by=["data_iso", "_tipo_ordem", "valor_absoluto", "descricao"],
            ascending=[True, True, False, True],
            kind="mergesort",
        )
        .reset_index(drop=True)
    )

    # 5. Saldo acumulado linha a linha partindo do saldo inicial
    df_ledger["saldo"] = saldo_inicial_val + df_ledger["valor_assinado"].cumsum()
    df_ledger = df_ledger[LEDGER_COLUMNS]

    # 6. Resumo consolidado do mês
    mask_r = df_ledger["tipo"] == "Receita"
    mask_d = df_ledger["tipo"] == "Despesa"

    total_receitas = float(df_ledger.loc[mask_r, "valor_assinado"].sum())
    total_despesas = float((-df_ledger.loc[mask_d, "valor_assinado"]).sum())
    saldo_mes = total_receitas - total_despesas
    saldo_final = float(df_ledger["saldo"].iloc[-1])

    if total_receitas > 0:
        percentual_gasto = (total_despesas / total_receitas) * 100.0
        taxa_poupanca = (saldo_mes / total_receitas) * 100.0
    else:
        percentual_gasto = 100.0 if total_despesas > 0 else 0.0
        taxa_poupanca = 0.0

    if saldo_final < 0:
        status_label, status_tone = "No Vermelho", "negative"
    elif percentual_gasto <= 75.0:
        status_label, status_tone = "Saudável", "positive"
    else:
        status_label, status_tone = "Atenção", "warning"

    summary = {
        "total_receitas": total_receitas,
        "total_despesas": total_despesas,
        "saldo_inicial": saldo_inicial_val,
        "saldo_mes": saldo_mes,
        "saldo_final": saldo_final,
        "percentual_gasto": percentual_gasto,
        "taxa_poupanca": taxa_poupanca,
        "qtd_receitas": int(mask_r.sum()),
        "qtd_despesas": int(mask_d.sum()),
        "qtd_total": int(len(df_ledger)),
        "status_label": status_label,
        "status_tone": status_tone,
    }

    return df_ledger, summary


def compute_previous_month_comparison(
    df_receitas: pd.DataFrame | None,
    df_despesas: pd.DataFrame | None,
    mes_ano: str,
    current_summary: dict,
    incluir_proventos: bool = False,
    somente_realizados: bool = False,
    reference_date: pd.Timestamp | None = None,
) -> dict:
    """
    Calcula o resumo do mês anterior e os deltas percentuais/absolutos
    em relação ao mês atual para exibição nos cartões do topo.
    """
    mes_anterior = get_previous_month(mes_ano)
    if not mes_anterior:
        return {"has_prev_data": False, "mes_anterior": "", "mes_anterior_label": ""}

    _, prev_summary = build_monthly_ledger(
        df_receitas,
        df_despesas,
        mes_ano=mes_anterior,
        incluir_proventos=incluir_proventos,
        somente_realizados=somente_realizados,
        reference_date=reference_date,
    )

    if prev_summary["qtd_total"] == 0:
        return {
            "has_prev_data": False,
            "mes_anterior": mes_anterior,
            "mes_anterior_label": format_month_label(mes_anterior),
            "prev_saldo_mes": 0.0,
        }

    def _pct_delta(curr: float, prev: float) -> float | None:
        if prev == 0:
            return None
        return ((curr - prev) / abs(prev)) * 100.0

    return {
        "has_prev_data": True,
        "mes_anterior": mes_anterior,
        "mes_anterior_label": format_month_label(mes_anterior),
        "prev_receitas": prev_summary["total_receitas"],
        "prev_despesas": prev_summary["total_despesas"],
        "prev_saldo_mes": prev_summary["saldo_mes"],
        "delta_receitas_pct": _pct_delta(current_summary["total_receitas"], prev_summary["total_receitas"]),
        "delta_despesas_pct": _pct_delta(current_summary["total_despesas"], prev_summary["total_despesas"]),
        "delta_saldo_abs": current_summary["saldo_mes"] - prev_summary["saldo_mes"],
    }


def get_available_years(
    df_receitas: pd.DataFrame | None,
    df_despesas: pd.DataFrame | None,
    incluir_proventos: bool = False,
) -> list[int]:
    """Retorna lista ordenada decrescente (mais recente primeiro) dos anos disponíveis."""
    meses = get_available_months(df_receitas, df_despesas, incluir_proventos=incluir_proventos)
    anos: set[int] = set()
    for m in meses:
        try:
            anos.add(int(m.split("/")[1]))
        except (IndexError, ValueError):
            continue
    return sorted(anos, reverse=True)


def build_annual_dossier(
    df_receitas: pd.DataFrame | None,
    df_despesas: pd.DataFrame | None,
    ano: int,
    incluir_proventos: bool = False,
    somente_realizados: bool = False,
    reference_date: pd.Timestamp | None = None,
) -> dict:
    """
    Constrói o Dossiê Financeiro Anual consolidado (mês a mês, totais do ano,
    médias mensais, melhor/pior mês e ranking das maiores categorias de gasto).
    """
    meses_rows: list[dict] = []
    despesas_cat_totais: dict[str, float] = {}
    saldo_acumulado_ano = 0.0

    for mes_num in range(1, 13):
        mes_ano = f"{mes_num:02d}/{ano}"
        df_m, sum_m = build_monthly_ledger(
            df_receitas,
            df_despesas,
            mes_ano=mes_ano,
            incluir_proventos=incluir_proventos,
            somente_realizados=somente_realizados,
            reference_date=reference_date,
        )
        if sum_m["qtd_total"] == 0:
            continue

        saldo_acumulado_ano += sum_m["saldo_mes"]
        meses_rows.append(
            {
                "mes_num": mes_num,
                "mes_ano": mes_ano,
                "mes_nome": MESES_PT_BR.get(mes_num, f"{mes_num:02d}"),
                "receitas": sum_m["total_receitas"],
                "despesas": sum_m["total_despesas"],
                "saldo_mes": sum_m["saldo_mes"],
                "saldo_acumulado": saldo_acumulado_ano,
                "percentual_gasto": sum_m["percentual_gasto"],
                "qtd_lancamentos": sum_m["qtd_total"],
            }
        )

        # Acumula gastos por categoria no ano
        if not df_m.empty:
            df_d = df_m[df_m["tipo"] == "Despesa"]
            for cat, grp in df_d.groupby("categoria"):
                despesas_cat_totais[str(cat)] = despesas_cat_totais.get(str(cat), 0.0) + float((-grp["valor_assinado"]).sum())

    if not meses_rows:
        return {
            "ano": ano,
            "df_meses": pd.DataFrame(),
            "top_categorias": [],
            "total_receitas": 0.0,
            "total_despesas": 0.0,
            "saldo_anual": 0.0,
            "media_receitas": 0.0,
            "media_despesas": 0.0,
            "percentual_gasto": 0.0,
            "taxa_poupanca": 0.0,
            "meses_com_dados": 0,
            "meses_positivos": 0,
            "melhor_mes": None,
            "mes_mais_caro": None,
            "status_label": "Sem lançamentos",
            "status_tone": "neutral",
        }

    df_meses = pd.DataFrame(meses_rows)
    total_receitas = float(df_meses["receitas"].sum())
    total_despesas = float(df_meses["despesas"].sum())
    saldo_anual = total_receitas - total_despesas
    n_meses = len(df_meses)
    meses_positivos = int((df_meses["saldo_mes"] >= 0).sum())

    percentual_gasto = (total_despesas / total_receitas * 100.0) if total_receitas > 0 else (100.0 if total_despesas > 0 else 0.0)
    taxa_poupanca = (saldo_anual / total_receitas * 100.0) if total_receitas > 0 else 0.0

    if saldo_anual < 0:
        status_label, status_tone = "No Vermelho", "negative"
    elif percentual_gasto <= 75.0:
        status_label, status_tone = "Saudável", "positive"
    else:
        status_label, status_tone = "Atenção", "warning"

    idx_melhor = df_meses["saldo_mes"].idxmax()
    idx_caro = df_meses["despesas"].idxmax()
    melhor_mes = {
        "mes_nome": df_meses.loc[idx_melhor, "mes_nome"],
        "saldo_mes": float(df_meses.loc[idx_melhor, "saldo_mes"]),
    }
    mes_mais_caro = {
        "mes_nome": df_meses.loc[idx_caro, "mes_nome"],
        "despesas": float(df_meses.loc[idx_caro, "despesas"]),
    }

    top_categorias = []
    for cat, val in sorted(despesas_cat_totais.items(), key=lambda x: x[1], reverse=True)[:5]:
        pct = (val / total_despesas * 100.0) if total_despesas > 0 else 0.0
        top_categorias.append({"categoria": cat, "valor": val, "percentual": pct})

    return {
        "ano": ano,
        "df_meses": df_meses,
        "top_categorias": top_categorias,
        "total_receitas": total_receitas,
        "total_despesas": total_despesas,
        "saldo_anual": saldo_anual,
        "media_receitas": total_receitas / n_meses,
        "media_despesas": total_despesas / n_meses,
        "percentual_gasto": percentual_gasto,
        "taxa_poupanca": taxa_poupanca,
        "meses_com_dados": n_meses,
        "meses_positivos": meses_positivos,
        "melhor_mes": melhor_mes,
        "mes_mais_caro": mes_mais_caro,
        "status_label": status_label,
        "status_tone": status_tone,
    }
