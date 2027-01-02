/**
 * Wrapper reutilizável para Tabulator 100% Offline (`/vendor/tabulator/tabulator.min.js`)
 * com renderização automática em **Cards Mobile** (`<= 640px`) e **Modal de Edição**
 * reutilizando o `<dialog id="app-dialog">` nativo.
 *
 * - No desktop (`> 640px`): mantém exatamente o Tabulator interativo com edição inline.
 * - No mobile (`<= 640px`): exibe cards responsivos paginados, sem scroll horizontal,
 *   com checkbox de seleção/toggle e modal nativo confortável para edição.
 */

import { escapeHtml } from "./format.js";

const MOBILE_MEDIA_QUERY = "(max-width: 640px)";

export function formatDateBR(value) {
  const val = String(value || "").trim();
  const m = val.match(/^(\d{4})-(\d{2})-(\d{2})/);
  if (m) return `${m[3]}/${m[2]}/${m[1]}`;
  return val;
}

function toIsoDateInput(value) {
  const raw = String(value || "").trim();
  const mIso = raw.match(/^(\d{4})-(\d{2})-(\d{2})/);
  if (mIso) return `${mIso[1]}-${mIso[2]}-${mIso[3]}`;
  const mBr = raw.match(/^(\d{2})\/(\d{2})\/(\d{4})/);
  if (mBr) return `${mBr[3]}-${mBr[2]}-${mBr[1]}`;
  return raw;
}

export function dateInputEditor(cell, onRendered, success, cancel) {
  const input = document.createElement("input");
  input.type = "date";
  input.style.width = "100%";
  input.style.height = "100%";
  input.style.padding = "2px 4px";
  input.style.boxSizing = "border-box";
  input.value = toIsoDateInput(cell.getValue());

  const commit = () => {
    if (input.value) {
      success(input.value);
    } else {
      cancel();
    }
  };
  input.addEventListener("change", commit);
  input.addEventListener("blur", commit);
  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter") commit();
    if (e.key === "Escape") cancel();
  });

  onRendered(() => {
    input.focus();
    if (typeof input.showPicker === "function") {
      try {
        input.showPicker();
      } catch (_) {
        // Ignora caso o navegador bloqueie abertura programática
      }
    }
  });
  return input;
}

function formatCellValue(col, row) {
  const rawVal = row ? row[col.field] : undefined;
  if (col.formatter === "tickCross") {
    return rawVal === true ? "Sim" : "Não";
  }
  if (typeof col.formatter === "function") {
    try {
      const formatted = col.formatter({
        getValue: () => rawVal,
        getData: () => row,
        getRow: () => ({ getData: () => row }),
      });
      if (formatted === null || formatted === undefined) return "—";
      if (typeof formatted === "object") return String(rawVal ?? "—");
      return String(formatted).trim() || "—";
    } catch (_) {
      return String(rawVal ?? "—");
    }
  }
  if (rawVal === null || rawVal === undefined || String(rawVal).trim() === "") {
    return "—";
  }
  return String(rawVal);
}

function sanitizeCsvCell(val) {
  const s = String(val ?? "");
  // Previne Formula Injection em planilhas (Excel/Sheets/Calc) para strings livres
  const needsPrefix = /^[=+\-@\t\r]/.test(s) && !(typeof val === "number" || /^-?\d+([.,]\d+)?$/.test(s));
  const safe = needsPrefix ? `'${s}` : s;
  return `"${safe.replaceAll('"', '""')}"`;
}

