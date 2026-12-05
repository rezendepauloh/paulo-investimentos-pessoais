# -*- coding: utf-8 -*-
"""
Aba: Mural Financeiro da Casa
Painel objetivo mês a mês com tabela de visualização (somente leitura) de receitas,
despesas, categorias e saldo acumulado linha a linha, comparativo mensal e meta do casal.
"""
from __future__ import annotations

import streamlit as st
import streamlit.components.v1 as components
import pandas as pd

from src.services.monthly_ledger import (
    build_annual_dossier,
    build_monthly_ledger,
    compute_previous_month_comparison,
    format_month_label,
    get_available_months,
    get_available_years,
)
from src.utils.formatting import format_number
from src.utils.logger import get_logger
from src.utils.security import sanitize_html

logger = get_logger("tabs", "mural_financeiro")


def _format_signed_brl(val: float, is_receita: bool | None = None, mask_privacy: bool = False) -> str:
    """
    Formata valor em BRL PT-BR com sinal explícito '+' ou '-'.
    Quando is_receita é informado (coluna Valor), força '+' para receita e '-' para despesa.
    Quando is_receita é None (coluna Saldo), exibe '-' apenas se negativo.
    """
    if mask_privacy:
        if is_receita is True:
            return "+ R$ ••••••"
        if is_receita is False:
            return "- R$ ••••••"
        return "R$ ••••••"

    abs_fmt = format_number(abs(float(val)), is_currency=True, currency="BRL")
    if is_receita is True:
        return f"+ {abs_fmt}" if val >= 0 else f"- {abs_fmt}"
    if is_receita is False:
        return f"- {abs_fmt}" if val <= 0 else f"+ {abs_fmt}"

    if val < 0:
        return f"- {abs_fmt}"
    return abs_fmt


def _format_delta_html(
    delta_pct: float | None,
    prev_label: str,
    higher_is_better: bool = True,
    mask_privacy: bool = False,
) -> str:
    """Renderiza linha discreta de comparativo percentual contra o mês anterior."""
    if delta_pct is None or not prev_label:
        return ""
    if mask_privacy:
        return f'<div style="font-size: 11.5px; color: #9ca3af; margin-top: 4px;">•••% vs {sanitize_html(prev_label)}</div>'

    is_up = delta_pct >= 0
    arrow = "↑" if is_up else "↓"
    is_good = is_up if higher_is_better else (not is_up)
    color = "#00e676" if is_good else "#ff5252"
    pct_str = f"{abs(delta_pct):.1f}%".replace(".", ",")
    return (
        f'<div style="font-size: 11.5px; color: {color}; font-weight: 600; margin-top: 4px;">'
        f'{arrow} {pct_str} vs {sanitize_html(prev_label)}'
        f'</div>'
    )


