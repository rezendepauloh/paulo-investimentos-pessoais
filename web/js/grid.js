/**
 * Wrapper reutilizável para Tabulator 100% Offline (`/vendor/tabulator/tabulator.min.js`).
 * Substitui `st.dataframe` e `st.data_editor` com suporte a edição inline, busca e exportação CSV.
 */

export function renderDataGrid(container, columns, data, options = {}) {
  const el = typeof container === "string" ? document.querySelector(container) : container;
  if (!el || !window.Tabulator) return null;

  return new window.Tabulator(el, {
    data: Array.isArray(data) ? data : [],
    columns: Array.isArray(columns) ? columns : [],
    layout: "fitColumns",
    responsiveLayout: "collapse",
    pagination: options.pagination ?? true,
    paginationSize: options.paginationSize ?? 20,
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
