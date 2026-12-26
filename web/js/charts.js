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

const CHART_OBSERVERS = new WeakMap();
const NON_CARTESIAN_TYPES = new Set(["pie", "sunburst", "treemap", "indicator", "funnelarea"]);
let _plotlyLoadPromise = null;

function isCompactViewport(el) {
  const width = el?.getBoundingClientRect?.().width || window.innerWidth;
  return window.matchMedia("(max-width: 640px)").matches || width < 480;
}

function attachResizeObserver(el) {
  if (!el || typeof ResizeObserver === "undefined" || CHART_OBSERVERS.has(el)) return;
  let lastWidth = Math.round(el.getBoundingClientRect().width);
  const observer = new ResizeObserver((entries) => {
    const entry = entries[0];
    if (!entry || !window.Plotly) return;
    const nextWidth = Math.round(entry.contentRect.width);
    if (nextWidth > 0 && Math.abs(nextWidth - lastWidth) > 4) {
      lastWidth = nextWidth;
      if (el.classList?.contains("js-plotly-plot")) {
        window.Plotly.Plots.resize(el);
      }
    }
  });
  observer.observe(el);
  CHART_OBSERVERS.set(el, observer);
}

function loadScript(src) {
  return new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = src;
    script.async = true;
    script.onload = () => resolve();
    script.onerror = () => reject(new Error(`Falha ao carregar ${src}`));
    document.head.appendChild(script);
  });
}

function waitForExistingPlotlyScript(timeoutMs = 5000) {
  return new Promise((resolve) => {
    if (window.Plotly) return resolve(true);
    const started = Date.now();
    const timer = window.setInterval(() => {
      if (window.Plotly) {
        window.clearInterval(timer);
        resolve(true);
      } else if (Date.now() - started >= timeoutMs) {
        window.clearInterval(timer);
        resolve(false);
      }
    }, 80);
  });
}

export function ensurePlotlyLoaded() {
  if (window.Plotly) return Promise.resolve(true);
  if (_plotlyLoadPromise) return _plotlyLoadPromise;

  _plotlyLoadPromise = (async () => {
    // Primeiro aguarda o <script defer src="/vendor/plotly/plotly.min.js"> original terminar
    const loadedByTag = await waitForExistingPlotlyScript(4500);
    if (loadedByTag && window.Plotly) return true;

    // Fallback: tenta recarregar diretamente do endpoint self-hosted (Zero CDN)
    try {
      await loadScript(`/vendor/plotly/plotly.min.js?retry=${Date.now()}`);
      if (window.Plotly) {
        loadScript("/vendor/plotly/plotly-locale-pt-br.js").catch(() => {
          // Locale pt-BR é opcional se já falhar
        });
        return true;
      }
    } catch (err) {
      console.error("[charts] Erro ao recarregar Plotly.js offline:", err);
    }
    return false;
  })().finally(() => {
    if (!window.Plotly) {
      _plotlyLoadPromise = null;
    }
  });

  return _plotlyLoadPromise;
}

function renderChartFallback(el, message, retryFn) {
  if (!el) return;
  el.innerHTML = "";
  const wrap = document.createElement("div");
  wrap.className = "chart-status-fallback";

  const text = document.createElement("p");
  text.className = "muted";
  text.textContent = message;
  wrap.appendChild(text);

  if (typeof retryFn === "function") {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "btn btn-ghost";
    btn.textContent = "🔄 Tentar novamente";
    btn.addEventListener("click", retryFn);
    wrap.appendChild(btn);
  }
  el.appendChild(wrap);
}

function drawChartNow(el, traces, customLayout, customConfig) {
  const safeTraces = Array.isArray(traces) ? traces : [];
  const hasCartesian = safeTraces.some((t) => !NON_CARTESIAN_TYPES.has(t?.type));
  const compact = isCompactViewport(el);
  const responsiveMargin = compact
    ? { t: 36, r: 10, b: 54, l: 42 }
    : DARK_LAYOUT_DEFAULTS.margin;
  const responsiveFontSize = compact ? 11 : DARK_LAYOUT_DEFAULTS.font.size;
  const customLegend = customLayout.legend || {};
  const responsiveLegend = compact
    ? {
        orientation: "h",
        yanchor: "top",
        y: -0.2,
        xanchor: "center",
        x: 0.5,
        font: { size: 10.5 },
        ...customLegend,
      }
    : customLegend;

  const mergedLayout = {
    ...DARK_LAYOUT_DEFAULTS,
    ...customLayout,
    font: {
      ...DARK_LAYOUT_DEFAULTS.font,
      size: responsiveFontSize,
      ...(customLayout.font || {}),
    },
    margin: { ...responsiveMargin, ...(customLayout.margin || {}) },
    ...(Object.keys(responsiveLegend).length ? { legend: responsiveLegend } : {}),
  };

  if (hasCartesian) {
    mergedLayout.xaxis = {
      ...DARK_LAYOUT_DEFAULTS.xaxis,
      automargin: true,
      ...(customLayout.xaxis || {}),
    };
    mergedLayout.yaxis = {
      ...DARK_LAYOUT_DEFAULTS.yaxis,
      automargin: true,
      ...(customLayout.yaxis || {}),
    };
  } else {
    delete mergedLayout.xaxis;
    delete mergedLayout.yaxis;
  }

  const mergedConfig = {
    ...DEFAULT_CONFIG,
    locale: window.Plotly?.d3 || window.Plotly?.register ? "pt-BR" : "en",
    ...(compact ? { displayModeBar: false } : {}),
    ...customConfig,
  };

  try {
    const result = window.Plotly.react(el, safeTraces, mergedLayout, mergedConfig);
    attachResizeObserver(el);
    return result;
  } catch (err) {
    console.error("[charts] Erro ao renderizar gráfico Plotly:", err);
    renderChartFallback(
      el,
      `⚠️ Erro ao renderizar gráfico: ${err?.message || "falha inesperada"}.`,
      () => drawChartNow(el, safeTraces, customLayout, customConfig)
    );
    return null;
  }
}

export function renderChart(container, traces, customLayout = {}, customConfig = {}) {
  const el = typeof container === "string" ? document.querySelector(container) : container;
  if (!el) return null;

  if (window.Plotly) {
    return drawChartNow(el, traces, customLayout, customConfig);
  }

  // Caso plotly.min.js ainda esteja carregando (ex.: túnel/conexão mobile lenta), aguarda e renderiza
  const renderToken = `${Date.now()}-${Math.random()}`;
  el.dataset.chartToken = renderToken;
  renderChartFallback(el, "⏳ Carregando motor de gráficos...");

  ensurePlotlyLoaded().then((ready) => {
    if (!el.isConnected || el.dataset.chartToken !== renderToken) return;
    if (ready && window.Plotly) {
      el.innerHTML = "";
      drawChartNow(el, traces, customLayout, customConfig);
    } else {
      renderChartFallback(
        el,
        "⚠️ Não foi possível carregar a biblioteca de gráficos offline (plotly.min.js).",
        () => renderChart(el, traces, customLayout, customConfig)
      );
    }
  });

  return null;
}

export function purgeChart(container) {
  const el = typeof container === "string" ? document.querySelector(container) : container;
  if (el) {
    delete el.dataset.chartToken;
    const obs = CHART_OBSERVERS.get(el);
    if (obs) {
      obs.disconnect();
      CHART_OBSERVERS.delete(el);
    }
    if (window.Plotly) {
      window.Plotly.purge(el);
    }
  }
}