def _render_goal_progress_bar(
    summary: dict,
    meta_modo: str,
    meta_poupanca_pct: int,
    teto_gastos_manual: float,
    mask_privacy: bool = False,
) -> None:
    """Renderiza barra limpa de progresso da Meta de Poupança ou Teto Mensal de Gastos."""
    if meta_modo == "Desativada":
        return

    total_rec = float(summary.get("total_receitas", 0.0))
    total_desp = float(summary.get("total_despesas", 0.0))

    if meta_modo == "Meta de Poupança (% da renda)":
        if total_rec <= 0:
            st.caption("🎯 Meta de Poupança ativa — adicione receitas no mês para calcular o teto automático.")
            return
        teto = total_rec * (1.0 - (meta_poupanca_pct / 100.0))
        titulo = f"🎯 Teto de Gastos (Meta: poupar {meta_poupanca_pct}% da renda)"
    else:
        teto = float(teto_gastos_manual or 0.0)
        if teto <= 0:
            return
        titulo = "🎯 Teto Mensal de Gastos do Casal"

    pct_usado = (total_desp / teto) * 100.0 if teto > 0 else 0.0
    pct_bar = min(100.0, max(0.0, pct_usado))
    restante = teto - total_desp

    if pct_usado <= 75.0:
        bar_color = "#00e676"
    elif pct_usado < 100.0:
        bar_color = "#facc15"
    else:
        bar_color = "#ff5252"

    desp_fmt = format_number(total_desp, is_currency=True, currency="BRL", mask_privacy=mask_privacy)
    teto_fmt = format_number(teto, is_currency=True, currency="BRL", mask_privacy=mask_privacy)
    rest_abs_fmt = format_number(abs(restante), is_currency=True, currency="BRL", mask_privacy=mask_privacy)
    pct_txt = "•••%" if mask_privacy else f"{pct_usado:.1f}%".replace(".", ",")

    if restante >= 0:
        status_right = f"Restam {rest_abs_fmt}"
    else:
        status_right = f"Excedido em {rest_abs_fmt}"

    st.markdown(
        f"""
        <div style="background: #1a1d24; border: 1px solid rgba(255, 255, 255, 0.08); border-radius: 12px; padding: 14px 18px; margin-bottom: 16px;">
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; flex-wrap: wrap; gap: 8px;">
                <span style="font-weight: 600; font-size: 13.5px; color: #f3f4f6;">{sanitize_html(titulo)}</span>
                <span style="font-family: 'JetBrains Mono', monospace; font-size: 13px; color: {bar_color}; font-weight: 600;">
                    {sanitize_html(pct_txt)} ({sanitize_html(desp_fmt)} / {sanitize_html(teto_fmt)}) · {sanitize_html(status_right)}
                </span>
            </div>
            <div style="width: 100%; height: 8px; background: rgba(255, 255, 255, 0.08); border-radius: 999px; overflow: hidden;">
                <div style="width: {pct_bar:.1f}%; height: 100%; background: {bar_color}; border-radius: 999px; transition: width 0.3s ease;"></div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def build_mural_table_html(
    df_ledger: pd.DataFrame,
    summary: dict,
    mes_label: str,
    mask_privacy: bool = False,
) -> str:
    """
    Gera o HTML completo (isolado para components.html) da tabela de visualização
    do Mural Financeiro no mesmo estilo visual do cronograma de editais:
    tema escuro, fontes Outfit + JetBrains Mono, ordenação por coluna,
    redimensionamento drag-and-drop e auto-resize do iframe.
    """
    html_rows: list[str] = []

    saldo_inicial = float(summary.get("saldo_inicial", 0.0))
    if abs(saldo_inicial) > 1e-9:
        si_str = sanitize_html(_format_signed_brl(saldo_inicial, is_receita=None, mask_privacy=mask_privacy))
        si_class = "saldo-pos" if saldo_inicial >= 0 else "saldo-neg"
        html_rows.append(
            f'<tr class="row-opening" data-fixed="true">'
            f'<td data-sort="0000-00-00_00000">'
            f'<div class="item-cell">'
            f'<span class="type-dot dot-neutral"></span>'
            f'<span class="date-tag">Início</span>'
            f'<span class="item-name" style="color: #94a3b8;">Saldo Inicial / Caixa Anterior</span>'
            f'</div>'
            f'</td>'
            f'<td class="num-col" style="color: #94a3b8;" data-sort="{saldo_inicial:.2f}">—</td>'
            f'<td data-sort="00_abertura"><span class="cat-badge">Abertura</span></td>'
            f'<td class="num-col {si_class}" data-sort="{saldo_inicial:.2f}">{si_str}</td>'
            f'</tr>'
        )

    for seq_idx, row in df_ledger.iterrows():
        is_rec = row["tipo"] == "Receita"
        val_assinado = float(row["valor_assinado"])
        saldo_val = float(row["saldo"])
        is_realizado = bool(row.get("realizado", True))

        safe_data = sanitize_html(row["data_fmt"])
        safe_desc = sanitize_html(row["descricao"])
        safe_cat = sanitize_html(row["categoria"])
        safe_data_iso = sanitize_html(row["data_iso"])

        val_str = sanitize_html(_format_signed_brl(val_assinado, is_receita=is_rec, mask_privacy=mask_privacy))
        saldo_str = sanitize_html(_format_signed_brl(saldo_val, is_receita=None, mask_privacy=mask_privacy))

        val_class = "val-pos" if val_assinado >= 0 else "val-neg"
        saldo_class = "saldo-pos" if saldo_val >= 0 else "saldo-neg"
        row_type_class = "row-receita" if is_rec else "row-despesa"
        dot_class = "dot-pos" if is_rec else "dot-neg"
        previsto_badge = '<span class="previsto-tag">Previsto</span>' if not is_realizado else ""

        # Chaves de ordenação determinísticas para JS
        sort_desc = sanitize_html(f"{safe_data_iso}_{seq_idx + 1:05d}")
        sort_cat = sanitize_html(str(row["categoria"]).lower())

        html_rows.append(
            f'<tr class="{row_type_class}">'
            f'<td data-sort="{sort_desc}">'
            f'<div class="item-cell">'
            f'<span class="type-dot {dot_class}"></span>'
            f'<span class="date-tag">{safe_data}</span>'
            f'<span class="item-name">{safe_desc}</span>'
            f'{previsto_badge}'
            f'</div>'
            f'</td>'
            f'<td class="num-col {val_class}" data-sort="{val_assinado:.2f}">{val_str}</td>'
            f'<td data-sort="{sort_cat}"><span class="cat-badge">{safe_cat}</span></td>'
            f'<td class="num-col {saldo_class}" data-sort="{saldo_val:.2f}">{saldo_str}</td>'
            f'</tr>'
        )

    saldo_final = float(summary.get("saldo_final", 0.0))
    saldo_final_str = sanitize_html(_format_signed_brl(saldo_final, is_receita=None, mask_privacy=mask_privacy))
    saldo_final_class = "saldo-pos" if saldo_final >= 0 else "saldo-neg"
    qtd_total = int(summary.get("qtd_total", len(df_ledger)))
    qtd_rec = int(summary.get("qtd_receitas", 0))
    qtd_desp = int(summary.get("qtd_despesas", 0))
    safe_mes_label = sanitize_html(mes_label)

    tfoot_html = (
        f'<tfoot>'
        f'<tr class="footer-row">'
        f'<td>Fechamento — {safe_mes_label} <span class="footer-meta">({qtd_total} lançamentos: {qtd_rec} entrada(s), {qtd_desp} saída(s))</span></td>'
        f'<td class="num-col footer-meta">—</td>'
        f'<td class="footer-meta">Saldo Final</td>'
        f'<td class="num-col {saldo_final_class}" style="font-size: 15px;">{saldo_final_str}</td>'
        f'</tr>'
        f'</tfoot>'
    )

    return f"""
    <!DOCTYPE html>
    <html lang="pt-BR">
    <head>
      <meta charset="utf-8">
      <link href="https://fonts.googleapis.com/css2?family=Outfit:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap" rel="stylesheet">
      <style>
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{
          background-color: transparent;
          color: #f3f4f6;
          font-family: 'Outfit', sans-serif;
          font-size: 14px;
          overflow-x: auto;
        }}
        .table-container {{
          border: 1px solid rgba(255, 255, 255, 0.08);
          border-radius: 10px;
          overflow: hidden;
          background: #11141b;
          width: 100%;
        }}
        table {{
          width: 100%;
          border-collapse: collapse;
          text-align: left;
        }}
        thead tr {{
          background: #1a1e27;
          color: #94a3b8;
          border-bottom: 1px solid rgba(255, 255, 255, 0.08);
        }}
        th {{
          padding: 13px 16px;
          font-weight: 600;
          font-size: 13px;
          letter-spacing: 0.3px;
          user-select: none;
          position: relative;
          cursor: pointer;
          overflow: visible;
          white-space: nowrap;
        }}
        th:hover {{
          color: #00e676;
        }}
        th.num-col {{
          text-align: right;
        }}
        td {{
          padding: 11px 16px;
          border-bottom: 1px solid rgba(255, 255, 255, 0.04);
          vertical-align: middle;
          word-break: break-word;
        }}
        tbody tr:hover td {{
          background: rgba(255, 255, 255, 0.03);
        }}
        tbody tr.row-receita {{
          background: rgba(0, 230, 118, 0.025);
        }}
        tbody tr.row-opening {{
          background: rgba(148, 163, 184, 0.05);
        }}
        .item-cell {{
          display: flex;
          align-items: center;
          gap: 10px;
          flex-wrap: wrap;
        }}
        .type-dot {{
          width: 7px;
          height: 7px;
          border-radius: 50%;
          flex-shrink: 0;
        }}
        .dot-pos {{
          background: #00e676;
          box-shadow: 0 0 8px rgba(0, 230, 118, 0.55);
        }}
        .dot-neg {{
          background: #ff5252;
          box-shadow: 0 0 6px rgba(255, 82, 82, 0.4);
        }}
        .dot-neutral {{
          background: #94a3b8;
        }}
        .date-tag {{
          font-family: 'JetBrains Mono', monospace;
          font-size: 12px;
          color: #94a3b8;
          background: rgba(148, 163, 184, 0.1);
          border: 1px solid rgba(148, 163, 184, 0.16);
          border-radius: 5px;
          padding: 2px 6px;
          flex-shrink: 0;
        }}
        .previsto-tag {{
          font-size: 11px;
          font-weight: 600;
          color: #facc15;
          background: rgba(250, 204, 21, 0.12);
          border: 1px solid rgba(250, 204, 21, 0.3);
          border-radius: 5px;
          padding: 1px 6px;
          flex-shrink: 0;
        }}
        .item-name {{
          font-weight: 500;
          color: #f3f4f6;
        }}
        .num-col {{
          text-align: right;
          font-family: 'JetBrains Mono', monospace;
          font-size: 13.5px;
          white-space: nowrap;
        }}
        .val-pos {{
          color: #00e676;
          font-weight: 600;
        }}
        .val-neg {{
          color: #ff5252;
          font-weight: 600;
        }}
        .saldo-pos {{
          color: #e2e8f0;
          font-weight: 600;
        }}
        .saldo-neg {{
          color: #ff5252;
          font-weight: 700;
        }}
        .cat-badge {{
          display: inline-block;
          padding: 3px 10px;
          border-radius: 999px;
          font-size: 12px;
          font-weight: 500;
          color: #cbd5e1;
          background: #1e2430;
          border: 1px solid rgba(255, 255, 255, 0.08);
          white-space: nowrap;
        }}
        .footer-row td {{
          background: #171b24;
          border-top: 1px solid rgba(255, 255, 255, 0.1);
          border-bottom: none;
          font-weight: 700;
          color: #ffffff;
          padding: 13px 16px;
        }}
        .footer-meta {{
          font-weight: 400;
          color: #94a3b8;
          font-size: 12.5px;
        }}
        .sort-icon {{
          opacity: 0.45;
          font-size: 11px;
          margin-left: 4px;
        }}
        .resizer {{
          position: absolute;
          top: 0;
          right: -3px;
          width: 8px;
          cursor: col-resize;
          user-select: none;
          height: 100%;
          z-index: 99;
        }}
        .resizer:hover, .resizing {{
          background: #00e676;
        }}
      </style>
    </head>
    <body>
      <div class="table-container">
        <table id="mural-table">
          <thead>
            <tr>
              <th style="width: 44%;" data-col="0" data-type="text">Despesa / Receita <span class="sort-icon" id="sort-0">⇅</span></th>
              <th class="num-col" style="width: 18%;" data-col="1" data-type="num">Valor <span class="sort-icon" id="sort-1">⇅</span></th>
              <th style="width: 20%;" data-col="2" data-type="text">Categoria <span class="sort-icon" id="sort-2">⇅</span></th>
              <th class="num-col" style="width: 18%;" data-col="3" data-type="num">Saldo <span class="sort-icon" id="sort-3">⇅</span></th>
            </tr>
          </thead>
          <tbody>
            {''.join(html_rows)}
          </tbody>
          {tfoot_html}
        </table>
      </div>

      <script>
        // 1. ORDENAÇÃO DE COLUNAS (ASC / DESC) preservando linha de abertura no topo
        let currentSort = {{ col: -1, dir: 'asc' }};
        const headers = document.querySelectorAll('th[data-col]');

        headers.forEach(th => {{
          const colIdx = parseInt(th.getAttribute('data-col'));
          const colType = th.getAttribute('data-type') || 'text';

          th.addEventListener('click', (e) => {{
            if (e.target.classList.contains('resizer')) return;

            const newDir = (currentSort.col === colIdx && currentSort.dir === 'asc') ? 'desc' : 'asc';
            currentSort = {{ col: colIdx, dir: newDir }};

            const table = document.getElementById('mural-table');
            const tbody = table.querySelector('tbody');
            const allRows = Array.from(tbody.querySelectorAll('tr'));
            const fixedRows = allRows.filter(r => r.getAttribute('data-fixed') === 'true');
            const sortableRows = allRows.filter(r => r.getAttribute('data-fixed') !== 'true');

            sortableRows.sort((a, b) => {{
              const cellA = a.children[colIdx];
              const cellB = b.children[colIdx];
              const rawA = cellA.getAttribute('data-sort') ?? cellA.innerText.trim();
              const rawB = cellB.getAttribute('data-sort') ?? cellB.innerText.trim();

              if (colType === 'num') {{
                const numA = parseFloat(rawA) || 0;
                const numB = parseFloat(rawB) || 0;
                return newDir === 'asc' ? (numA - numB) : (numB - numA);
              }}

              const strA = rawA.toLowerCase();
              const strB = rawB.toLowerCase();
              if (strA < strB) return newDir === 'asc' ? -1 : 1;
              if (strA > strB) return newDir === 'asc' ? 1 : -1;
              return 0;
            }});

            fixedRows.forEach(r => tbody.appendChild(r));
            sortableRows.forEach(r => tbody.appendChild(r));

            for (let c = 0; c < 4; c++) {{
              const icon = document.getElementById('sort-' + c);
              if (icon) {{
                icon.innerText = (c === colIdx) ? (newDir === 'asc' ? '▲' : '▼') : '⇅';
                icon.style.opacity = (c === colIdx) ? '1' : '0.45';
              }}
            }}
          }});
        }});

        // 2. REDIMENSIONAMENTO DE COLUNAS (DRAG & DROP)
        const thElements = Array.from(document.querySelectorAll('th'));
        thElements.forEach((th, idx) => {{
          th.style.width = th.offsetWidth + 'px';

          const resizer = document.createElement('div');
          resizer.classList.add('resizer');
          th.appendChild(resizer);

          let startX, startW, nextTh, nextStartW;

          resizer.addEventListener('mousedown', (e) => {{
            e.stopPropagation();
            e.preventDefault();
            startX = e.pageX;
            startW = th.offsetWidth;
            nextTh = thElements[idx + 1] || null;
            if (nextTh) nextStartW = nextTh.offsetWidth;

            resizer.classList.add('resizing');

            const onMouseMove = (ev) => {{
              const diff = ev.pageX - startX;
              const newW = Math.max(80, startW + diff);
              th.style.width = newW + 'px';
              if (nextTh && nextStartW) {{
                const newNextW = Math.max(80, nextStartW - diff);
                nextTh.style.width = newNextW + 'px';
              }}
            }};

            const onMouseUp = () => {{
              resizer.classList.remove('resizing');
              window.removeEventListener('mousemove', onMouseMove);
              window.removeEventListener('mouseup', onMouseUp);
            }};

            window.addEventListener('mousemove', onMouseMove);
            window.addEventListener('mouseup', onMouseUp);
          }});
        }});

        // 3. AUTO-RESIZE: Ajusta altura do iframe conforme conteúdo
        const updateHeight = () => {{
          const fullHeight = document.documentElement.scrollHeight || document.body.scrollHeight;
          if (window.parent && window.parent.postMessage) {{
            window.parent.postMessage({{
              type: 'streamlit:setFrameHeight',
              height: fullHeight + 16
            }}, '*');
          }}
        }};
        window.addEventListener('load', updateHeight);
        window.addEventListener('resize', updateHeight);
        setTimeout(updateHeight, 150);
      </script>
    </body>
    </html>
    """


def build_annual_dossier_table_html(dossier: dict, mask_privacy: bool = False) -> str:
    """Gera a tabela HTML consolidada mês a mês para o modal do Dossiê Anual."""
    df_meses: pd.DataFrame = dossier.get("df_meses", pd.DataFrame())
    rows_html: list[str] = []

    for _, row in df_meses.iterrows():
        mes_nome = sanitize_html(row["mes_nome"])
        rec_str = sanitize_html(_format_signed_brl(float(row["receitas"]), is_receita=True, mask_privacy=mask_privacy))
        desp_str = sanitize_html(_format_signed_brl(-float(row["despesas"]), is_receita=False, mask_privacy=mask_privacy))
        saldo_m = float(row["saldo_mes"])
        saldo_a = float(row["saldo_acumulado"])
        saldo_m_str = sanitize_html(_format_signed_brl(saldo_m, is_receita=None, mask_privacy=mask_privacy))
        saldo_a_str = sanitize_html(_format_signed_brl(saldo_a, is_receita=None, mask_privacy=mask_privacy))
        pct_str = "•••%" if mask_privacy else f"{float(row['percentual_gasto']):.1f}%".replace(".", ",")

        sm_cls = "val-pos" if saldo_m >= 0 else "val-neg"
        sa_cls = "saldo-pos" if saldo_a >= 0 else "saldo-neg"

        rows_html.append(
            f'<tr>'
            f'<td style="font-weight: 600; color: #f3f4f6;">{mes_nome}</td>'
            f'<td class="num-col val-pos">{rec_str}</td>'
            f'<td class="num-col val-neg">{desp_str}</td>'
            f'<td class="num-col {sm_cls}">{saldo_m_str}</td>'
            f'<td class="num-col {sa_cls}">{saldo_a_str}</td>'
            f'<td class="num-col" style="color: #94a3b8;">{sanitize_html(pct_str)}</td>'
            f'</tr>'
        )

    tot_rec = sanitize_html(_format_signed_brl(float(dossier["total_receitas"]), is_receita=True, mask_privacy=mask_privacy))
    tot_desp = sanitize_html(_format_signed_brl(-float(dossier["total_despesas"]), is_receita=False, mask_privacy=mask_privacy))
    saldo_anual = float(dossier["saldo_anual"])
    tot_saldo = sanitize_html(_format_signed_brl(saldo_anual, is_receita=None, mask_privacy=mask_privacy))
    tot_pct = "•••%" if mask_privacy else f"{float(dossier['percentual_gasto']):.1f}%".replace(".", ",")
    tot_s_cls = "val-pos" if saldo_anual >= 0 else "val-neg"

    return f"""
    <!DOCTYPE html>
    <html lang="pt-BR">
    <head>
      <meta charset="utf-8">
      <link href="https://fonts.googleapis.com/css2?family=Outfit:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap" rel="stylesheet">
      <style>
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{ background: transparent; color: #f3f4f6; font-family: 'Outfit', sans-serif; font-size: 13.5px; }}
        .wrap {{ border: 1px solid rgba(255,255,255,0.08); border-radius: 10px; overflow: hidden; background: #11141b; }}
        table {{ width: 100%; border-collapse: collapse; text-align: left; }}
        thead tr {{ background: #1a1e27; color: #94a3b8; border-bottom: 1px solid rgba(255,255,255,0.08); }}
        th {{ padding: 11px 14px; font-weight: 600; font-size: 12.5px; white-space: nowrap; }}
        th.num-col, td.num-col {{ text-align: right; font-family: 'JetBrains Mono', monospace; white-space: nowrap; }}
        td {{ padding: 10px 14px; border-bottom: 1px solid rgba(255,255,255,0.04); }}
        tbody tr:hover td {{ background: rgba(255,255,255,0.03); }}
        .val-pos {{ color: #00e676; font-weight: 600; }}
        .val-neg {{ color: #ff5252; font-weight: 600; }}
        .saldo-pos {{ color: #e2e8f0; font-weight: 600; }}
        .saldo-neg {{ color: #ff5252; font-weight: 700; }}
        tfoot tr td {{ background: #171b24; border-top: 1px solid rgba(255,255,255,0.1); border-bottom: none; font-weight: 700; padding: 12px 14px; }}
      </style>
    </head>
    <body>
      <div class="wrap">
        <table>
          <thead>
            <tr>
              <th>Mês</th>
              <th class="num-col">Entradas</th>
              <th class="num-col">Saídas</th>
              <th class="num-col">Saldo do Mês</th>
              <th class="num-col">Acumulado</th>
              <th class="num-col">% Gasto</th>
            </tr>
          </thead>
          <tbody>{''.join(rows_html)}</tbody>
          <tfoot>
            <tr>
              <td>Total {sanitize_html(str(dossier['ano']))}</td>
              <td class="num-col val-pos">{tot_rec}</td>
              <td class="num-col val-neg">{tot_desp}</td>
              <td class="num-col {tot_s_cls}">{tot_saldo}</td>
              <td class="num-col {tot_s_cls}">{tot_saldo}</td>
              <td class="num-col" style="color: #cbd5e1;">{sanitize_html(tot_pct)}</td>
            </tr>
          </tfoot>
        </table>
      </div>
    </body>
    </html>
    """


@st.dialog("📘 Dossiê Financeiro Anual", width="large")
def _render_annual_dossier_modal(
    df_receitas: pd.DataFrame,
    df_despesas: pd.DataFrame,
    incluir_proventos: bool,
    somente_realizados: bool,
    mask_privacy: bool,
) -> None:
    """Modal interativo com o balanço completo do ano selecionado."""
    anos_disponiveis = get_available_years(df_receitas, df_despesas, incluir_proventos=incluir_proventos)
    if not anos_disponiveis:
        st.info("Nenhum lançamento encontrado para gerar o dossiê anual.")
        return

    col_sel, col_info = st.columns([1.4, 3.6], vertical_alignment="center")
    with col_sel:
        ano_sel = st.selectbox(
            "🗓️ Selecione o Ano:",
            options=anos_disponiveis,
            index=0,
            key="mural_dossie_select_ano",
        )
    with col_info:
        escopo_lbl = "somente realizados" if somente_realizados else "realizados + previstos"
        prov_lbl = "com proventos" if incluir_proventos else "sem proventos"
        st.caption(f"Consolidado anual ({escopo_lbl}, {prov_lbl}).")

    dossier = build_annual_dossier(
        df_receitas,
        df_despesas,
        ano=int(ano_sel),
        incluir_proventos=incluir_proventos,
        somente_realizados=somente_realizados,
    )

    if dossier["meses_com_dados"] == 0:
        st.info(f"Nenhum lançamento encontrado para o ano de {ano_sel}.")
        return

    # 1. 4 Cartões de resumo anual
    tot_rec_fmt = sanitize_html(_format_signed_brl(dossier["total_receitas"], is_receita=True, mask_privacy=mask_privacy))
    tot_desp_fmt = sanitize_html(_format_signed_brl(-dossier["total_despesas"], is_receita=False, mask_privacy=mask_privacy))
    saldo_anual = dossier["saldo_anual"]
    saldo_fmt = sanitize_html(_format_signed_brl(saldo_anual, is_receita=None, mask_privacy=mask_privacy))
    med_rec_fmt = format_number(dossier["media_receitas"], is_currency=True, currency="BRL", mask_privacy=mask_privacy)
    med_desp_fmt = format_number(dossier["media_despesas"], is_currency=True, currency="BRL", mask_privacy=mask_privacy)

    saldo_color = "#00e676" if saldo_anual >= 0 else "#ff5252"
    tone_map = {
        "positive": ("🟢", "#00e676"),
        "warning": ("🟡", "#facc15"),
        "negative": ("🔴", "#ff5252"),
        "neutral": ("⚪", "#94a3b8"),
    }
    st_emoji, st_color = tone_map.get(dossier["status_tone"], ("⚪", "#94a3b8"))
    taxa_poup_txt = "•••%" if mask_privacy else f"Poupança anual: {dossier['taxa_poupanca']:.1f}%".replace(".", ",")

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(
            f"""
            <div class="metric-card" style="padding: 14px;">
                <div class="metric-label">Entradas ({ano_sel})</div>
                <div class="metric-value" style="color: #00e676; font-size: 20px;">{tot_rec_fmt}</div>
                <div style="font-size: 12px; color: #9ca3af; margin-top: 4px;">Média: {sanitize_html(med_rec_fmt)}/mês</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            f"""
            <div class="metric-card" style="padding: 14px;">
                <div class="metric-label">Saídas ({ano_sel})</div>
                <div class="metric-value" style="color: #ff5252; font-size: 20px;">{tot_desp_fmt}</div>
                <div style="font-size: 12px; color: #9ca3af; margin-top: 4px;">Média: {sanitize_html(med_desp_fmt)}/mês</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c3:
        st.markdown(
            f"""
            <div class="metric-card" style="padding: 14px;">
                <div class="metric-label">Saldo do Ano</div>
                <div class="metric-value" style="color: {saldo_color}; font-size: 20px;">{saldo_fmt}</div>
                <div style="font-size: 12px; color: #9ca3af; margin-top: 4px;">{sanitize_html(taxa_poup_txt)}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c4:
        st.markdown(
            f"""
            <div class="metric-card" style="padding: 14px;">
                <div class="metric-label">Saúde do Ano</div>
                <div class="metric-value" style="color: {st_color}; font-size: 19px;">{st_emoji} {sanitize_html(dossier['status_label'])}</div>
                <div style="font-size: 12px; color: #9ca3af; margin-top: 4px;">{dossier['meses_positivos']}/{dossier['meses_com_dados']} meses no azul</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # 2. Destaques rápidos do ano
    melhor = dossier["melhor_mes"]
    caro = dossier["mes_mais_caro"]
    top_cats = dossier["top_categorias"]
    destaques = []
    if melhor:
        m_val = _format_signed_brl(melhor["saldo_mes"], is_receita=None, mask_privacy=mask_privacy)
        destaques.append(f"🏆 **Melhor mês:** {melhor['mes_nome']} ({m_val})")
    if caro:
        c_val = format_number(caro["despesas"], is_currency=True, currency="BRL", mask_privacy=mask_privacy)
        destaques.append(f"⚠️ **Mês mais caro:** {caro['mes_nome']} ({c_val})")
    if top_cats:
        tc0 = top_cats[0]
        tc_pct = "•••%" if mask_privacy else f"{tc0['percentual']:.1f}%".replace(".", ",")
        destaques.append(f"🏷️ **Maior categoria:** {tc0['categoria']} ({tc_pct})")
    if destaques:
        st.markdown(" &nbsp;·&nbsp; ".join(destaques))

    # 3. Tabela mês a mês do ano
    st.markdown(f"###### 📅 Balanço Mês a Mês — {ano_sel}")
    annual_html = build_annual_dossier_table_html(dossier, mask_privacy=mask_privacy)
    h_table = max(220, 105 + (len(dossier["df_meses"]) * 40))
    components.html(annual_html, height=h_table, scrolling=True)

    # 4. Top 5 categorias de gasto no ano
    if top_cats:
        st.markdown(f"###### 🏷️ Top 5 Categorias de Gasto em {ano_sel}")
        bars_html = []
        for item in top_cats:
            cat_safe = sanitize_html(item["categoria"])
            val_safe = sanitize_html(format_number(item["valor"], is_currency=True, currency="BRL", mask_privacy=mask_privacy))
            pct_val = float(item["percentual"])
            pct_safe = "•••%" if mask_privacy else f"{pct_val:.1f}%".replace(".", ",")
            bars_html.append(
                f'<div style="margin-bottom: 8px;">'
                f'<div style="display:flex; justify-content:space-between; font-size:13px; margin-bottom:3px;">'
                f'<span style="color:#f3f4f6; font-weight:500;">{cat_safe}</span>'
                f'<span style="font-family:JetBrains Mono,monospace; color:#cbd5e1;">{val_safe} ({pct_safe})</span>'
                f'</div>'
                f'<div style="width:100%; height:6px; background:rgba(255,255,255,0.08); border-radius:999px; overflow:hidden;">'
                f'<div style="width:{min(100.0, pct_val):.1f}%; height:100%; background:#ff5252; border-radius:999px;"></div>'
                f'</div>'
                f'</div>'
            )
        st.markdown("".join(bars_html), unsafe_allow_html=True)


def render_tab_mural_financeiro(df_receitas: pd.DataFrame, df_despesas: pd.DataFrame) -> None:
    """
    Renderiza o Mural Financeiro da Casa com cards de resumo mensal, comparativo
    com o mês anterior, barra de meta/teto e tabela consolidada somente leitura.
    """
    modo_privacidade = st.session_state.get("mural_modo_privacidade", False)
    incluir_proventos = st.session_state.get("mural_incluir_proventos", False)
    incluir_previsoes = st.session_state.get("mural_incluir_previsoes", True)
    somente_realizados = st.session_state.get("mural_somente_realizados", False)
    busca_texto = st.session_state.get("mural_busca", "")
    tipo_filtro = st.session_state.get("mural_tipo_filtro", "Todos")
    categorias_filtro = st.session_state.get("mural_categorias_filtro", [])
    contas_filtro = st.session_state.get("mural_contas_filtro", [])
    essencial_filtro = st.session_state.get("mural_essencial_filtro", "Todos")
    fixo_filtro = st.session_state.get("mural_fixo_filtro", "Todos")
    saldo_modo = st.session_state.get("mural_saldo_inicial_modo", "Zerar no início do mês (R$ 0,00)")
    saldo_manual = float(st.session_state.get("mural_saldo_inicial_manual", 0.0))
    meta_modo = st.session_state.get("mural_meta_modo", "Desativada")
    meta_poupanca_pct = int(st.session_state.get("mural_meta_poupanca_pct", 20))
    teto_gastos_manual = float(st.session_state.get("mural_teto_gastos", 5000.0))

    meses_disponiveis = get_available_months(
        df_receitas,
        df_despesas,
        incluir_proventos=incluir_proventos,
        incluir_previsoes=incluir_previsoes,
    )

    if not meses_disponiveis:
        st.info("ℹ️ Nenhum lançamento de receita ou despesa encontrado para montar o mural mensal.")
        return

    mes_selecionado = st.session_state.get("mural_mes_ano", meses_disponiveis[0])
    if mes_selecionado not in meses_disponiveis:
        mes_selecionado = meses_disponiveis[0]

    mes_label = format_month_label(mes_selecionado)

    # Calcula resumo base do mês (sem filtros parciais) para comparativo e saldo anterior
    _, base_summary = build_monthly_ledger(
        df_receitas,
        df_despesas,
        mes_ano=mes_selecionado,
        incluir_proventos=incluir_proventos,
        somente_realizados=somente_realizados,
    )
    prev_comp = compute_previous_month_comparison(
        df_receitas,
        df_despesas,
        mes_ano=mes_selecionado,
        current_summary=base_summary,
        incluir_proventos=incluir_proventos,
        somente_realizados=somente_realizados,
    )

    # Define saldo inicial conforme escolha na sidebar
    if saldo_modo == "Trazer saldo do mês anterior (Auto)":
        saldo_inicial = float(prev_comp.get("prev_saldo_mes", 0.0))
    elif saldo_modo == "Informar valor manual":
        saldo_inicial = saldo_manual
    else:
        saldo_inicial = 0.0

    df_ledger, summary = build_monthly_ledger(
        df_receitas,
        df_despesas,
        mes_ano=mes_selecionado,
        incluir_proventos=incluir_proventos,
        somente_realizados=somente_realizados,
        incluir_previsoes=incluir_previsoes,
        saldo_inicial=saldo_inicial,
        tipo_filtro=tipo_filtro,
        categorias_filtro=categorias_filtro,
        contas_filtro=contas_filtro,
        essencial_filtro=essencial_filtro,
        fixo_filtro=fixo_filtro,
        busca_texto=busca_texto,
    )

    # 1. Cards objetivos de saúde financeira do mês + comparativo com mês anterior
    total_rec_fmt = sanitize_html(
        _format_signed_brl(summary["total_receitas"], is_receita=True, mask_privacy=modo_privacidade)
    )
    total_desp_fmt = sanitize_html(
        _format_signed_brl(-summary["total_despesas"], is_receita=False, mask_privacy=modo_privacidade)
    )
    saldo_final = summary["saldo_final"]
    saldo_fmt = sanitize_html(_format_signed_brl(saldo_final, is_receita=None, mask_privacy=modo_privacidade))

    saldo_color = "#00e676" if saldo_final >= 0 else "#ff5252"
    tone_map = {
        "positive": ("🟢", "#00e676"),
        "warning": ("🟡", "#facc15"),
        "negative": ("🔴", "#ff5252"),
        "neutral": ("⚪", "#94a3b8"),
    }
    status_emoji, status_color = tone_map.get(summary["status_tone"], ("⚪", "#94a3b8"))
    pct_gasto_txt = "•••%" if modo_privacidade else f"{summary['percentual_gasto']:.1f}% da renda comprometida"
    taxa_poup_txt = "•••%" if modo_privacidade else f"Poupança do mês: {summary['taxa_poupanca']:.1f}%"

    has_active_filters = any([
        tipo_filtro != "Todos",
        bool(categorias_filtro),
        bool(contas_filtro),
        essencial_filtro != "Todos",
        fixo_filtro != "Todos",
        bool((busca_texto or "").strip()),
    ])

    delta_rec_html = ""
    delta_desp_html = ""
    delta_saldo_html = ""
    if prev_comp.get("has_prev_data") and not has_active_filters:
        prev_lbl = prev_comp["mes_anterior_label"]
        delta_rec_html = _format_delta_html(
            prev_comp.get("delta_receitas_pct"), prev_lbl, higher_is_better=True, mask_privacy=modo_privacidade
        )
        delta_desp_html = _format_delta_html(
            prev_comp.get("delta_despesas_pct"), prev_lbl, higher_is_better=False, mask_privacy=modo_privacidade
        )
        delta_s_abs = float(prev_comp.get("delta_saldo_abs", 0.0))
        if modo_privacidade:
            delta_saldo_html = f'<div style="font-size: 11.5px; color: #9ca3af; margin-top: 4px;">••• vs {sanitize_html(prev_lbl)}</div>'
        else:
            s_arrow = "↑" if delta_s_abs >= 0 else "↓"
            s_col = "#00e676" if delta_s_abs >= 0 else "#ff5252"
            s_abs_fmt = format_number(abs(delta_s_abs), is_currency=True, currency="BRL")
            delta_saldo_html = (
                f'<div style="font-size: 11.5px; color: {s_col}; font-weight: 600; margin-top: 4px;">'
                f'{s_arrow} {sanitize_html(s_abs_fmt)} vs {sanitize_html(prev_lbl)}'
                f'</div>'
            )

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(
            f"""
            <div class="metric-card">
                <div class="metric-label">Entradas ({sanitize_html(mes_label)})</div>
                <div class="metric-value" style="color: #00e676;">{total_rec_fmt}</div>
                <div style="font-size: 12.5px; color: #9ca3af; margin-top: 6px;">{summary['qtd_receitas']} receita(s) lançada(s)</div>
                {delta_rec_html}
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            f"""
            <div class="metric-card">
                <div class="metric-label">Saídas ({sanitize_html(mes_label)})</div>
                <div class="metric-value" style="color: #ff5252;">{total_desp_fmt}</div>
                <div style="font-size: 12.5px; color: #9ca3af; margin-top: 6px;">{summary['qtd_despesas']} despesa(s) lançada(s)</div>
                {delta_desp_html}
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c3:
        st.markdown(
            f"""
            <div class="metric-card">
                <div class="metric-label">Saldo {"Acumulado" if abs(saldo_inicial) > 1e-9 else "do Mês"}</div>
                <div class="metric-value" style="color: {saldo_color};">{saldo_fmt}</div>
                <div style="font-size: 12.5px; color: #9ca3af; margin-top: 6px;">{sanitize_html(taxa_poup_txt)}</div>
                {delta_saldo_html}
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c4:
        st.markdown(
            f"""
            <div class="metric-card">
                <div class="metric-label">Saúde Financeira</div>
                <div class="metric-value" style="color: {status_color}; font-size: 22px;">{status_emoji} {sanitize_html(summary['status_label'])}</div>
                <div style="font-size: 12.5px; color: #9ca3af; margin-top: 6px;">{sanitize_html(pct_gasto_txt)}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # 2. Barra de progresso da Meta / Teto Mensal (se ativada)
    _render_goal_progress_bar(
        summary=summary,
        meta_modo=meta_modo,
        meta_poupanca_pct=meta_poupanca_pct,
        teto_gastos_manual=teto_gastos_manual,
        mask_privacy=modo_privacidade,
    )

    # 3. Tabela principal de visualização (somente leitura)
    st.markdown(f"##### 📋 Extrato Consolidado — {mes_label}")

    if df_ledger.empty:
        st.info(f"Nenhum lançamento encontrado para **{mes_label}** com os filtros selecionados.")
        return

    table_html = build_mural_table_html(
        df_ledger=df_ledger,
        summary=summary,
        mes_label=mes_label,
        mask_privacy=modo_privacidade,
    )
    extra_rows = 1 if abs(saldo_inicial) > 1e-9 else 0
    calc_height = max(320, 120 + ((len(df_ledger) + extra_rows) * 48))
    components.html(table_html, height=calc_height, scrolling=True)

    # 4. Modal do Dossiê Anual (acionado pelo botão '📘 Dossiê do Ano' na sidebar)
    if st.session_state.pop("mural_open_annual_dossier", False):
        _render_annual_dossier_modal(
            df_receitas=df_receitas,
            df_despesas=df_despesas,
            incluir_proventos=incluir_proventos,
            somente_realizados=somente_realizados,
            mask_privacy=modo_privacidade,
        )