function downloadRowsAsCsv(columns, rows, filename) {
  const dataCols = (columns || []).filter((c) => Boolean(c.field));
  if (!dataCols.length) return;
  const header = dataCols.map((c) => sanitizeCsvCell(c.title || c.field)).join(",");
  const lines = (rows || []).map((row) =>
    dataCols.map((c) => sanitizeCsvCell(row[c.field] ?? "")).join(",")
  );
  const csvContent = "\uFEFF" + [header, ...lines].join("\r\n");
  const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename || "dados.csv";
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function resolveCardFields(columns, rows, cfg) {
  const dataCols = (columns || []).filter((c) => Boolean(c.field));
  const hasSelection = (columns || []).some((c) => c.formatter === "rowSelection");
  const sampleRow = (rows && rows[0]) || {};

  const pickExisting = (candidate) => {
    if (!candidate) return null;
    const list = Array.isArray(candidate) ? candidate : [candidate];
    for (const name of list) {
      if (dataCols.some((c) => c.field === name)) return name;
      if (name in sampleRow) return name;
    }
    return null;
  };

  const toggleField = pickExisting(cfg.toggleField);
  const titleField =
    pickExisting(cfg.titleField) ||
    (dataCols.find((c) => c.field !== toggleField && c.field !== cfg.badgeField)?.field ?? null);
  const subtitleField = pickExisting(cfg.subtitleField);
  const highlightField = pickExisting(cfg.highlightField);
  const badgeField = pickExisting(cfg.badgeField);

  const usedInHeader = new Set(
    [titleField, subtitleField, highlightField, badgeField, toggleField].filter(Boolean)
  );
  const bodyCols = dataCols.filter((c) => !usedInHeader.has(c.field));

  return {
    dataCols,
    hasSelection,
    toggleField,
    titleField,
    subtitleField,
    highlightField,
    badgeField,
    bodyCols,
  };
}

function openRowEditModal({ row, columns, title, allowDelete, onSave, onDelete }) {
  const dialog = document.getElementById("app-dialog");
  const titleEl = document.getElementById("app-dialog-title");
  const bodyEl = document.getElementById("app-dialog-body");
  if (!dialog || !bodyEl || !titleEl) return;

  const editableCols = (columns || []).filter((c) => Boolean(c.field) && Boolean(c.editor));
  if (!editableCols.length) return;

  titleEl.textContent = title || "✏️ Editar Registro";

  const fieldsHtml = editableCols
    .map((col, idx) => {
      const id = `grid-edit-field-${idx}`;
      const label = escapeHtml(col.title || col.field);
      const val = row[col.field];

      if (col.editor === true || col.formatter === "tickCross") {
        return `
          <label class="checkbox-item" style="grid-column: 1 / -1;">
            <input id="${id}" data-field-idx="${idx}" type="checkbox" ${val === true ? "checked" : ""} />
            <span><strong>${label}</strong></span>
          </label>
        `;
      }

      if (col.editor === dateInputEditor) {
        return `
          <div class="form-group">
            <label for="${id}">${label}</label>
            <input id="${id}" data-field-idx="${idx}" type="date" value="${escapeHtml(toIsoDateInput(val))}" />
          </div>
        `;
      }

      if (col.editor === "list") {
        const rawValues = Array.isArray(col.editorParams?.values) ? col.editorParams.values : [];
        const currentStr = String(val ?? "");
        const valuesSet = new Set(rawValues.map((v) => String(v)));
        const opts = [...rawValues];
        if (currentStr && !valuesSet.has(currentStr)) {
          opts.unshift(currentStr);
        }
        const optsHtml = opts
          .map((opt) => {
            const s = String(opt);
            return `<option value="${escapeHtml(s)}" ${s === currentStr ? "selected" : ""}>${escapeHtml(s || "—")}</option>`;
          })
          .join("");
        return `
          <div class="form-group">
            <label for="${id}">${label}</label>
            <select id="${id}" data-field-idx="${idx}">${optsHtml}</select>
          </div>
        `;
      }

      if (col.editor === "number") {
        const numVal = val === null || val === undefined || val === "" ? "" : String(val);
        return `
          <div class="form-group">
            <label for="${id}">${label}</label>
            <input id="${id}" data-field-idx="${idx}" type="number" step="any" value="${escapeHtml(numVal)}" />
          </div>
        `;
      }

      return `
        <div class="form-group">
          <label for="${id}">${label}</label>
          <input id="${id}" data-field-idx="${idx}" type="text" value="${escapeHtml(String(val ?? ""))}" />
        </div>
      `;
    })
    .join("");

  bodyEl.innerHTML = `
    <form id="grid-edit-modal-form" class="grid-edit-form">
      <div class="grid-edit-fields">${fieldsHtml}</div>
      <div class="grid-edit-footer">
        ${
          allowDelete
            ? `<button id="grid-edit-delete" type="button" class="btn btn-ghost grid-edit-delete-btn">🗑️ Excluir Linha</button>`
            : ""
        }
        <button id="grid-edit-cancel" type="button" class="btn btn-ghost">Cancelar</button>
        <button type="submit" class="btn btn-primary">💾 Aplicar Alterações</button>
      </div>
    </form>
  `;

  if (!dialog.open) dialog.showModal();

  const form = bodyEl.querySelector("#grid-edit-modal-form");
  bodyEl.querySelector("#grid-edit-cancel")?.addEventListener("click", () => {
    dialog.close();
  });

  bodyEl.querySelector("#grid-edit-delete")?.addEventListener("click", () => {
    dialog.close();
    if (typeof onDelete === "function") onDelete(row);
  });

  form?.addEventListener("submit", (e) => {
    e.preventDefault();
    editableCols.forEach((col, idx) => {
      const input = bodyEl.querySelector(`[data-field-idx="${idx}"]`);
      if (!input) return;
      if (col.editor === true || col.formatter === "tickCross") {
        row[col.field] = Boolean(input.checked);
      } else if (col.editor === "number") {
        row[col.field] = input.value === "" ? "" : Number(input.value);
      } else {
        row[col.field] = input.value;
      }
    });
    dialog.close();
    if (typeof onSave === "function") onSave(row);
  });
}

function createMobileCardGrid(el, columns, initialRows, options, mobileCfg) {
  const rows = Array.isArray(initialRows) ? initialRows.map((r) => ({ ...r })) : [];
  const selectedRows = new Set();
  const pageSize = mobileCfg.paginationSize ?? Math.min(options.paginationSize ?? 12, 12);
  let filterFn = null;
  let currentPage = 1;

  const getFilteredRows = () => (typeof filterFn === "function" ? rows.filter(filterFn) : rows);

  const removeRow = (row) => {
    const idx = rows.indexOf(row);
    if (idx !== -1) {
      rows.splice(idx, 1);
      selectedRows.delete(row);
    }
    render();
    if (typeof mobileCfg.onDeleteRow === "function") {
      mobileCfg.onDeleteRow(row);
    } else if (typeof options.cellEdited === "function") {
      options.cellEdited();
    }
  };

  const render = () => {
    const filtered = getFilteredRows();
    const totalPages = Math.max(1, Math.ceil(filtered.length / pageSize));
    if (currentPage > totalPages) currentPage = totalPages;
    if (currentPage < 1) currentPage = 1;

    const startIdx = (currentPage - 1) * pageSize;
    const pageRows = filtered.slice(startIdx, startIdx + pageSize);

    const {
      dataCols,
      hasSelection,
      toggleField,
      titleField,
      subtitleField,
      highlightField,
      badgeField,
      bodyCols,
    } = resolveCardFields(columns, filtered.length ? filtered : rows, mobileCfg);

    const colByField = new Map(dataCols.map((c) => [c.field, c]));
    const isEditable = Boolean(mobileCfg.editable ?? dataCols.some((c) => Boolean(c.editor)));
    const showSelection = Boolean(hasSelection || options.selectableRows);

    if (!filtered.length) {
      el.innerHTML = `
        <div class="mobile-grid-cards">
          <div class="mobile-grid-empty">${escapeHtml(options.placeholder || "Nenhum registro encontrado.")}</div>
        </div>
      `;
      return;
    }

    const allPageSelected = showSelection && pageRows.length > 0 && pageRows.every((r) => selectedRows.has(r));
    const toolbarHtml = showSelection
      ? `
        <div class="mobile-grid-toolbar">
          <label>
            <input type="checkbox" data-select-all-page ${allPageSelected ? "checked" : ""} />
            <span>Selecionar página (${selectedRows.size} selecionada(s))</span>
          </label>
          <span>${filtered.length} reg.</span>
        </div>
      `
      : "";

    const cardsHtml = pageRows
      .map((row, localIdx) => {
        const globalIdx = startIdx + localIdx;
        const isSelected = selectedRows.has(row);
        const isUnchecked = toggleField ? row[toggleField] === false : false;

        const titleCol = titleField ? colByField.get(titleField) : null;
        const subtitleCol = subtitleField ? colByField.get(subtitleField) : null;
        const highlightCol = highlightField ? colByField.get(highlightField) : null;
        const badgeCol = badgeField ? colByField.get(badgeField) : null;

        const titleText = titleCol ? formatCellValue(titleCol, row) : `Registro #${globalIdx + 1}`;
        const subtitleText = subtitleCol ? formatCellValue(subtitleCol, row) : "";
        const highlightText = highlightCol ? formatCellValue(highlightCol, row) : "";
        const badgeText = badgeCol ? formatCellValue(badgeCol, row) : "";

        const highlightClass = (() => {
          if (typeof mobileCfg.highlightClass === "function") return mobileCfg.highlightClass(row);
          return "";
        })();

        const selectHtml = showSelection
          ? `<label class="mobile-card-check" aria-label="Selecionar linha">
               <input type="checkbox" data-select-idx="${globalIdx}" ${isSelected ? "checked" : ""} />
             </label>`
          : "";

        const fieldsHtml = bodyCols
          .map((col) => {
            const valText = formatCellValue(col, row);
            return `
              <div class="mobile-grid-field">
                <span class="mobile-grid-field-label">${escapeHtml(col.title || col.field)}</span>
                <span class="mobile-grid-field-value">${escapeHtml(valText)}</span>
              </div>
            `;
          })
          .join("");

        const toggleCol = toggleField ? colByField.get(toggleField) : null;
        const toggleHtml = toggleCol
          ? `<label class="mobile-card-toggle-label">
               <input type="checkbox" data-toggle-idx="${globalIdx}" ${row[toggleField] === true ? "checked" : ""} />
               <span>${escapeHtml(toggleCol.title || toggleField)}</span>
             </label>`
          : "";

        const editBtnHtml = isEditable
          ? `<button type="button" class="btn" data-edit-idx="${globalIdx}">✏️ Editar</button>`
          : "";

        const actionsHtml =
          toggleHtml || editBtnHtml
            ? `<div class="mobile-grid-card-actions">${toggleHtml}${editBtnHtml}</div>`
            : "";

        return `
          <article class="mobile-grid-card ${isSelected ? "is-selected" : ""} ${isUnchecked ? "is-unchecked" : ""}">
            <div class="mobile-grid-card-header">
              <div class="mobile-grid-card-title-wrap">
                ${selectHtml}
                <div class="mobile-grid-card-title-block">
                  <div class="mobile-grid-card-title">${escapeHtml(titleText)}</div>
                  ${
                    subtitleText && subtitleText !== "—"
                      ? `<div class="mobile-grid-card-subtitle">${escapeHtml(subtitleText)}</div>`
                      : ""
                  }
                  ${
                    badgeText && badgeText !== "—"
                      ? `<span class="cat-badge" style="margin-top: 5px; display: inline-block;">${escapeHtml(badgeText)}</span>`
                      : ""
                  }
                </div>
              </div>
              ${
                highlightText && highlightText !== "—"
                  ? `<div class="mobile-grid-card-highlight ${escapeHtml(highlightClass)}">${escapeHtml(highlightText)}</div>`
                  : ""
              }
            </div>
            ${fieldsHtml ? `<div class="mobile-grid-card-fields">${fieldsHtml}</div>` : ""}
            ${actionsHtml}
          </article>
        `;
      })
      .join("");

    const paginationHtml =
      totalPages > 1
        ? `
          <div class="mobile-grid-pagination">
            <button type="button" class="btn btn-ghost" data-page-nav="prev" ${currentPage <= 1 ? "disabled" : ""}>← Anterior</button>
            <span class="mobile-grid-page-info">Página ${currentPage} de ${totalPages}<br />${filtered.length} registro(s)</span>
            <button type="button" class="btn btn-ghost" data-page-nav="next" ${currentPage >= totalPages ? "disabled" : ""}>Próxima →</button>
          </div>
        `
        : "";

    el.innerHTML = `<div class="mobile-grid-cards">${toolbarHtml}${cardsHtml}${paginationHtml}</div>`;

    // Listeners
    el.querySelector("[data-select-all-page]")?.addEventListener("change", (e) => {
      pageRows.forEach((r) => {
        if (e.target.checked) selectedRows.add(r);
        else selectedRows.delete(r);
      });
      render();
    });

    el.querySelectorAll("[data-select-idx]").forEach((cb) => {
      cb.addEventListener("change", (e) => {
        const row = filtered[Number(cb.dataset.selectIdx)];
        if (!row) return;
        if (e.target.checked) selectedRows.add(row);
        else selectedRows.delete(row);
        render();
      });
    });

    el.querySelectorAll("[data-toggle-idx]").forEach((cb) => {
      cb.addEventListener("change", (e) => {
        const row = filtered[Number(cb.dataset.toggleIdx)];
        if (!row || !toggleField) return;
        row[toggleField] = Boolean(e.target.checked);
        render();
        if (typeof options.cellEdited === "function") options.cellEdited();
        if (typeof mobileCfg.onRowEdited === "function") mobileCfg.onRowEdited(row);
      });
    });

    el.querySelectorAll("[data-edit-idx]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const row = filtered[Number(btn.dataset.editIdx)];
        if (!row) return;
        openRowEditModal({
          row,
          columns,
          title: mobileCfg.modalTitle || "✏️ Editar Registro",
          allowDelete: Boolean(mobileCfg.allowDelete),
          onSave: (editedRow) => {
            render();
            if (typeof options.cellEdited === "function") options.cellEdited();
            if (typeof mobileCfg.onRowEdited === "function") mobileCfg.onRowEdited(editedRow);
          },
          onDelete: removeRow,
        });
      });
    });

    el.querySelector('[data-page-nav="prev"]')?.addEventListener("click", () => {
      if (currentPage > 1) {
        currentPage -= 1;
        render();
        el.scrollIntoView({ behavior: "smooth", block: "start" });
      }
    });

    el.querySelector('[data-page-nav="next"]')?.addEventListener("click", () => {
      if (currentPage < totalPages) {
        currentPage += 1;
        render();
        el.scrollIntoView({ behavior: "smooth", block: "start" });
      }
    });
  };

  render();

  return {
    getData: () => rows,
    setFilter: (fn) => {
      filterFn = typeof fn === "function" ? fn : null;
      currentPage = 1;
      render();
    },
    clearFilter: () => {
      filterFn = null;
      currentPage = 1;
      render();
    },
    addRow: (rowObj, addToTop = false) => {
      const copy = { ...(rowObj || {}) };
      if (addToTop) {
        rows.unshift(copy);
        currentPage = 1;
      } else {
        rows.push(copy);
      }
      render();
      if (mobileCfg.openModalOnAdd) {
        openRowEditModal({
          row: copy,
          columns,
          title: mobileCfg.modalTitleNew || "➕ Novo Registro",
          allowDelete: Boolean(mobileCfg.allowDelete),
          onSave: (editedRow) => {
            render();
            if (typeof options.cellEdited === "function") options.cellEdited();
            if (typeof mobileCfg.onRowEdited === "function") mobileCfg.onRowEdited(editedRow);
          },
          onDelete: removeRow,
        });
      }
      return copy;
    },
    getSelectedRows: () =>
      Array.from(selectedRows).map((row) => ({
        getData: () => row,
        delete: () => removeRow(row),
      })),
    download: (type, filename) => {
      if (type === "csv") {
        downloadRowsAsCsv(columns, getFilteredRows(), filename);
      }
    },
    destroy: () => {
      el.innerHTML = "";
    },
  };
}

