# -*- coding: utf-8 -*-
"""
Router da aba 📥 Ingestão Inteligente & Conciliação de Gastos.

Suporta 3 frentes de entrada com validação anti-DoS/Zip-Bomb:
1. Comprovantes e Prints (OCR Local Tesseract + Fallback Gemini Vision)
2. Arquivos Bancários (.OFX, .CSV, .XLSX, .PDF, .ZIP) com reconciliação B3
3. Open Finance (Pluggy)
E persistência aprovada (Human-in-the-Loop) com deduplicação SHA-256.
"""
from __future__ import annotations

import os
from typing import Any, Dict, List

import pandas as pd
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field

from src.api.auth import require_auth
from src.api.dependencies import df_to_records, load_datasets
from src.services.cache import clear_data_caches
from src.services.data_loader import append_transactions_to_sheets
from src.services.deduplication import identify_duplicates
from src.services.parsers import (
    UI_INSTITUTION_OPTIONS,
    get_institution_guidelines,
    parse_bank_file,
    parse_receipt_file,
)
from src.services.pluggy_service import PluggyService
from src.utils.logger import get_logger
from src.utils.security import redact_secrets, validate_upload_bytes

logger = get_logger("services", "api_importar_gastos")

router = APIRouter(prefix="/api/importar", tags=["importar_gastos"], dependencies=[Depends(require_auth)])

CATEGORIAS_RECEITAS = [
    "Salário",
    "Diárias",
    "Auxílio Saúde",
    "Auxílio Alimentação",
    "Auxílio Transporte",
    "Plantão",
    "Férias",
    "Líquidez investimento",
    "Esquema bancada",
    "Cashback",
    "Juros sobre Capital Próprio",
    "Dividendo EUA",
    "Aluguel Ações BR",
    "Rendimento FII",
    "Frações",
    "Rendimento Renda Fixa",
    "Dividendo BR",
    "Aluguel Ações EUA",
    "Transferência Interna",
    "Outros",
]

CATEGORIAS_DESPESAS = [
    "Combustível",
    "Compras",
    "Condomínio",
    "Delivery comida",
    "Ensinos à Distância",
    "Escola/Faculdade",
    "Estacionamento",
    "Eventos",
    "Games",
    "Hotel",
    "Internet",
    "Lanches",
    "Luz",
    "Medicamentos",
    "Médicos e terapeutas",
    "Pedágio",
    "Presentes",
    "Restaurante",
    "Salão de beleza",
    "Serviços / Manutenção",
    "Streaming",
    "Supermercado",
    "Telefonia",
    "Táxi / Uber",
    "Tributo",
    "Vestuário",
    "Água",
    "Transferência Interna",
    "Outros",
]

CATEGORIAS_PADRAO = sorted(list(set(CATEGORIAS_RECEITAS + CATEGORIAS_DESPESAS)))

CONTAS_CREDITADAS_PADRAO = [
    "Inter",
    "Sicredi",
    "C6",
    "XP",
    "Vuon Card",
    "99 Pay",
    "Mercado Pago",
    "Conta corrente",
    "Cartão de crédito",
    "Cartão de loja / Carnê",
    "Nubank",
    "Outros",
    "",
]

CONTAS_DEBITADAS_PADRAO = [
    "Cartão de crédito",
    "Vuon Card",
    "Cartão de loja / Carnê",
    "Conta corrente",
    "99 Pay",
    "Mercado Pago",
    "Sicredi",
    "Inter",
    "C6",
    "XP",
    "Nubank",
    "Outros",
    "",
]

FIXO_VARIAVEL_OPCOES = ["Variável", "Fixo"]
ESSENCIAL_OPCOES = ["Essencial", "Não essencial"]

STAGING_COLS = [
    "Importar",
    "Status",
    "Data",
    "Descricao",
    "Valor",
    "Tipo",
    "Categoria",
    "Conta creditada",
    "Conta debitada",
    "Fixo vs. Variável",
    "Essencial vs. Não Essencial",
    "Hash",
]


class PluggyFetchPayload(BaseModel):
    from_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    to_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")


class CommitPayload(BaseModel):
    rows: List[Dict[str, Any]] = Field(default_factory=list)


def _build_existing_pool() -> pd.DataFrame:
    datasets = load_datasets()
    existentes_list = []

    df_desp = datasets["df_despesas"]
    if not df_desp.empty:
        df_d = df_desp.rename(
            columns={"Gasto em": "Data", "gasto_em": "Data", "Nome": "Descricao", "nome": "Descricao", "valor": "Valor"}
        )
        if "Valor" in df_d.columns:
            existentes_list.append(df_d.dropna(subset=["Valor"]))

    df_rec = datasets["df_receitas"]
    if not df_rec.empty:
        df_r = df_rec.rename(
            columns={"Recebido em": "Data", "recebido_em": "Data", "Nome": "Descricao", "nome": "Descricao", "valor": "Valor"}
        )
        if "Valor" in df_r.columns:
            existentes_list.append(df_r.dropna(subset=["Valor"]))

    return pd.concat(existentes_list, ignore_index=True) if existentes_list else pd.DataFrame()


