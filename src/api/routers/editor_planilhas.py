# -*- coding: utf-8 -*-
"""
Router da aba 📝 Editor de Planilhas & SQLite (sincronização bidirecional).
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from src.api.auth import require_auth
from src.api.dependencies import df_to_records
from src.api.routers.importar_gastos import (
    CATEGORIAS_DESPESAS,
    CATEGORIAS_RECEITAS,
    CONTAS_CREDITADAS_PADRAO,
    CONTAS_DEBITADAS_PADRAO,
    ESSENCIAL_OPCOES,
    FIXO_VARIAVEL_OPCOES,
)
from src.services.cache import clear_all_caches
from src.services.data_loader import (
    clean_currency,
    get_all_editable_spreadsheets,
    load_sheet_data,
    sync_google_sheets_to_sqlite,
    update_worksheet_from_dataframe,
)
from src.utils.logger import get_logger
from src.utils.security import redact_secrets, validate_spreadsheet_id

logger = get_logger("services", "api_editor_planilhas")

router = APIRouter(prefix="/api/editor", tags=["editor_planilhas"], dependencies=[Depends(require_auth)])

DEFAULT_COLUMNS_BY_TAB = {
    "Despesas": [
        "Nome",
        "Valor",
        "Categoria",
        "Conta debitada",
        "Fixo vs. Variável",
        "Essencial vs. Não Essencial",
        "Gasto em",
        "Dias até",
        "Tipo de Cobrança",
    ],
    "Receitas": [
        "Nome",
        "Valor",
        "Categoria",
        "Conta creditada",
        "Recebido em",
        "Dias até",
    ],
    "Ordens": [
        "data envio",
        "Compra/Venda",
        "Papel",
        "Qtd Executada",
        "Preço médio",
        "Total líquido",
        "Moeda",
        "Tipo",
        "Total",
        "Corretagem",
        "Preço médio + corretagem",
        "Cód. Cliente",
        "Setor Econômico",
        "Indexador",
        "Taxa Indexador",
    ],
}

OPERACOES_ORDENS = ["COMPRA", "VENDA", "DESDOBRAMENTO", "BONIFICACAO", "AMORTIZACAO"]
MOEDAS_ORDENS = ["BRL", "USD"]


class SaveSheetPayload(BaseModel):
    spreadsheet_id: str
    worksheet_name: str
    columns: List[str] = Field(default_factory=list)
    rows: List[Dict[str, Any]] = Field(default_factory=list)


def _validate_target_sheet(spreadsheet_id: str, worksheet_name: str) -> Dict[str, Any]:
    try:
        clean_id = validate_spreadsheet_id(spreadsheet_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    editable = get_all_editable_spreadsheets()
    for sheet in editable:
        if sheet.get("spreadsheet_id") == clean_id and worksheet_name in sheet.get("tabs", []):
            return sheet
    raise HTTPException(status_code=403, detail="Planilha ou aba fora da lista de planilhas configuradas no .env.")


@router.get("/spreadsheets")
def api_editor_spreadsheets() -> Dict[str, Any]:
    """Retorna todas as planilhas e abas editáveis configuradas no ambiente."""
    return {
        "spreadsheets": get_all_editable_spreadsheets(),
        "options": {
            "categorias_receitas": CATEGORIAS_RECEITAS,
            "categorias_despesas": CATEGORIAS_DESPESAS,
            "contas_debitadas": CONTAS_DEBITADAS_PADRAO,
            "contas_creditadas": CONTAS_CREDITADAS_PADRAO,
            "fixo_variavel": FIXO_VARIAVEL_OPCOES,
            "essencial": ESSENCIAL_OPCOES,
            "operacoes_ordens": OPERACOES_ORDENS,
            "moedas": MOEDAS_ORDENS,
        },
    }


@router.get("/sheet")
def api_editor_get_sheet(
    spreadsheet_id: str = Query(...),
    worksheet_name: str = Query(...),
    reload: bool = Query(default=False),
) -> Dict[str, Any]:
    """Carrega os dados brutos e normalizados de uma aba do Google Sheets para edição inline."""
    sheet_meta = _validate_target_sheet(spreadsheet_id, worksheet_name)

    if reload:
        try:
            load_sheet_data.clear()
        except Exception:
            pass

    try:
        df_raw = load_sheet_data(sheet_meta["spreadsheet_id"], worksheet_name)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Erro ao ler planilha do Google Sheets: {redact_secrets(exc)}")

    if df_raw is None or df_raw.empty:
        cols = DEFAULT_COLUMNS_BY_TAB.get(worksheet_name, ["Nome", "Valor"])
        df_edit = pd.DataFrame(columns=cols)
    else:
        df_edit = df_raw.copy()
        for col in df_edit.columns:
            c_low = col.lower()
            if any(term in c_low for term in ("valor", "total", "preço", "preco", "corretagem", "qtd", "taxa")):
                df_edit[col] = df_edit[col].apply(clean_currency)

    val_col = "Valor" if "Valor" in df_edit.columns else ("Total líquido" if "Total líquido" in df_edit.columns else None)
    total_val = float(df_edit[val_col].sum()) if val_col and not df_edit.empty else 0.0

    rows = df_to_records(df_edit)
    for idx, row in enumerate(rows):
        row["_row_id"] = idx + 1

    return {
        "sheet": sheet_meta,
        "worksheet_name": worksheet_name,
        "columns": list(df_edit.columns),
        "rows": rows,
        "summary": {
            "total_rows": len(rows),
            "total_value": round(total_val, 2),
            "unique_categories": int(df_edit["Categoria"].nunique()) if "Categoria" in df_edit.columns and not df_edit.empty else 0,
            "unique_assets": int(df_edit["Papel"].nunique()) if "Papel" in df_edit.columns and not df_edit.empty else 0,
        },
    }


@router.put("/sheet")
def api_editor_save_sheet(payload: SaveSheetPayload) -> Dict[str, Any]:
    """Grava alterações da tabela editada no Google Sheets (anti-Formula Injection) e sincroniza SQLite."""
    sheet_meta = _validate_target_sheet(payload.spreadsheet_id, payload.worksheet_name)
    cols = [c for c in payload.columns if c and c != "_row_id"]
    if not cols:
        cols = DEFAULT_COLUMNS_BY_TAB.get(payload.worksheet_name, [])

    clean_rows = [{k: v for k, v in row.items() if k != "_row_id"} for row in payload.rows]
    df_to_save = pd.DataFrame(clean_rows, columns=cols) if cols else pd.DataFrame(clean_rows)

    try:
        update_worksheet_from_dataframe(sheet_meta["spreadsheet_id"], payload.worksheet_name, df_to_save)
        clear_all_caches()
        sync_google_sheets_to_sqlite()
        now_str = datetime.now().strftime("%H:%M:%S")
        logger.info(
            f"API Editor: '{sheet_meta['title']}' ({payload.worksheet_name}) salva com {len(df_to_save)} registros."
        )
        return {
            "ok": True,
            "saved_rows": int(len(df_to_save)),
            "saved_at": now_str,
            "message": f"Planilha '{sheet_meta['title']}' (Aba '{payload.worksheet_name}') e SQLite atualizados às {now_str} ({len(df_to_save)} registros)!",
        }
    except Exception as exc:
        safe_err = redact_secrets(exc)
        logger.error(f"API Editor: erro ao salvar planilha: {safe_err}")
        raise HTTPException(status_code=500, detail=f"Erro ao salvar alterações: {safe_err}")
