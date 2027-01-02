/**
 * View: 📝 Editor de Planilhas & SQLite (Edição Inline Bidirecional com Tabulator)
 * Paridade funcional com `src/tabs/editor_planilhas.py`.
 */

import { apiFetch } from "../api.js";
import { escapeHtml, formatBRL, renderMetricCard } from "../format.js";
import { dateInputEditor, formatDateBR, renderDataGrid } from "../grid.js";

const editorState = {
  spreadsheets: [],
  options: {},
  selectedSheetId: "",
  selectedTab: "",
  searchTerm: "",
  columns: [],
};

let editorGrid = null;

function buildEditorColumns(worksheetName, columns, options) {
  const numTerms = ["valor", "total", "preço", "preco", "corretagem", "qtd", "taxa"];
  const cols = [
    {
      formatter: "rowSelection",
      titleFormatter: "rowSelection",
      hozAlign: "center",
      headerSort: false,
      width: 44,
    },
  ];

  for (const colName of columns) {
    const low = colName.toLowerCase();
    const def = { title: colName, field: colName, editor: "input", minWidth: 110 };

    if (
      low === "data" ||
      low.startsWith("data ") ||
      low.includes("data de ") ||
      low.includes("vencimento") ||
      low === "recebido em" ||
      low === "gasto em" ||
      low.endsWith(" em")
    ) {
      def.editor = dateInputEditor;
      def.formatter = (cell) => formatDateBR(cell.getValue());
      def.hozAlign = "center";
      def.width = 125;
    } else if (colName === "Categoria") {
      def.editor = "list";
      def.editorParams = {
        values: worksheetName === "Receitas" ? options.categorias_receitas || [] : options.categorias_despesas || [],
      };
      def.width = 160;
    } else if (colName === "Conta debitada") {
      def.editor = "list";
      def.editorParams = { values: options.contas_debitadas || [] };
      def.width = 150;
    } else if (colName === "Conta creditada") {
      def.editor = "list";
      def.editorParams = { values: options.contas_creditadas || [] };
      def.width = 150;
    } else if (colName === "Fixo vs. Variável") {
      def.editor = "list";
      def.editorParams = { values: options.fixo_variavel || ["Variável", "Fixo"] };
      def.width = 120;
    } else if (colName === "Essencial vs. Não Essencial") {
      def.editor = "list";
      def.editorParams = { values: options.essencial || ["Essencial", "Não essencial"] };
      def.width = 140;
    } else if (colName === "Compra/Venda") {
      def.editor = "list";
      def.editorParams = { values: options.operacoes_ordens || ["COMPRA", "VENDA"] };
      def.width = 135;
    } else if (colName === "Moeda") {
      def.editor = "list";
      def.editorParams = { values: options.moedas || ["BRL", "USD"] };
      def.width = 90;
    } else if (numTerms.some((t) => low.includes(t))) {
      def.editor = "number";
      def.hozAlign = "right";
      def.width = 130;
      if (low.includes("valor") || low.includes("total") || low.includes("preço") || low.includes("preco") || low.includes("corretagem")) {
        def.formatter = (cell) => formatBRL(cell.getValue());
      }
    } else if (colName === "Nome") {
      def.minWidth = 220;
    }

    cols.push(def);
  }
  return cols;
}