function createTabulatorInstance(el, columns, data, options) {
  if (!window.Tabulator) return null;
  const isMobile = window.matchMedia(MOBILE_MEDIA_QUERY).matches;
  return new window.Tabulator(el, {
    data: Array.isArray(data) ? data : [],
    columns: Array.isArray(columns) ? columns : [],
    layout: options.layout || (isMobile ? "fitDataStretch" : "fitColumns"),
    responsiveLayout: options.responsiveLayout ?? (isMobile ? false : "collapse"),
    responsiveLayoutCollapseStartOpen: false,
    pagination: options.pagination ?? true,
    paginationSize: options.paginationSize ?? (isMobile ? 12 : 20),
    paginationButtonCount: options.paginationButtonCount ?? (isMobile ? 3 : 5),
    placeholder: options.placeholder || "Nenhum registro encontrado.",
    langs: {
      "pt-br": {
        pagination: {
          first: "Primeira",
          last: "Última",
          prev: "Anterior",
          next: "Próxima",
          page_size: "Linhas",
        },
      },
    },
    locale: "pt-br",
    ...options,
  });
}

export function renderDataGrid(container, columns, data, options = {}) {
  const el = typeof container === "string" ? document.querySelector(container) : container;
  if (!el) return null;

  const { mobileCards = true, mobileCard = {}, ...tabulatorOptions } = options;
  if (!mobileCards) {
    return createTabulatorInstance(el, columns, data, tabulatorOptions);
  }

  const mq = window.matchMedia(MOBILE_MEDIA_QUERY);
  let activeFilter = null;
  let instance = null;

  const mount = (rowsToUse) => {
    el.innerHTML = "";
    if (mq.matches) {
      instance = createMobileCardGrid(el, columns, rowsToUse, tabulatorOptions, mobileCard);
    } else {
      instance = createTabulatorInstance(el, columns, rowsToUse, tabulatorOptions);
    }
    if (activeFilter && instance && typeof instance.setFilter === "function") {
      instance.setFilter(activeFilter);
    }
  };

  mount(data);

  const onMediaChange = () => {
    if (!el.isConnected) {
      mq.removeEventListener("change", onMediaChange);
      return;
    }
    const snapshot = instance && typeof instance.getData === "function" ? instance.getData() : data;
    mount(snapshot);
  };
  mq.addEventListener("change", onMediaChange);

  // Proxy estável: garante que referências guardadas nas views continuem válidas mesmo após rotação de tela
  return {
    getData: () => (instance && typeof instance.getData === "function" ? instance.getData() : []),
    setFilter: (fn) => {
      activeFilter = fn;
      instance?.setFilter?.(fn);
    },
    clearFilter: () => {
      activeFilter = null;
      instance?.clearFilter?.();
    },
    addRow: (rowObj, addToTop = false) => instance?.addRow?.(rowObj, addToTop),
    getSelectedRows: () =>
      instance && typeof instance.getSelectedRows === "function" ? instance.getSelectedRows() : [],
    download: (type, filename) => instance?.download?.(type, filename),
    destroy: () => {
      mq.removeEventListener("change", onMediaChange);
      instance?.destroy?.();
      instance = null;
    },
  };
}
