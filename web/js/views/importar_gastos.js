/**
 * View: 📥 Ingestão Inteligente & Conciliação de Gastos
 * Paridade funcional com `src/tabs/importar_gastos.py` (OCR, OFX/CSV/PDF/ZIP, Pluggy + Tabulator editável).
 */

import { apiFetch } from "../api.js";
import { escapeHtml, formatBRL } from "../format.js";
import { dateInputEditor, formatDateBR, renderDataGrid } from "../grid.js";

const SUBTABS = [
  { id: "comprovantes", label: "📸 1. Comprovantes e Prints (IA)" },
  { id: "arquivos", label: "📄 2. Arquivos Bancários (.OFX / .CSV)" },
  { id: "open_finance", label: "🏦 3. Open Finance (Pluggy)" },
];

const impState = {
  subtab: "comprovantes",
  institutionKey: "generic",
  stagingRows: [],
  options: null,
  pendingFiles: {
    comprovantes: [],
    arquivos: [],
  },
};

function formatFileSize(bytes) {
  if (!Number.isFinite(bytes) || bytes < 1024) return `${bytes || 0} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function renderDropzoneHtml(label, accept, files) {
  const chipsHtml = files.length
    ? `<div class="dropzone-files">${files
        .map(
          (f, idx) => `
          <div class="dropzone-chip" title="${escapeHtml(f.name)}">
            <button type="button" class="dropzone-chip-remove" data-file-idx="${idx}" aria-label="Remover ${escapeHtml(f.name)}">×</button>
            <div class="dropzone-chip-name">📎 ${escapeHtml(f.name)}</div>
            <div class="dropzone-chip-size">${formatFileSize(f.size)}</div>
          </div>`
        )
        .join("")}</div>`
    : "";

  return `
    <div class="form-group" style="margin-top: 14px;">
      <label>${label}</label>
      <div id="imp-dropzone" class="file-dropzone" role="button" tabindex="0">
        <input id="imp-files" type="file" accept="${accept}" multiple hidden />
        <div class="file-dropzone-prompt">
          <strong>Arraste e solte arquivos aqui</strong> ou <span class="file-dropzone-link">clique para selecionar</span>
          <div class="status-caption" style="margin-top: 4px;">Você pode adicionar vários arquivos aos poucos antes de processar.</div>
        </div>
        ${chipsHtml}
      </div>
    </div>
  `;
}

let stagingGrid = null;

function mergeIntoStaging(newRows) {
  const byHash = new Map();
  for (const r of impState.stagingRows) {
    const key = r.Hash || `${r.Data}|${r.Descricao}|${r.Valor}|${Math.random()}`;
    byHash.set(key, r);
  }
  for (const r of newRows || []) {
    const key = r.Hash || `${r.Data}|${r.Descricao}|${r.Valor}|${Math.random()}`;
    byHash.set(key, r);
  }
  impState.stagingRows = Array.from(byHash.values());
}

function getTodayIso(daysDelta = 0) {
  const d = new Date();
  d.setDate(d.getDate() + daysDelta);
  return d.toISOString().slice(0, 10);
}

export async function renderImportarGastosView({ root, sidebar, showToast, subtab, onSubtabChange }) {
  if (subtab && SUBTABS.some((s) => s.id === subtab)) {
    impState.subtab = subtab;
  }

  if (!impState.options) {
    root.innerHTML = `<div class="card"><p class="muted">⏳ Carregando instituições e opções de conciliação...</p></div>`;
    try {
      impState.options = await apiFetch("/api/importar/options");
      if (impState.options.institutions?.length) {
        impState.institutionKey = impState.options.institutions[0].key;
      }
    } catch (err) {
      root.innerHTML = `<div class="alert alert-danger">❌ Erro ao carregar opções de importação: ${escapeHtml(err.message)}</div>`;
      return;
    }
  }

  const opts = impState.options;
  const selectedCount = impState.stagingRows.filter((r) => r.Importar === true).length;
  const dupCount = impState.stagingRows.filter((r) => String(r.Status || "").includes("Duplicado")).length;

  sidebar.innerHTML = `
    <div class="sidebar-section">
      <h3>📥 Fila de Conciliação</h3>
      <p class="status-caption">Total na fila: <strong>${impState.stagingRows.length}</strong></p>
      <p class="status-caption">Marcados p/ importar: <strong id="imp-selected-count" class="val-pos">${selectedCount}</strong></p>
      <p class="status-caption">Duplicidades detectadas: <strong class="val-neg">${dupCount}</strong></p>
    </div>
    <div class="sidebar-section">
      <h3>🏦 Open Finance (Pluggy)</h3>
      <p class="status-caption">
        ${opts.pluggy_configured ? "🟢 Credenciais Pluggy ativas no .env." : "⚪ Pluggy não configurado no .env."}
      </p>
    </div>
  `;

  const subtabsHtml = SUBTABS.map(
    (s) =>
      `<button type="button" class="subtab-btn ${impState.subtab === s.id ? "active" : ""}" data-subtab="${s.id}" role="tab">${s.label}</button>`
  ).join("");

  const instList = opts.institutions || [];
  const currentInst = instList.find((i) => i.key === impState.institutionKey) || instList[0] || { key: "generic", label: "Genérico", guideline: "" };
  const instOptsHtml = instList
    .map(
      (i) =>
        `<option value="${escapeHtml(i.key)}" ${i.key === currentInst.key ? "selected" : ""}>${escapeHtml(i.label)}</option>`
    )
    .join("");

  let ingestHtml = "";
  if (impState.subtab === "comprovantes") {
    ingestHtml = `
      <div class="card">
        <h3>📸 Leitura Inteligente de Prints e Comprovantes (OCR Local &amp; IA)</h3>
        <p class="muted">Envie fotos da câmera ou prints de comprovantes Pix, faturas ou carnês (.PNG, .JPG, .WEBP, .PDF).</p>
        <div class="grid-2" style="margin-top: 12px;">
          <div class="form-group">
            <label for="imp-inst">🏦 Instituição / Origem do Print</label>
            <select id="imp-inst">${instOptsHtml}</select>
          </div>
          <div class="alert alert-info" id="imp-guideline" style="margin: 0;">
            💡 <strong>Dica:</strong> ${escapeHtml(currentInst.guideline)}
          </div>
        </div>
        ${renderDropzoneHtml("Selecione uma ou mais imagens / PDFs", "image/*,.pdf", impState.pendingFiles.comprovantes)}
        <button id="imp-proc-btn" type="button" class="btn btn-primary">🔍 Processar Imagens com OCR</button>
      </div>
    `;
  } else if (impState.subtab === "arquivos") {
    ingestHtml = `
      <div class="card">
        <h3>📄 Importação de Extratos Bancários por Instituição</h3>
        <p class="muted">Suporta arquivos <code>.OFX</code>, <code>.CSV</code>, <code>.ZIP</code> (C6/Inter), <code>.XLSX</code> (B3) e <code>.PDF</code> (Faturas) com reconciliação automática B3.</p>
        <div class="grid-2" style="margin-top: 12px;">
          <div class="form-group">
            <label for="imp-inst">🏦 Instituição Financeira</label>
            <select id="imp-inst">${instOptsHtml}</select>
          </div>
          <div class="alert alert-info" id="imp-guideline" style="margin: 0;">
            💡 <strong>Dica:</strong> ${escapeHtml(currentInst.guideline)}
          </div>
        </div>
        ${renderDropzoneHtml("Selecione arquivos de extrato (.ofx, .csv, .xlsx, .pdf, .zip)", ".ofx,.csv,.xlsx,.xls,.pdf,.txt,.zip", impState.pendingFiles.arquivos)}
        <button id="imp-proc-btn" type="button" class="btn btn-primary">📥 Processar Extratos Bancários</button>
      </div>
    `;
  } else {
    ingestHtml = `
      <div class="card">
        <h3>🏦 Conexão Open Finance via Pluggy</h3>
        <p class="muted">Sincronize transações diretamente das suas contas conectadas via Open Finance.</p>
        <div class="grid-3" style="margin-top: 12px; align-items: end;">
          <div class="form-group" style="margin: 0;">
            <label for="imp-pluggy-from">Data Inicial</label>
            <input id="imp-pluggy-from" type="date" value="${getTodayIso(-15)}" />
          </div>
          <div class="form-group" style="margin: 0;">
            <label for="imp-pluggy-to">Data Final</label>
            <input id="imp-pluggy-to" type="date" value="${getTodayIso(0)}" />
          </div>
          <button id="imp-pluggy-btn" type="button" class="btn btn-primary">🔄 Buscar Transações (Pluggy)</button>
        </div>
      </div>
    `;
  }

  root.innerHTML = `
    <div class="subtabs" role="tablist">${subtabsHtml}</div>
    ${ingestHtml}

    <div class="card">
      <div class="section-header-row">
        <div>
          <h3>📋 Área de Revisão, Conciliação e Aprovação (Human-in-the-Loop)</h3>
          <p class="status-caption">No desktop, clique em qualquer célula para editar; no celular, marque <strong>Importar</strong> ou toque em <strong>✏️ Editar</strong> no card.</p>
        </div>
        <div class="btn-row btn-row-auto">
          <button id="imp-add-manual" type="button" class="btn">➕ Novo Lançamento</button>
          <button id="imp-clear-btn" type="button" class="btn btn-ghost">🗑️ Limpar Fila</button>
        </div>
      </div>

      ${
        impState.stagingRows.length
          ? `<div id="imp-staging-grid"></div>
             <div class="btn-row" style="margin-top: 16px;">
               <button id="imp-commit-btn" type="button" class="btn btn-accent">
                 💾 Gravar Lançamentos Marcados no Google Sheets &amp; SQLite
               </button>
             </div>`
          : `<div class="alert alert-info">Nenhuma transação na fila de revisão. Envie arquivos acima ou clique em <strong>➕ Novo Lançamento</strong>.</div>`
      }
    </div>
  `;

  const reload = () =>
    renderImportarGastosView({ root, sidebar, showToast, subtab: impState.subtab, onSubtabChange });

  root.querySelectorAll(".subtab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      impState.subtab = btn.dataset.subtab;
      if (typeof onSubtabChange === "function") onSubtabChange(impState.subtab);
      reload();
    });
  });

  root.querySelector("#imp-inst")?.addEventListener("change", (e) => {
    impState.institutionKey = e.target.value;
    const match = instList.find((i) => i.key === impState.institutionKey);
    const guideEl = root.querySelector("#imp-guideline");
    if (guideEl && match) {
      guideEl.innerHTML = `💡 <strong>Dica:</strong> ${escapeHtml(match.guideline)}`;
    }
  });

  // Dropzone de múltiplos arquivos (com botão "×" para remover individualmente)
  const dropzone = root.querySelector("#imp-dropzone");
  const fileInput = root.querySelector("#imp-files");
  const currentBucket = impState.subtab === "comprovantes" ? "comprovantes" : "arquivos";

  const addPendingFiles = (fileList) => {
    const queue = impState.pendingFiles[currentBucket] || [];
    const existingKeys = new Set(queue.map((f) => `${f.name}|${f.size}|${f.lastModified}`));
    let added = 0;
    for (const f of fileList || []) {
      const key = `${f.name}|${f.size}|${f.lastModified}`;
      if (!existingKeys.has(key)) {
        queue.push(f);
        existingKeys.add(key);
        added += 1;
      }
    }
    impState.pendingFiles[currentBucket] = queue;
    if (added > 0) reload();
  };

  if (dropzone && fileInput) {
    dropzone.addEventListener("click", (e) => {
      if (e.target.closest(".dropzone-chip-remove")) return;
      fileInput.click();
    });
    dropzone.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        fileInput.click();
      }
    });
    dropzone.addEventListener("dragover", (e) => {
      e.preventDefault();
      dropzone.classList.add("is-dragover");
    });
    dropzone.addEventListener("dragleave", () => {
      dropzone.classList.remove("is-dragover");
    });
    dropzone.addEventListener("drop", (e) => {
      e.preventDefault();
      dropzone.classList.remove("is-dragover");
      addPendingFiles(e.dataTransfer?.files);
    });
    fileInput.addEventListener("change", () => {
      addPendingFiles(fileInput.files);
      fileInput.value = "";
    });
    dropzone.querySelectorAll(".dropzone-chip-remove").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        const idx = Number(btn.dataset.fileIdx);
        impState.pendingFiles[currentBucket].splice(idx, 1);
        reload();
      });
    });
  }

  // Upload Comprovantes ou Arquivos Bancários
  root.querySelector("#imp-proc-btn")?.addEventListener("click", async (ev) => {
    const files = impState.pendingFiles[currentBucket] || [];
    if (!files.length) {
      showToast("Selecione pelo menos um arquivo antes de processar.", "warning");
      return;
    }
    const btn = ev.currentTarget;
    btn.disabled = true;
    const origLabel = btn.textContent;
    btn.textContent = "⏳ Processando arquivos...";

    const formData = new FormData();
    formData.append("institution_key", impState.institutionKey);
    for (const f of files) {
      formData.append("files", f);
    }

    const endpoint =
      impState.subtab === "comprovantes" ? "/api/importar/parse-receipts" : "/api/importar/parse-bank-files";

    try {
      const res = await apiFetch(endpoint, { method: "POST", body: formData });
      for (const eMsg of res.errors || []) {
        showToast(`Aviso: ${eMsg}`, "warning");
      }
      if (res.rows?.length) {
        mergeIntoStaging(res.rows);
        impState.pendingFiles[currentBucket] = [];
        showToast(`🎉 ${res.count} lançamento(s) carregado(s) para revisão!`, "success");
        reload();
      } else {
        showToast("Nenhum lançamento extraído dos arquivos enviados.", "info");
      }
    } catch (err) {
      showToast(`Erro ao processar arquivos: ${err.message}`, "error");
    } finally {
      btn.disabled = false;
      btn.textContent = origLabel;
    }
  });

  // Open Finance Pluggy
  root.querySelector("#imp-pluggy-btn")?.addEventListener("click", async (ev) => {
    const btn = ev.currentTarget;
    const fromDate = root.querySelector("#imp-pluggy-from")?.value;
    const toDate = root.querySelector("#imp-pluggy-to")?.value;
    btn.disabled = true;
    try {
      const res = await apiFetch("/api/importar/pluggy-fetch", {
        method: "POST",
        body: { from_date: fromDate, to_date: toDate },
      });
      if (res.rows?.length) {
        mergeIntoStaging(res.rows);
        showToast(`🎉 ${res.count} transações obtidas via Pluggy!`, "success");
        reload();
      } else {
        showToast("Nenhuma transação retornada pela Pluggy no período.", "info");
      }
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      btn.disabled = false;
    }
  });

  // Adicionar linha manual
  root.querySelector("#imp-add-manual")?.addEventListener("click", () => {
    impState.stagingRows.unshift({
      Importar: true,
      Status: "Novo",
      Data: getTodayIso(0),
      Descricao: "Novo lançamento",
      Valor: 0,
      Tipo: "Despesa",
      Categoria: "Outros",
      "Conta creditada": "",
      "Conta debitada": "Conta corrente",
      "Fixo vs. Variável": "Variável",
      "Essencial vs. Não Essencial": "Essencial",
      Hash: `manual_${Date.now()}`,
    });
    reload();
  });

  // Limpar fila
  root.querySelector("#imp-clear-btn")?.addEventListener("click", () => {
    impState.stagingRows = [];
    stagingGrid = null;
    reload();
  });

  // Tabulator editável na fila de revisão
  if (impState.stagingRows.length) {
    const gridEl = root.querySelector("#imp-staging-grid");
    stagingGrid = renderDataGrid(
      gridEl,
      [
        { title: "Importar", field: "Importar", width: 90, hozAlign: "center", formatter: "tickCross", editor: true },
        { title: "Status", field: "Status", width: 125 },
        {
          title: "Data",
          field: "Data",
          width: 125,
          hozAlign: "center",
          formatter: (cell) => formatDateBR(cell.getValue()),
          editor: dateInputEditor,
        },
        { title: "Descrição", field: "Descricao", minWidth: 200, editor: "input" },
        {
          title: "Valor (R$)",
          field: "Valor",
          width: 125,
          hozAlign: "right",
          editor: "number",
          formatter: (c) => formatBRL(c.getValue()),
        },
        { title: "Tipo", field: "Tipo", width: 105, editor: "list", editorParams: { values: ["Despesa", "Receita"] } },
        {
          title: "Categoria",
          field: "Categoria",
          width: 155,
          editor: "list",
          editorParams: { values: opts.categorias_padrao || ["Outros"] },
        },
        {
          title: "Conta Debitada",
          field: "Conta debitada",
          width: 145,
          editor: "list",
          editorParams: { values: opts.contas_debitadas || [""] },
        },
        {
          title: "Conta Creditada",
          field: "Conta creditada",
          width: 145,
          editor: "list",
          editorParams: { values: opts.contas_creditadas || [""] },
        },
        {
          title: "Fixo/Var",
          field: "Fixo vs. Variável",
          width: 110,
          editor: "list",
          editorParams: { values: opts.fixo_variavel || ["Variável", "Fixo"] },
        },
        {
          title: "Essencial",
          field: "Essencial vs. Não Essencial",
          width: 130,
          editor: "list",
          editorParams: { values: opts.essencial || ["Essencial", "Não essencial"] },
        },
      ],
      impState.stagingRows,
      {
        paginationSize: 20,
        cellEdited: () => {
          if (stagingGrid) impState.stagingRows = stagingGrid.getData();
          const selEl = sidebar.querySelector("#imp-selected-count");
          if (selEl) {
            selEl.textContent = String(impState.stagingRows.filter((r) => r.Importar === true).length);
          }
        },
        mobileCard: {
          editable: true,
          toggleField: "Importar",
          titleField: "Descricao",
          subtitleField: "Data",
          badgeField: "Status",
          highlightField: "Valor",
          highlightClass: (row) => (row.Tipo === "Receita" ? "val-pos" : "val-neg"),
          modalTitle: "✏️ Revisar Lançamento",
          paginationSize: 12,
        },
      }
    );

    // Commit no Google Sheets + SQLite
    root.querySelector("#imp-commit-btn")?.addEventListener("click", async (ev) => {
      const rows = stagingGrid ? stagingGrid.getData() : impState.stagingRows;
      const toSave = rows.filter((r) => r.Importar === true);
      if (!toSave.length) {
        showToast("Marque pelo menos uma linha na coluna 'Importar'.", "warning");
        return;
      }
      const btn = ev.currentTarget;
      btn.disabled = true;
      btn.textContent = "⏳ Gravando no Google Sheets e SQLite...";
      try {
        const res = await apiFetch("/api/importar/commit", {
          method: "POST",
          body: { rows: toSave },
        });
        for (const eMsg of res.errors || []) {
          showToast(`⚠️ ${eMsg}`, "warning");
        }
        const savedSet = new Set(res.saved_hashes || []);
        impState.stagingRows = rows.filter((r) => !savedSet.has(String(r.Hash || "")));
        showToast(`🎉 Gravados com sucesso: ${res.despesas} despesa(s) e ${res.receitas} receita(s)!`, "success");
        reload();
      } catch (err) {
        showToast(`Erro ao gravar lançamentos: ${err.message}`, "error");
      } finally {
        btn.disabled = false;
      }
    });
  }
}