export async function renderEditorPlanilhasView({ root, sidebar, showToast }) {
  root.innerHTML = `<div class="card"><p class="muted">⏳ Carregando lista de planilhas editáveis...</p></div>`;

  try {
    const meta = await apiFetch("/api/editor/spreadsheets", { offlineCache: false });
    editorState.spreadsheets = meta.spreadsheets || [];
    editorState.options = meta.options || {};
  } catch (err) {
    root.innerHTML = `<div class="alert alert-danger">❌ Erro ao listar planilhas: ${escapeHtml(err.message)}</div>`;
    return;
  }

  if (!editorState.spreadsheets.length) {
    sidebar.innerHTML = `<div class="sidebar-section"><h3>📝 Editor</h3><p class="status-caption">Nenhuma planilha configurada no .env.</p></div>`;
    root.innerHTML = `
      <div class="alert alert-warning">
        ⚠️ Nenhuma planilha configurada no <code>.env</code>. Configure <code>SPREADSHEET_BUDGET_ID_2026</code> ou <code>SPREADSHEET_ORDERS_ID</code>.
      </div>
    `;
    return;
  }

  let activeSheet =
    editorState.spreadsheets.find((s) => s.spreadsheet_id === editorState.selectedSheetId) ||
    editorState.spreadsheets[0];
  editorState.selectedSheetId = activeSheet.spreadsheet_id;

  const tabs = activeSheet.tabs || ["Despesas"];
  if (!tabs.includes(editorState.selectedTab)) {
    editorState.selectedTab = tabs[0];
  }

  const sheetOptsHtml = editorState.spreadsheets
    .map(
      (s) =>
        `<option value="${escapeHtml(s.spreadsheet_id)}" ${s.spreadsheet_id === activeSheet.spreadsheet_id ? "selected" : ""}>${escapeHtml(s.title)}</option>`
    )
    .join("");
  const tabOptsHtml = tabs
    .map((t) => `<option value="${escapeHtml(t)}" ${t === editorState.selectedTab ? "selected" : ""}>${escapeHtml(t)}</option>`)
    .join("");

  sidebar.innerHTML = `
    <div class="sidebar-section">
      <h3>📝 Editor de Planilhas</h3>
      <div class="form-group" style="margin-top: 10px;">
        <label for="ed-sheet">📄 Planilha Google Sheets</label>
        <select id="ed-sheet">${sheetOptsHtml}</select>
      </div>
      <div class="form-group">
        <label for="ed-tab">📑 Aba</label>
        <select id="ed-tab">${tabOptsHtml}</select>
      </div>
      <div class="form-group">
        <label for="ed-search">🔍 Busca Instantânea na Tabela</label>
        <input id="ed-search" type="text" value="${escapeHtml(editorState.searchTerm)}" placeholder="Filtrar linhas..." />
      </div>
      <a class="btn full-width" href="${escapeHtml(activeSheet.url)}" target="_blank" rel="noopener noreferrer" style="margin-bottom: 8px;">
        🔗 Abrir no Google Sheets
      </a>
      <button id="ed-reload-btn" type="button" class="btn btn-ghost full-width">🔄 Recarregar da Nuvem</button>
    </div>
  `;

  const loadSheetData = async (forceReload = false) => {
    root.innerHTML = `<div class="card"><p class="muted">⏳ Carregando aba '${escapeHtml(editorState.selectedTab)}' de ${escapeHtml(activeSheet.title)}...</p></div>`;
    const qs = new URLSearchParams({
      spreadsheet_id: activeSheet.spreadsheet_id,
      worksheet_name: editorState.selectedTab,
      reload: String(forceReload),
    });

    let sheetData;
    try {
      sheetData = await apiFetch(`/api/editor/sheet?${qs.toString()}`, { offlineCache: false });
    } catch (err) {
      root.innerHTML = `<div class="alert alert-danger">❌ Erro ao ler planilha: ${escapeHtml(err.message)}</div>`;
      return;
    }

    editorState.columns = sheetData.columns || [];
    const sum = sheetData.summary || {};

    root.innerHTML = `
      <div class="grid-4" style="margin-bottom: 16px;">
        ${renderMetricCard({ label: "📋 Total de Registros", value: `${sum.total_rows ?? 0} linhas`, positive: true })}
        ${renderMetricCard({ label: "💰 Volume Financeiro", value: formatBRL(sum.total_value || 0), positive: true })}
        ${renderMetricCard({
          label: editorState.selectedTab === "Ordens" ? "📈 Ativos Únicos" : "🏷️ Categorias",
          value: String(editorState.selectedTab === "Ordens" ? sum.unique_assets ?? 0 : sum.unique_categories ?? 0),
          positive: true,
        })}
        ${renderMetricCard({
          label: "📑 Aba Ativa",
          value: editorState.selectedTab,
          delta: activeSheet.title,
          positive: true,
        })}
      </div>

      <div class="card">
        <div class="section-header-row">
          <div>
            <h3>✏️ ${escapeHtml(activeSheet.title)} ➔ ${escapeHtml(editorState.selectedTab)}</h3>
            <p class="status-caption">No desktop, clique em qualquer célula para editar; no celular, toque em <strong>✏️ Editar</strong> no card. Use as caixas para selecionar linhas a remover.</p>
          </div>
          <div class="btn-row btn-row-auto">
            <button id="ed-add-row" type="button" class="btn">➕ Nova Linha</button>
            <button id="ed-del-rows" type="button" class="btn btn-ghost">🗑️ Remover Selecionadas</button>
            <button id="ed-save-btn" type="button" class="btn btn-primary">💾 Salvar na Planilha &amp; SQLite</button>
          </div>
        </div>
        <div id="ed-grid"></div>
      </div>
    `;

    const gridCols = buildEditorColumns(editorState.selectedTab, editorState.columns, editorState.options);
    const isOrdersTab = editorState.selectedTab === "Ordens";
    editorGrid = renderDataGrid(root.querySelector("#ed-grid"), gridCols, sheetData.rows || [], {
      paginationSize: 30,
      selectableRows: true,
      mobileCard: {
        editable: true,
        allowDelete: true,
        openModalOnAdd: true,
        paginationSize: 12,
        titleField: isOrdersTab ? ["Papel", "papel", "Nome"] : ["Nome", "Descrição", "Descricao", "Papel"],
        subtitleField: isOrdersTab
          ? ["data envio", "Data envio", "Data"]
          : ["Gasto em", "Recebido em", "Data"],
        badgeField: isOrdersTab ? ["Compra/Venda", "compra_venda"] : "Categoria",
        highlightField: isOrdersTab ? ["Total líquido", "total_liquido", "Valor"] : "Valor",
        modalTitle: `✏️ Editar Linha — ${editorState.selectedTab}`,
        modalTitleNew: `➕ Nova Linha — ${editorState.selectedTab}`,
        onDeleteRow: () => {
          showToast("Linha removida da visualização. Clique em Salvar para confirmar.", "warning");
        },
      },
    });

    // Aplica filtro textual se já digitado
    const applySearch = (term) => {
      if (!editorGrid) return;
      const t = (term || "").trim().toLowerCase();
      if (!t) {
        editorGrid.clearFilter();
        return;
      }
      editorGrid.setFilter((rowData) =>
        Object.values(rowData).some((v) => String(v ?? "").toLowerCase().includes(t))
      );
    };
    if (editorState.searchTerm) applySearch(editorState.searchTerm);

    sidebar.querySelector("#ed-search")?.addEventListener("input", (e) => {
      editorState.searchTerm = e.target.value;
      applySearch(editorState.searchTerm);
    });

    root.querySelector("#ed-add-row")?.addEventListener("click", () => {
      if (!editorGrid) return;
      const blank = {};
      for (const c of editorState.columns) blank[c] = "";
      editorGrid.addRow(blank, true);
      showToast("Nova linha adicionada no topo da tabela.", "info");
    });

    root.querySelector("#ed-del-rows")?.addEventListener("click", () => {
      if (!editorGrid) return;
      const selected = editorGrid.getSelectedRows();
      if (!selected.length) {
        showToast("Selecione uma ou mais linhas para remover.", "warning");
        return;
      }
      selected.forEach((row) => row.delete());
      showToast(`${selected.length} linha(s) removida(s) da visualização. Clique em Salvar para confirmar.`, "warning");
    });

    root.querySelector("#ed-save-btn")?.addEventListener("click", async (ev) => {
      if (!editorGrid) return;
      const btn = ev.currentTarget;
      btn.disabled = true;
      const orig = btn.textContent;
      btn.textContent = "⏳ Salvando no Google Sheets e SQLite...";
      try {
        const allRows = editorGrid.getData();
        const res = await apiFetch("/api/editor/sheet", {
          method: "PUT",
          body: {
            spreadsheet_id: activeSheet.spreadsheet_id,
            worksheet_name: editorState.selectedTab,
            columns: editorState.columns,
            rows: allRows,
          },
        });
        showToast(`🎉 ${res.message || "Planilha salva com sucesso!"}`, "success");
      } catch (err) {
        showToast(`Erro ao salvar alterações: ${err.message}`, "error");
      } finally {
        btn.disabled = false;
        btn.textContent = orig;
      }
    });
  };

  sidebar.querySelector("#ed-sheet")?.addEventListener("change", (e) => {
    editorState.selectedSheetId = e.target.value;
    renderEditorPlanilhasView({ root, sidebar, showToast });
  });
  sidebar.querySelector("#ed-tab")?.addEventListener("change", (e) => {
    editorState.selectedTab = e.target.value;
    loadSheetData(false);
  });
  sidebar.querySelector("#ed-reload-btn")?.addEventListener("click", () => loadSheetData(true));

  await loadSheetData(false);
}
