/**
 * View: 📑 Extratos e Lançamentos
 * Paridade funcional e visual com `src/tabs/extratos.py` (4 subabas + Tabulator + Export CSV).
 */

import { apiFetch } from "../api.js";
import { escapeHtml, formatBRL } from "../format.js";
import { renderDataGrid } from "../grid.js";

const SUBTABS = [
  { id: "receitas", label: "🪙 Receitas", color: "#00e676", totalLabel: "Total de Receitas" },
  { id: "despesas", label: "💸 Despesas", color: "#ff5252", totalLabel: "Total de Despesas" },
  { id: "dividendos", label: "📈 Dividendos", color: "#38bdf8", totalLabel: "Total de Proventos" },
  { id: "ordens", label: "📊 Ordens de Compra/Venda", color: "#f3f4f6", totalLabel: "Volume Total de Ordens" },
];

const extState = {
  subtab: "receitas",
  privacy: false,
  busca: "",
  categoria: "Todas",
  mesAno: "Todos",
  fixo: "Todos",
  essencial: "Todos",
  ativo: "Todos",
  operacao: "Todas",
};

let activeGrid = null;

function fmtMoney(val) {
  return extState.privacy ? "R$ ••••••" : formatBRL(val);
}

function buildColumnsForSubtab(subtab, rows) {
  const moneyFmt = (cell) => fmtMoney(cell.getValue());
  const dateFmt = (cell) => {
    const v = String(cell.getValue() || "");
    if (/^\d{4}-\d{2}-\d{2}/.test(v)) {
      const [y, m, d] = v.slice(0, 10).split("-");
      return `${d}/${m}/${y}`;
    }
    return v;
  };

  if (subtab === "receitas") {
    return [
      { title: "Recebido Em", field: "Recebido em", width: 120, formatter: dateFmt },
      { title: "Nome", field: "Nome", minWidth: 200 },
      { title: "Categoria", field: "Categoria", width: 150 },
      { title: "Conta", field: "Conta creditada", width: 130 },
      { title: "Valor", field: "Valor", width: 135, hozAlign: "right", formatter: moneyFmt },
      { title: "Status", field: "Dias até", width: 130 },
    ];
  }
  if (subtab === "despesas") {
    return [
      { title: "Gasto Em", field: "Gasto em", width: 115, formatter: dateFmt },
      { title: "Nome", field: "Nome", minWidth: 200 },
      { title: "Categoria", field: "Categoria", width: 140 },
      { title: "Conta", field: "Conta debitada", width: 130 },
      { title: "Fixo/Var", field: "Fixo vs. Variável", width: 110 },
      { title: "Essencial", field: "Essencial vs. Não Essencial", width: 120 },
      { title: "Valor", field: "Valor", width: 130, hozAlign: "right", formatter: moneyFmt },
      { title: "Status", field: "Dias até", width: 125 },
    ];
  }
  if (subtab === "dividendos") {
    const ativoField = rows.length && "Ativo" in rows[0] ? "Ativo" : "Nome";
    return [
      { title: "Recebido Em", field: "Recebido em", width: 120, formatter: dateFmt },
      { title: "Ativo", field: ativoField, minWidth: 160 },
      { title: "Categoria", field: "Categoria", width: 180 },
      { title: "Valor", field: "Valor", width: 140, hozAlign: "right", formatter: moneyFmt },
    ];
  }
  // ordens
  const dtField = rows.length && "data envio" in rows[0] ? "data envio" : "Data envio";
  const papelField = rows.length && "Papel" in rows[0] ? "Papel" : "papel";
  const opField = rows.length && "Compra/Venda" in rows[0] ? "Compra/Venda" : "compra_venda";
  const qtdField = rows.length && "Qtd Executada" in rows[0] ? "Qtd Executada" : "qtd_executada";
  const totField = rows.length && "Total líquido" in rows[0] ? "Total líquido" : "total_liquido";
  return [
    { title: "Data", field: dtField, width: 115, formatter: dateFmt },
    { title: "Operação", field: opField, width: 120 },
    { title: "Papel", field: papelField, width: 110 },
    { title: "Tipo", field: "Tipo", width: 120 },
    { title: "Moeda", field: "Moeda", width: 85 },
    { title: "Qtd.", field: qtdField, width: 100, hozAlign: "right" },
    { title: "Total Líquido", field: totField, width: 145, hozAlign: "right", formatter: moneyFmt },
  ];
}