def _normalize_staging_df(df_novos: pd.DataFrame, df_existentes: pd.DataFrame) -> pd.DataFrame:
    if df_novos.empty:
        return pd.DataFrame(columns=STAGING_COLS)
    df = df_novos.copy()
    if "Conta creditada" not in df.columns:
        df["Conta creditada"] = df.apply(
            lambda r: r.get("Conta debitada", "") if r.get("Tipo") == "Receita" else "",
            axis=1,
        )
    if "Conta debitada" not in df.columns and "Forma_Pagamento" in df.columns:
        df["Conta debitada"] = df["Forma_Pagamento"]
    if "Fixo vs. Variável" not in df.columns:
        df["Fixo vs. Variável"] = "Variável"
    if "Essencial vs. Não Essencial" not in df.columns:
        df["Essencial vs. Não Essencial"] = "Essencial"

    df = identify_duplicates(df, df_existentes)
    for col in STAGING_COLS:
        if col not in df.columns:
            df[col] = True if col == "Importar" else ""
    return df[STAGING_COLS].drop_duplicates(subset=["Hash"], keep="last")


def _reconcile_b3(df_combined: pd.DataFrame, df_existentes: pd.DataFrame) -> pd.DataFrame:
    if df_combined.empty:
        return df_combined
    pool_parts = [df_combined]
    if df_existentes is not None and not df_existentes.empty:
        pool_parts.append(df_existentes)
    reference_pool = pd.concat(pool_parts, ignore_index=True)

    if "Descricao" not in reference_pool.columns:
        return df_combined

    b3_tickers = reference_pool[
        (reference_pool.get("Tipo", "Receita") == "Receita")
        & (reference_pool["Descricao"].astype(str).str.contains(r"^[A-Z]{4}[0-9]{1,2}\s*-", regex=True, na=False))
    ]
    if b3_tickers.empty:
        return df_combined

    df_out = df_combined.copy()
    for idx, row in df_out.iterrows():
        d_text = str(row.get("Descricao", "")).lower()
        if "nota de aluguel" not in d_text:
            continue
        dt_val = row.get("Data")
        v_val = float(row.get("Valor", 0.0) or 0.0)
        same_date_b3 = b3_tickers[b3_tickers["Data"] == dt_val]
        if not same_date_b3.empty:
            df_out.at[idx, "Importar"] = False
            df_out.at[idx, "Status"] = "🔄 B3 Detalhado"
        else:
            same_val_b3 = b3_tickers[abs(b3_tickers["Valor"].astype(float) - v_val) < 0.001]
            if not same_val_b3.empty:
                df_out.at[idx, "Descricao"] = same_val_b3.iloc[0]["Descricao"]
                df_out.at[idx, "Status"] = "✨ Enriquecido B3"
    return df_out


@router.get("/options")
def api_importar_options() -> Dict[str, Any]:
    """Retorna instituições suportadas, diretrizes, categorias, contas e status Pluggy."""
    institutions = [
        {"label": label, "key": key, "guideline": get_institution_guidelines(key)}
        for label, key in UI_INSTITUTION_OPTIONS
    ]
    pluggy_configured = bool(
        os.getenv("PLUGGY_CLIENT_ID", "").strip() and os.getenv("PLUGGY_CLIENT_SECRET", "").strip()
    )
    return {
        "institutions": institutions,
        "categorias_receitas": CATEGORIAS_RECEITAS,
        "categorias_despesas": CATEGORIAS_DESPESAS,
        "categorias_padrao": CATEGORIAS_PADRAO,
        "contas_creditadas": CONTAS_CREDITADAS_PADRAO,
        "contas_debitadas": CONTAS_DEBITADAS_PADRAO,
        "fixo_variavel": FIXO_VARIAVEL_OPCOES,
        "essencial": ESSENCIAL_OPCOES,
        "pluggy_configured": pluggy_configured,
    }


