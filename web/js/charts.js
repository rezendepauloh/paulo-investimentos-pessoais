/**
 * Wrapper reutilizável para Plotly.js 100% Offline (`/vendor/plotly/plotly.min.js`).
 * Aplica tema escuro unificado, locale pt-BR e redimensionamento responsivo.
 */

const DARK_LAYOUT_DEFAULTS = {
  paper_bgcolor: "rgba(0,0,0,0)",
  plot_bgcolor: "rgba(0,0,0,0)",
  font: {
    family: "Outfit, system-ui, sans-serif",
    color: "#f3f4f6",
    size: 13,
  },
  xaxis: {
    gridcolor: "rgba(255,255,255,0.06)",
    zerolinecolor: "rgba(255,255,255,0.12)",
  },
  yaxis: {
    gridcolor: "rgba(255,255,255,0.06)",
    zerolinecolor: "rgba(255,255,255,0.12)",
  },
  margin: { t: 40, r: 20, b: 44, l: 56 },
  hoverlabel: {
    bgcolor: "#1a1d24",
    bordercolor: "rgba(0,230,118,0.4)",
    font: { family: "Outfit, sans-serif", color: "#f3f4f6" },
  },
};

const DEFAULT_CONFIG = {
  responsive: true,
  displaylogo: false,
  locale: "pt-BR",
  modeBarButtonsToRemove: ["lasso2d", "select2d"],
};

export function renderChart(container, traces, customLayout = {}, customConfig = {}) {
  const el = typeof container === "string" ? document.querySelector(container) : container;
  if (!el || !window.Plotly) return null;

  const mergedLayout = {
    ...DARK_LAYOUT_DEFAULTS,
    ...customLayout,
    font: { ...DARK_LAYOUT_DEFAULTS.font, ...(customLayout.font || {}) },
    xaxis: { ...DARK_LAYOUT_DEFAULTS.xaxis, ...(customLayout.xaxis || {}) },
    yaxis: { ...DARK_LAYOUT_DEFAULTS.yaxis, ...(customLayout.yaxis || {}) },
    margin: { ...DARK_LAYOUT_DEFAULTS.margin, ...(customLayout.margin || {}) },
  };

  const mergedConfig = { ...DEFAULT_CONFIG, ...customConfig };
  return window.Plotly.react(el, traces, mergedLayout, mergedConfig);
}

export function purgeChart(container) {
  const el = typeof container === "string" ? document.querySelector(container) : container;
  if (el && window.Plotly) {
    window.Plotly.purge(el);
  }
}
