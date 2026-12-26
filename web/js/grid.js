/**
 * Wrapper reutilizável para Tabulator 100% Offline (`/vendor/tabulator/tabulator.min.js`).
 * Substitui `st.dataframe` e `st.data_editor` com suporte a edição inline, busca e exportação CSV.
 */

export function formatDateBR(value) {
  const val = String(value || "").trim();
  const m = val.match(/^(\d{4})-(\d{2})-(\d{2})/);
  if (m) return `${m[3]}/${m[2]}/${m[1]}`;
  return val;
}

export function dateInputEditor(cell, onRendered, success, cancel) {
  const input = document.createElement("input");
  input.type = "date";
  input.style.width = "100%";
  input.style.height = "100%";
  input.style.padding = "2px 4px";
  input.style.boxSizing = "border-box";

  const raw = String(cell.getValue() || "").trim();
  const mIso = raw.match(/^(\d{4})-(\d{2})-(\d{2})/);
  const mBr = raw.match(/^(\d{2})\/(\d{2})\/(\d{4})/);
  if (mIso) {
    input.value = `${mIso[1]}-${mIso[2]}-${mIso[3]}`;
  } else if (mBr) {
    input.value = `${mBr[3]}-${mBr[2]}-${mBr[1]}`;
  } else {
    input.value = raw;
  }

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

export function renderDataGrid(container, columns, data, options = {}) {
  const el = typeof container === "string" ? document.querySelector(container) : container;
  if (!el || !window.Tabulator) return null;

  const isMobile = window.matchMedia("(max-width: 640px)").matches;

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