@router.post("/parse-receipts")
async def api_importar_parse_receipts(
    files: List[UploadFile] = File(...),
    institution_key: str = Form(default="generic"),
) -> Dict[str, Any]:
    """Processa imagens/PDFs de comprovantes via OCR Local Tesseract / Fallback Gemini Vision."""
    if not files:
        raise HTTPException(status_code=400, detail="Nenhum arquivo enviado.")

    all_extracted = []
    errors: List[str] = []

    for upload in files:
        fname = upload.filename or "comprovante.png"
        try:
            raw_bytes = await upload.read()
            safe_bytes = validate_upload_bytes(
                raw_bytes,
                filename=fname,
                allowed_extensions=[".png", ".jpg", ".jpeg", ".webp", ".pdf"],
            )
            mime_type = upload.content_type or ("application/pdf" if fname.lower().endswith(".pdf") else "image/png")
            df_parsed = parse_receipt_file(
                file_bytes=safe_bytes,
                filename=fname,
                institution_key=institution_key,
                mime_type=mime_type,
            )
            if not df_parsed.empty:
                all_extracted.append(df_parsed)
        except Exception as exc:
            errors.append(f"{fname}: {redact_secrets(exc)}")

    if not all_extracted:
        return {"count": 0, "rows": [], "errors": errors}

    df_existentes = _build_existing_pool()
    df_norm = _normalize_staging_df(pd.concat(all_extracted, ignore_index=True), df_existentes)
    return {"count": int(len(df_norm)), "rows": df_to_records(df_norm), "errors": errors}


@router.post("/parse-bank-files")
async def api_importar_parse_bank_files(
    files: List[UploadFile] = File(...),
    institution_key: str = Form(default="generic"),
) -> Dict[str, Any]:
    """Decodifica extratos .OFX/.CSV/.XLSX/.PDF/.ZIP e aplica deduplicação + reconciliação B3."""
    if not files:
        raise HTTPException(status_code=400, detail="Nenhum arquivo enviado.")

    all_extracted = []
    errors: List[str] = []

    for upload in files:
        fname = upload.filename or "extrato.csv"
        try:
            raw_bytes = await upload.read()
            safe_bytes = validate_upload_bytes(
                raw_bytes,
                filename=fname,
                allowed_extensions=[".ofx", ".csv", ".xlsx", ".xls", ".pdf", ".txt", ".zip"],
            )
            df_parsed = parse_bank_file(
                file_bytes=safe_bytes,
                filename=fname,
                institution_key=institution_key,
            )
            if not df_parsed.empty:
                all_extracted.append(df_parsed)
        except Exception as exc:
            errors.append(f"{fname}: {redact_secrets(exc)}")

    if not all_extracted:
        return {"count": 0, "rows": [], "errors": errors}

    df_existentes = _build_existing_pool()
    df_norm = _normalize_staging_df(pd.concat(all_extracted, ignore_index=True), df_existentes)
    df_reconciled = _reconcile_b3(df_norm, df_existentes)
    return {"count": int(len(df_reconciled)), "rows": df_to_records(df_reconciled), "errors": errors}


@router.post("/pluggy-fetch")
def api_importar_pluggy_fetch(payload: PluggyFetchPayload) -> Dict[str, Any]:
    """Busca transações via Open Finance (Pluggy) no intervalo informado."""
    try:
        pluggy = PluggyService()
        df_pluggy = pluggy.fetch_transactions(from_date=payload.from_date, to_date=payload.to_date)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Erro ao consultar Open Finance Pluggy: {redact_secrets(exc)}")

    if df_pluggy is None or df_pluggy.empty:
        return {"count": 0, "rows": [], "errors": []}

    df_existentes = _build_existing_pool()
    df_norm = _normalize_staging_df(df_pluggy, df_existentes)
    return {"count": int(len(df_norm)), "rows": df_to_records(df_norm), "errors": []}


@router.post("/commit")
def api_importar_commit(payload: CommitPayload) -> Dict[str, Any]:
    """Grava as transações aprovadas no Google Sheets (por ano) e sincroniza o SQLite local."""
    selected = [r for r in payload.rows if r.get("Importar") is True]
    if not selected:
        raise HTTPException(status_code=400, detail="Nenhuma linha marcada para importação.")

    df_to_save = pd.DataFrame(selected)
    if "Data" in df_to_save.columns:
        df_to_save["Data"] = df_to_save["Data"].astype(str)

    try:
        res = append_transactions_to_sheets(df_to_save)
        clear_data_caches()
        saved_hashes = [str(r.get("Hash", "")) for r in selected if r.get("Hash")]
        return {
            "ok": True,
            "despesas": int(res.get("despesas", 0)),
            "receitas": int(res.get("receitas", 0)),
            "errors": [redact_secrets(e) for e in res.get("errors", [])],
            "saved_hashes": saved_hashes,
        }
    except Exception as exc:
        safe_err = redact_secrets(exc)
        logger.error(f"API Importar: erro ao gravar transações: {safe_err}")
        raise HTTPException(status_code=500, detail=f"Erro ao salvar lançamentos: {safe_err}")
