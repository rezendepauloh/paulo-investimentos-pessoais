# -*- coding: utf-8 -*-
"""
Router de Tarefas Assíncronas e Server-Sent Events (SSE).

Substitui o polling via `@st.fragment` (`status_banner.py`) por streaming SSE
em tempo real integrado ao gerenciador `src/services/async_tasks.py`.
"""
from __future__ import annotations

import asyncio
import json
import time
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

from src.api.auth import require_auth
from src.services.async_tasks import get_task_state, start_background_task
from src.services.cache import clear_data_caches
from src.services.data_loader import (
    sync_fundamental_data_from_yfinance,
    sync_google_sheets_to_sqlite,
)
from src.utils.logger import get_logger
from src.utils.security import redact_secrets

logger = get_logger("services", "api_tasks")

router = APIRouter(prefix="/api/tasks", tags=["tasks"], dependencies=[Depends(require_auth)])

TRACKED_TASKS: List[Dict[str, str]] = [
    {
        "id": "calculo_performance",
        "title": "🤖 Reconstrução de Rentabilidade & Benchmarks em Segundo Plano",
        "info": "O cálculo da série histórica e consulta ao Banco Central está rodando em segundo plano.",
    },
    {
        "id": "sync_sheets_background",
        "title": "🔄 Sincronização do Google Sheets em Segundo Plano",
        "info": "Os dados das planilhas estão sendo atualizados no SQLite local em segundo plano.",
    },
    {
        "id": "sync_fundamentalista",
        "title": "📊 Atualização Fundamentalista (Yahoo Finance)",
        "info": "Os indicadores contábeis estão sendo coletados e salvos no SQLite local.",
    },
]


def build_tasks_snapshot() -> Dict[str, Any]:
    """Constrói snapshot serializável em JSON de todas as tarefas monitoradas."""
    items: List[Dict[str, Any]] = []
    any_running = False
    now = time.time()

    for meta in TRACKED_TASKS:
        state = get_task_state(meta["id"])
        running = bool(state.get("running", False))
        if running:
            any_running = True

        start_t = float(state.get("start_time") or 0.0)
        end_t = float(state.get("end_time") or 0.0)
        elapsed = 0.0
        if start_t > 0:
            elapsed = round((now if running else (end_t or now)) - start_t, 2)

        raw_logs = state.get("logs") or []
        safe_logs = [redact_secrets(line) for line in raw_logs[-20:]]
        safe_error = redact_secrets(state["error"]) if state.get("error") else None

        items.append(
            {
                "id": meta["id"],
                "title": meta["title"],
                "info": meta["info"],
                "status": state.get("status", "idle"),
                "running": running,
                "elapsed_seconds": max(0.0, elapsed),
                "logs": safe_logs,
                "error": safe_error,
            }
        )

    return {
        "any_running": any_running,
        "timestamp": int(now),
        "tasks": items,
    }


@router.get("/status")
def api_tasks_status() -> Dict[str, Any]:
    """Retorna o estado instantâneo das tarefas assíncronas em background."""
    return build_tasks_snapshot()


@router.get("/stream")
async def api_tasks_stream(request: Request) -> StreamingResponse:
    """
    Canal Server-Sent Events (SSE) que transmite atualizações das tarefas
    em segundo plano sem exigir polling constante no navegador.
    """

    async def event_generator():
        last_payload = ""
        ticks_since_send = 0
        while True:
            if await request.is_disconnected():
                break

            snapshot = build_tasks_snapshot()
            payload = json.dumps(snapshot, ensure_ascii=False)

            if payload != last_payload or ticks_since_send >= 10:
                last_payload = payload
                ticks_since_send = 0
                yield f"event: tasks\ndata: {payload}\n\n"
            else:
                ticks_since_send += 1

            interval = 1.2 if snapshot["any_running"] else 3.0
            await asyncio.sleep(interval)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


def _run_sync_sheets_job() -> bool:
    sync_google_sheets_to_sqlite()
    clear_data_caches()
    return True


def _run_sync_fundamentalista_job() -> bool:
    return bool(sync_fundamental_data_from_yfinance())


@router.post("/sync-sheets")
def api_trigger_sync_sheets() -> Dict[str, Any]:
    """Dispara a sincronização Google Sheets -> SQLite em segundo plano."""
    started = start_background_task(
        "sync_sheets_background",
        _run_sync_sheets_job,
        task_label="Sincronização Google Sheets",
    )
    logger.info(f"API Tasks: sync_sheets_background disparada={started}")
    return {"started": started, "task_id": "sync_sheets_background", "snapshot": build_tasks_snapshot()}


@router.post("/sync-fundamentalista")
def api_trigger_sync_fundamentalista() -> Dict[str, Any]:
    """Dispara a sincronização de dados fundamentalistas via Yahoo Finance em segundo plano."""
    started = start_background_task(
        "sync_fundamentalista",
        _run_sync_fundamentalista_job,
        task_label="Sincronização Fundamentalista (Yahoo Finance)",
    )
    logger.info(f"API Tasks: sync_fundamentalista disparada={started}")
    return {"started": started, "task_id": "sync_fundamentalista", "snapshot": build_tasks_snapshot()}