export async function renderExtratosView({ root, sidebar, showToast, updateModeBadge, subtab, onSubtabChange }) {
  if (subtab && SUBTABS.some((s) => s.id === subtab)) {
    extState.subtab = subtab;
  }

  root.innerHTML = `<div class="card"><p class="muted">⏳ Carregando extratos e lançamentos...</p></div>`;

  const qs = new URLSearchParams({
    subtab: extState.subtab,
    busca: extState.busca,
    categoria: extState.categoria,
    mes_ano: extState.mesAno,
    fixo: extState.fixo,
    essencial: extState.essencial,
    ativo: extState.ativo,
    operacao: extState.operacao,
  });

  let data;
  try {
    data = await apiFetch(`/api/extratos/data?${qs.toString()}`);
  } catch (err) {
    root.innerHTML = `<div class="alert alert-danger">❌ Erro ao carregar Extratos: ${escapeHtml(err.message)}</div>`;
    return;
  }

  updateModeBadge(Boolean(data.effective_use_mock));
  const f = data.filters || {};
  const optList = (items, current, allLabel = "Todos") =>
    [
      `<option value="${allLabel}" ${current === allLabel ? "selected" : ""}>${allLabel}</option>`,
      ...(items || []).map(
        (v) => `<option value="${escapeHtml(v)}" ${current === v ? "selected" : ""}>${escapeHtml(v)}</option>`
      ),
    ].join("");

  sidebar.innerHTML = `
    <div class="sidebar-section">
      <h3>📑 Extratos</h3>
      <label class="checkbox-item" style="margin-top: 8px;">
        <input id="ext-privacy" type="checkbox" ${extState.privacy ? "checked" : ""} />
        <span>👁️ Modo Privacidade</span>
      </label>
    </div>
    <div class="sidebar-section">
      <h3>🎛️ Filtros</h3>
      <div class="form-group">
        <label for="ext-busca">🔍 Buscar</label>
        <input id="ext-busca" type="text" value="${escapeHtml(extState.busca)}" placeholder="Nome ou ticker..." />
      </div>
      <div class="form-group">
        <label for="ext-mes">🗓️ Mês/Ano</label>
        <select id="ext-mes">${optList(f.meses, extState.mesAno, "Todos")}</select>
      </div>
      ${
        f.categorias
          ? `<div class="form-group">
              <label for="ext-cat">🏷️ Categoria</label>
              <select id="ext-cat">${optList(f.categorias, extState.categoria, "Todas")}</select>
             </div>`
          : ""
      }
      ${
        f.fixos
          ? `<div class="form-group">
              <label for="ext-fixo">Fixo vs. Variável</label>
              <select id="ext-fixo">${optList(f.fixos, extState.fixo, "Todos")}</select>
             </div>`
          : ""
      }
      ${
        f.essenciais
          ? `<div class="form-group">
              <label for="ext-ess">Essencialidade</label>
              <select id="ext-ess">${optList(f.essenciais, extState.essencial, "Todos")}</select>
             </div>`
          : ""
      }
      ${
        f.ativos
          ? `<div class="form-group">
              <label for="ext-ativo">📈 Ativo / Papel</label>
              <select id="ext-ativo">${optList(f.ativos, extState.ativo, "Todos")}</select>
             </div>`
          : ""
      }
      ${
        f.operacoes
          ? `<div class="form-group">
              <label for="ext-op">Operação</label>
              <select id="ext-op">${optList(f.operacoes, extState.operacao, "Todas")}</select>
             </div>`
          : ""
      }
      <button id="ext-export-csv" type="button" class="btn full-width" style="margin-top: 8px;">
        📥 Exportar CSV
      </button>
    </div>
  `;

  const reload = () =>
    renderExtratosView({ root, sidebar, showToast, updateModeBadge, subtab: extState.subtab, onSubtabChange });

  sidebar.querySelector("#ext-privacy")?.addEventListener("change", (e) => {
    extState.privacy = e.target.checked;
    reload();
  });
  sidebar.querySelector("#ext-busca")?.addEventListener("change", (e) => {
    extState.busca = e.target.value.trim();
    reload();
  });
  sidebar.querySelector("#ext-mes")?.addEventListener("change", (e) => {
    extState.mesAno = e.target.value;
    reload();
  });
  sidebar.querySelector("#ext-cat")?.addEventListener("change", (e) => {
    extState.categoria = e.target.value;
    reload();
  });
  sidebar.querySelector("#ext-fixo")?.addEventListener("change", (e) => {
    extState.fixo = e.target.value;
    reload();
  });
  sidebar.querySelector("#ext-ess")?.addEventListener("change", (e) => {
    extState.essencial = e.target.value;
    reload();
  });
  sidebar.querySelector("#ext-ativo")?.addEventListener("change", (e) => {
    extState.ativo = e.target.value;
    reload();
  });
  sidebar.querySelector("#ext-op")?.addEventListener("change", (e) => {
    extState.operacao = e.target.value;
    reload();
  });
  sidebar.querySelector("#ext-export-csv")?.addEventListener("click", () => {
    if (activeGrid) {
      activeGrid.download("csv", `extrato_${extState.subtab}.csv`);
      showToast("Arquivo CSV exportado!", "success");
    }
  });

  const subMeta = SUBTABS.find((s) => s.id === extState.subtab) || SUBTABS[0];
  const subtabsHtml = SUBTABS.map(
    (s) =>
      `<button type="button" class="subtab-btn ${extState.subtab === s.id ? "active" : ""}" data-subtab="${s.id}" role="tab" aria-selected="${extState.subtab === s.id}">${s.label}</button>`
  ).join("");

  root.innerHTML = `
    <div class="subtabs" role="tablist">${subtabsHtml}</div>
    <div class="card">
      <h3>${subMeta.label}</h3>
      <div id="ext-grid"></div>
      <div class="total-bar">
        <span class="total-bar-label">${escapeHtml(subMeta.totalLabel)} (${data.total_count ?? 0} lançamentos)</span>
        <span class="total-bar-value" style="color: ${subMeta.color};">${escapeHtml(fmtMoney(data.total_value))}</span>
      </div>
    </div>
  `;

  root.querySelectorAll(".subtab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      extState.subtab = btn.dataset.subtab;
      extState.categoria = "Todas";
      extState.mesAno = "Todos";
      extState.fixo = "Todos";
      extState.essencial = "Todos";
      extState.ativo = "Todos";
      extState.operacao = "Todas";
      if (typeof onSubtabChange === "function") onSubtabChange(extState.subtab);
      reload();
    });
  });

  const rows = data.rows || [];
  const mobileCardBySubtab = {
    receitas: {
      titleField: "Nome",
      subtitleField: "Recebido em",
      badgeField: "Categoria",
      highlightField: "Valor",
      highlightClass: () => "val-pos",
    },
    despesas: {
      titleField: "Nome",
      subtitleField: "Gasto em",
      badgeField: "Categoria",
      highlightField: "Valor",
      highlightClass: () => "val-neg",
    },
    dividendos: {
      titleField: ["Ativo", "Nome"],
      subtitleField: "Recebido em",
      badgeField: "Categoria",
      highlightField: "Valor",
      highlightClass: () => "val-pos",
    },
    ordens: {
      titleField: ["Papel", "papel"],
      subtitleField: ["data envio", "Data envio"],
      badgeField: ["Compra/Venda", "compra_venda"],
      highlightField: ["Total líquido", "total_liquido"],
    },
  };

  activeGrid = renderDataGrid(root.querySelector("#ext-grid"), buildColumnsForSubtab(extState.subtab, rows), rows, {
    paginationSize: 25,
    mobileCard: {
      paginationSize: 12,
      ...(mobileCardBySubtab[extState.subtab] || {}),
    },
  });
}
